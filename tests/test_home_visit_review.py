"""Scoped, explicitly reviewed Home changes using prepared disposable evidence."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import re
import tempfile
from threading import Thread
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from routes.home import create_home_router
from services import home_changes as review
from src.core.accounts import AccountService, AccountStore
from src.core.accounts.home_review import ReviewConflict, read, save
from src.core.history_context.transaction_periods import current_period_metadata
from src.platform.account_context import AccountContextMiddleware, current_account
from src.ui.trading_ease import loaded_player_moves, trading_ease
from tests.test_trade_intelligence import fixture_data
from tools.validation.browser_runtime import launch_chromium


def stamp(value):
    return value.isoformat().replace('+00:00', 'Z')


def response_form(response):
    return dict(re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)">', response.text))


class HomeVisitReviewTests(unittest.TestCase):
    def setUp(self):
        import dtos_app

        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.now = datetime.now(timezone.utc).replace(microsecond=0)
        self.store = AccountStore(Path(temp) / 'accounts.sqlite3')
        service = AccountService(self.store)
        self.ids = {}
        self.tokens = {}
        for name, leagues in [('alpha', ('100', '200')), ('beta', ('100',))]:
            aid, _ = service.create_account(name, name, 'disposable-only strong password')
            self.ids[name] = aid
            for league in leagues:
                self.store.upsert_membership(aid, dict(league_id=league, name='Fixture League', season='2026'),
                                             name, 1, name, 'active')
            self.store.activate(aid, leagues[0])
            self.tokens[name], _ = service.new_session(aid)
        self.states = {}
        for lid in ('100', '200'):
            data = fixture_data()
            data['league'].update(league_id=lid, season='2026', sport='nfl', status='in_season')
            data['league'].setdefault('settings', {}).update(leg=5, last_scored_leg=4, trade_deadline=10, trade_review_days=0, disable_trades=0)
            data.update(week=5, transactions=[], season_transactions={'5': []})
            data['teams'][0].update(owner_id='alpha', co_owners=['beta'], value_membership_verified=True)
            for team in data['teams']:
                team.update(wins=2, losses=2, ties=0, points_for=800-team['roster_id'])
            data['teams'][0]['players'] = [{'id': '101', 'name': 'Fixture running back', 'roster_slot': 'Bench'}]
            data['players']['101'] = {'full_name': 'Fixture running back', 'status': 'Active'}
            data['transaction_acquisition'] = current_period_metadata(data, 5, [], stamp(self.now-timedelta(hours=1)))
            self.states[lid] = {'data': data, 'last_sync': stamp(self.now-timedelta(hours=1))}
        def context():
            account = current_account()
            state = self.states[account.membership.league_id]
            return SimpleNamespace(state=state, data=state['data'], projection=None, fois_state='current',
                                   league_id=account.membership.league_id)
        self.context = context
        self.enterContext(patch('routes.home.current_league_context', side_effect=context))
        self.enterContext(patch('dtos_app.current_league_context', side_effect=context))
        self.enterContext(patch('dtos_app.account_store', self.store))
        self.enterContext(patch('services.sleeper.sleeper_get', side_effect=AssertionError('request-time provider work')))
        async def fresh():
            pass
        app = FastAPI()
        app.add_middleware(AccountContextMiddleware, service=service, required=True)
        app.include_router(create_home_router(
            ensure_fresh=fresh, require_data=lambda: context().data,
            generation_provider=lambda: id(context().data),
            page=dtos_app.page,
            review_store=lambda: self.store,
        ))
        app.mount('/static', StaticFiles(directory=Path(dtos_app.__file__).parent / 'static'), name='static')

        @app.get('/players/101')
        def player():
            return dtos_app.page('Player Details', '<h1>Fixture running back</h1>')

        self.client = self.enterContext(TestClient(app))
        self.service = service

    def request(self, method='GET', path='/', *, who='alpha', **args):
        headers = {'Cookie': f'dtos_session={self.tokens[who]}', 'Origin': 'http://testserver'}
        headers.update(args.pop('headers', {}))
        return self.client.request(method, path, headers=headers, follow_redirects=False, **args)

    def ack(self, form, **args):
        return self.request('POST', '/api/home/review-changes', data=form, **args)

    def checkpoint(self, who='alpha'):
        account = self.store.context_for_session(self.tokens[who])
        data = self.states[account.membership.league_id]['data']
        team = next(row for row in data['teams'] if row['roster_id'] == account.membership.roster_id)
        return read(self.store, account, review.franchise_scope(data, account, team))[1]

    def update(self, lid='100', **values):
        state = self.states[lid]
        data = deepcopy(state['data'])
        data.update(values)
        state.update(data=data, last_sync=stamp(self.now-timedelta(minutes=10)))
        return data

    def start(self):
        response = self.request()
        self.assertIn('Start tracking changes', response.text)
        self.assertIsNone(self.checkpoint())
        self.assertEqual(self.ack(response_form(response)).status_code, 303)

    def test_first_visit_is_read_only_and_stays_stable_across_refresh(self):
        first = self.request()
        for _ in range(3):
            self.assertEqual(response_form(self.request()), response_form(first))
            self.assertIsNone(self.checkpoint())
        self.assertEqual(self.ack(response_form(first)).status_code, 303)
        previous = self.checkpoint()
        new = self.update()
        new['players']['101']['injury_status'] = 'Out'
        for _ in range(3):
            current = self.request()
            self.assertIn('Fixture running back’s availability changed', current.text)
            self.assertEqual(self.checkpoint(), previous)
        self.assertEqual(self.ack(response_form(current)).status_code, 303)
        self.assertNotIn('Fixture running back’s availability changed', self.request().text)

    def test_out_of_order_form_keeps_newer_evidence_unread(self):
        self.start()
        older = response_form(self.request())
        self.update()['players']['101']['injury_status'] = 'Out'
        fresh = response_form(self.request())
        self.assertNotEqual(older['snapshot'], fresh['snapshot'])
        self.assertEqual(self.ack(older).status_code, 409)
        self.assertIn('availability changed', self.request().text)
        self.assertEqual(self.ack(fresh).status_code, 303)
        self.assertEqual(self.ack(fresh).status_code, 409)

    def test_multiple_devices_accounts_leagues_and_franchise_switch(self):
        self.start()
        account = self.store.context_for_session(self.tokens['alpha'])
        second_token, _ = self.service.new_session(account.account_id)
        original = self.tokens['alpha']
        self.tokens['alpha'] = second_token
        self.assertIn('Since your review', self.request().text)
        self.tokens['alpha'] = original
        alpha = response_form(self.request())
        self.assertIn('Start tracking changes', self.request(who='beta').text)
        self.assertEqual(self.ack(alpha, who='beta').status_code, 403)
        self.store.activate(self.ids['alpha'], '200')
        self.assertIsNone(self.checkpoint())
        self.assertEqual(self.ack(alpha).status_code, 403)
        self.store.activate(self.ids['alpha'], '100')
        self.assertIsNotNone(self.checkpoint())
        other = self.update()
        other['teams'][0].update(owner_id='new-owner', co_owners=['alpha'])
        self.assertIsNone(self.checkpoint())
        self.assertIn('Start tracking changes', self.request().text)
        self.assertEqual(self.ack(alpha).status_code, 409)
        self.store.upsert_membership(self.ids['alpha'], dict(league_id='100', season='2026'), 'alpha', 2, 'Second', 'active')
        self.assertEqual(self.ack(alpha).status_code, 403)

    def test_concurrent_acknowledgements_are_compare_and_swap(self):
        self.start()
        form = response_form(self.request())
        owner = self.store.context_for_session(self.tokens['alpha'])
        prior = self.checkpoint()
        scopes = (self.store, owner, form['scope'], form['revision'], prior['evidence'])
        def attempt(_):
            try:
                save(*scopes)
                return True
            except ReviewConflict:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(attempt, (0, 1))), [False, True])

    def test_csrf_and_stale_published_state_do_not_replace_review(self):
        self.start()
        before = self.checkpoint()
        valid = response_form(self.request())
        self.assertEqual(self.ack(dict(valid, csrf_token='invalid')).status_code, 403)
        self.states['100']['last_error'] = 'fixture delayed'
        self.assertIn('Your earlier review is still saved', self.request().text)
        self.assertEqual(self.ack(valid).status_code, 409)
        self.assertEqual(self.checkpoint(), before)
        self.states['100']['last_error'] = None
        self.states['100']['last_sync'] = stamp(self.now-timedelta(hours=30))
        self.assertIn('older than your saved review', self.request().text)
        self.assertEqual(self.ack(valid).status_code, 409)

    def test_responsive_review_flows_through_the_actual_form(self):
        self.start()
        data = self.update()
        data['players']['101']['injury_status'] = 'Out'
        original = self.checkpoint()
        fixture = self
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                self.serve()

            def do_POST(self):
                self.serve()

            def serve(self):
                response = fixture.request(self.command, self.path,
                    content=self.rfile.read(int(self.headers.get('Content-Length', '0'))),
                    headers={'Content-Type': self.headers.get('Content-Type', '')})
                requests.append((self.command, self.path, response.status_code))
                self.send_response(response.status_code)
                for key, value in response.headers.items():
                    if key.lower() not in {'content-length', 'content-encoding', 'connection', 'transfer-encoding'}:
                        self.send_header(key, value)
                self.send_header('Content-Length', str(len(response.content)))
                self.end_headers()
                try:
                    self.wfile.write(response.content)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        server = self.enterContext(ThreadingHTTPServer(('127.0.0.1', 0), Handler))
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)
        origin = f'http://127.0.0.1:{server.server_port}'
        capture = os.getenv('DTOS_HOME_REVIEW_EVIDENCE')
        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                for width in (320, 375, 390, 1280):
                    with browser.new_context(viewport={'width':width, 'height':640}, has_touch=width < 500) as ctx:
                        ctx.route('https://**/*', lambda route: route.abort())
                        page = ctx.new_page()
                        page.set_default_timeout(9000)
                        page.goto(origin + '/')
                        panel = page.locator('#home-what-changed')
                        panel.get_by_text('Fixture running back’s availability changed').wait_for()
                        action = panel.get_by_role('button', name='Mark changes reviewed')
                        action.focus()
                        self.assertTrue(action.evaluate('el=>el===document.activeElement'))
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                        if capture:
                            directory = Path(capture)
                            directory.mkdir(parents=True,exist_ok=True)
                            panel.screenshot(path=directory / f'home-review-{width}.png')
                        if width == 390:
                            panel.get_by_role('link', name='Check player availability').tap()
                            page.wait_for_url('**/players/101?*')
                            page.go_back()
                            page.reload()
                            panel.get_by_text('Fixture running back’s availability changed').wait_for()
                        if width == 1280:
                            action.press('Enter')
                            page.wait_for_url('**/#home-what-changed')
                            self.assertNotIn('Fixture running back’s availability changed', panel.inner_text())
                        else:
                            self.assertEqual(self.checkpoint(), original)
                self.assertEqual([r[:2] for r in requests if r[0] == 'POST'], [('POST', '/api/home/review-changes')])
            finally:
                browser.close()


class HomeReviewEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 4, 15, tzinfo=timezone.utc)
        self.data = {'league': {'league_id':'L', 'season':'2026'}, 'week':5,
            'teams':[{'roster_id':1,'team_name':'Alpha'}, {'roster_id':2,'team_name':'Bravo'}],
            'players':{'10':{'full_name':'Fixture player'}}}
        self.before = dict(version=1, season='2026', week=5, basis='rules',
                           observed='2026-12-04T12:00:00Z', targets=['10'], market_checked=['10'],
                           roster={'10':['ACTIVE','Starter','Fixture player']},
                           market={'10':[0,'2026-12-04T11:00:00Z','neutral-format']},
                           standings=[3,'by_record',False], playoff=None, deadline=10, window='open',
                           lineup={'submitted':['10'], 'submitted_points':0, 'optimal':['10'],'optimal_points':0},
                           picks={'2027-R1-ORIG2':[1,'EARLY',None,'method']},
                           offers={'saved':[True,'10','Fixture player']})
        self.after=deepcopy(self.before)
        self.after.update(observed='2026-12-04T14:00:00Z')

    def compare(self, goal='WIN NOW'):
        return review.changes(self.data,1,self.before,self.after,['10'],goal,self.now)

    def test_capacity_alert_uses_confirmed_checks(self):
        self.before['space'] = [0, None]
        self.after['space'] = [None, 1]
        self.assertEqual(self.compare()[0], [])
        self.after['space'] = [0, 1]
        self.assertFalse(self.compare()[0][0]['urgent'])
        self.after['space'] = [-1, None]
        self.assertTrue(self.compare()[0][0]['urgent'])
        self.before['space'] = [-1, None]
        self.after['space'] = [0, None]
        self.assertIn('back within the limit', self.compare()[0][0]['title'])

    def test_zero_projection_price_and_unchanged_evidence(self):
        self.assertEqual(self.compare()[0], [])
        self.after['market']['10']=[60,'2026-12-04T13:00:00Z','neutral-format']
        self.after['lineup']['submitted_points']=12
        items,_=self.compare()
        self.assertEqual([row['kind'] for row in items],['lineup','market'])
        self.assertIn('0.00 → 12.00',items[0]['detail'])
        self.assertIn('0 → 60',items[1]['detail'])
        self.assertEqual(self.compare('REBUILD')[0][0]['kind'],'market')
        self.after['market']['10'][2]='custom-format'
        self.assertNotIn('market',[row['kind'] for row in self.compare()[0]])

    def test_market_basis_and_time_limit_inference(self):
        self.after['market']['10']=[75,'2026-12-04T10:00:00Z','neutral-format']
        self.assertEqual(self.compare()[0], [])
        self.after['market']['10']=[5,'2026-12-04T13:00:00Z','neutral-format']
        self.assertEqual(self.compare()[0], [])
        self.before['market']={}
        self.after['market']['10'][0]=75
        self.assertIn('price now recorded',self.compare()[0][0]['title'])

    def test_market_capture_uses_published_neutral_quote_without_a_global_generation_date(self):
        from src.core.valuation.models import PlayerMarketFact

        self.data['market_data'] = {'providers': {'FantasyCalc': {'10': {'format': 'dynasty_2qb'}}}}
        fact = PlayerMarketFact('10', 0, 'test', None, None, '2026-12-04T11:00:00Z', 'recent',
                                'available', None, 61, ('FantasyCalc',), (), 'test', None, None, False,
                                ({'provider': 'FantasyCalc', 'source_updated_at': None,
                                  'retrieved_at': '2026-12-04T11:00:00Z'},))
        with patch('services.home_changes.cached_market_facts', return_value={'10': fact}):
            rows, checked = review.market_rows(self.data, ['10'], self.after['observed'])
            self.assertEqual(checked, ['10'])
            self.assertEqual(rows['10'][:2], [0, '2026-12-04T11:00:00Z'])
            self.assertEqual(review.market_rows(self.data, ['10'], '2026-12-04T10:59:00Z')[0], {})

    def test_exposes_pick_owner_tier_exact_slot_and_saved_offer_changes(self):
        self.after['picks']['2027-R1-ORIG2']=[2,'LATE',None,'method']
        self.after['offers']['saved'][0]=False
        items,_=self.compare()
        pick=next(row for row in items if row['kind']=='picks')
        self.assertIn('Alpha → Bravo',pick['detail'])
        self.assertIn('Early → Late',pick['detail'])
        self.assertEqual(pick['href'],'/picks/PICK-2027-R1-ORIG2')
        self.assertTrue(any('saved offer needs review' in row['title'] for row in items))
        self.after['picks']['2027-R1-ORIG2'][2]='1.04'
        self.assertIn('confirmed draft slot 1.04', next(row for row in self.compare()[0] if row['kind']=='picks')['detail'])

    def test_week_rollover_withholds_incomparable_lineup_and_season_rollover(self):
        self.after.update(week=6, lineup={'submitted':['11'],'submitted_points':99})
        self.assertEqual(self.compare()[0], [])
        self.assertIn('lineup',self.compare()[1])
        self.after['season']='2027'
        self.assertEqual(self.compare(),([],['season']))

    def test_playoff_matchup_and_confirmed_trade_window_change_are_actionable(self):
        self.before['playoff'] = ['confirmed', 13, 'Prior playoff opponent']
        self.after.update(playoff=['confirmed', 14, 'New playoff opponent'], window='future')
        items, _ = self.compare('REBUILD')
        self.assertTrue(all(item['urgent'] for item in items))
        matchup = next(item for item in items if item['kind'] == 'standings')
        self.assertIn('Week 14 opponent: New playoff opponent.', matchup['detail'])
        self.assertEqual(matchup['href'], '/matchups?week=14')
        self.assertTrue(any('future planning' in item['detail'] for item in items))

    def test_partial_publication_keeps_last_comparable_values(self):
        self.after.update(roster=None,market={},picks={},lineup={})
        self.assertIn('roster',self.compare()[1])
        kept=review.reviewed_evidence(self.before,self.after)
        for domain in ('roster','market','picks','lineup'):
            self.assertEqual(kept[domain],self.before[domain])

    def test_completed_transactions_deduplicate_and_group_related_roster_changes(self):
        trade=dict(transaction_id='t1',type='trade',status='complete',status_updated='2026-12-04T13:00:00Z',
                   roster_ids=[1,2],adds={'10':2},drops={'10':1})
        self.data.update(transactions=[trade,dict(trade),dict(trade,transaction_id='x',status='failed')],
                         season_transactions={'5':[dict(trade)]})
        self.after['roster']={}
        items,_=self.compare()
        self.assertEqual(len(items),1)
        self.assertEqual(items[0]['href'],'/trades/history/t1')
        self.assertIn('Fixture player',items[0]['detail'])

    def test_positive_historical_trade_count_and_zero_loaded_feed_are_distinct(self):
        def event(index):
            return dict(parent_id=f'TRADE-L-{index}', event_type='trade', event_status='complete')

        history={'ownership_timeline':[event(1),event(2),event(3),event(1),dict(event(4),event_status='failed')]}
        self.assertIn('3 completed trades involving this asset in saved league history',trading_ease(None,history))
        self.assertIn('0 matching records in the Week 5 transaction list',loaded_player_moves(
            dict(count=0,week=5,partial=False,retained=False)))
        self.assertIn('has not been loaded',loaded_player_moves(dict(count=None,week=None,partial=False,retained=False)))
        self.assertIn('At least 1 matching record',loaded_player_moves(dict(count=1,week=5,partial=True,retained=True)))

    def test_loaded_transaction_feed_qualifies_duplicates_conflicts_and_missing_periods(self):
        from src.core.data_platform.provider_activation import player_context

        row = {'transaction_id': 'same-record', 'adds': {10: 1}}
        data = dict(self.data, transactions=[row, dict(row)])
        data['transaction_acquisition'] = current_period_metadata(data, 5, data['transactions'], self.after['observed'])
        self.assertEqual(player_context('10', data)['league']['transaction_feed'],
                         {'count': 1, 'week': 5, 'partial': False, 'retained': False})
        data['transactions'].append(dict(row, adds={}))
        feed = player_context('10', data)['league']['transaction_feed']
        self.assertEqual(feed['count'], 0)
        self.assertTrue(feed['partial'])
        self.assertIsNone(player_context('10', self.data)['league']['transaction_feed']['count'])
