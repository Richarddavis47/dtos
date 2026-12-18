"""Real prepared producer -> bounded offer cache -> authenticated HTTP."""
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from html import unescape
from pathlib import Path
import re
import unittest
from unittest.mock import patch

from tests import test_roster_diagnostic_http as fixtures


class HomePriorityTests(unittest.TestCase):
    def test_linked_slot_moves_count_only_players_entering_the_lineup(self):
        from services.front_office_brief import first_action
        from src.ui.lineup_review import review_panel

        now = datetime(2026, 11, 15, 16, tzinfo=timezone.utc)
        players = {i: {'player_id': str(i), 'name': f'Player {i}'} for i in range(1, 8)}
        moves = [('QB', 1, 6), ('RB', 2, 7), ('WR', 5, 4), ('FLEX', 4, 2), ('SUPER_FLEX', 3, 1)]
        review = dict(state='actionable', week=10, actionable=True, empty_slots=0,
                      gain=2.36, baseline=169.87, suggested_projection=172.23, reason='Fixture comparison',
                      kickoff_deadline=(now + timedelta(hours=1)).isoformat(),
                      valid_until=(now + timedelta(minutes=10)).isoformat(),
                      observed_at=now.isoformat(), projection_observed_at=now.isoformat(), verified_at=now.isoformat(),
                      changes=[{'slot': slot, 'out': players[old], 'in': players[new]} for slot, old, new in moves])
        action = first_action({'roster_id': 1}, 10, review, [], [], now=now)
        self.assertEqual(action['title'], '2 optional changes could add 2.36 projected points')
        self.assertEqual(action['reason'], 'Start Player 6, Player 7. Move Player 5, Player 3 to the bench.')
        self.assertEqual(action['kickoff_at'], review['kickoff_deadline'])
        html = review_panel(review)
        self.assertIn(action['reason'], html)
        self.assertIn('See exact slot changes', html)
        self.assertEqual(html.count(' instead of '), 5)
        self.assertIn('Superflex:', html)
        self.assertNotIn('SUPER_FLEX', html)
        for total in ('169.87', '172.23'):
            self.assertIn(total + ' projected points', html)
        self.assertIsNone(first_action({'roster_id': 1}, 10, review, [], [], now=now, format_='automatic'))

    def test_verified_cutoff_then_confirmed_bye_then_opportunity_then_goal(self):
        from services.front_office_brief import first_action
        now = datetime(2026, 11, 15, 16, tzinfo=timezone.utc)
        team = {'roster_id': 1}
        review = {'actionable': True, 'empty_slots': 1,
                  'kickoff_deadline': (now + timedelta(hours=1)).isoformat(),
                  'valid_until': (now + timedelta(minutes=10)).isoformat()}
        review['changes'] = [{'slot': 'RB', 'in': {'name': 'River Runner'}, 'out': {'name': 'Empty slot'}}]
        byes = [{'week': 11, 'state': 'shortfall', 'bye_starters': [[1, '1-RB-1']], 'unfilled': ['RB']}]
        goal = dict(family='goal', title='Choose a goal', reason='Set a strategy.',
                    action='Choose goal', href='/teams/1#my-team-strategy')
        need = dict(family='need', title='Find RB depth', reason='The roster lacks a healthy backup.',
                    action='Review depth', href='/teams/1#positional-depth')
        self.assertEqual(first_action(team, 10, review, byes, [goal, need], now=now)['href'],
                         '/teams/1#lineup-action')
        self.assertIn('RB starting slot is empty. River Runner can fill it', first_action(team, 10, review, byes, [], now=now)['reason'])
        stale = {**review, 'valid_until': now.isoformat()}
        self.assertEqual(first_action(team, 10, stale, byes, [goal, need], now=now)['title'], 'Plan for Week 11 byes')
        self.assertEqual(first_action(team, 10, stale, None, [goal, need], now=now)['title'], need['title'])
        self.assertEqual(first_action(team, 10, stale, None, [goal], now=now)['href'], goal['href'])
        self.assertIsNone(first_action(team, 10, stale, [], [], now=now))

    def test_conditional_fallback_and_bye_preserve_the_uncertainty(self):
        from services.front_office_brief import first_action
        now = datetime(2026, 11, 15, 16, tzinfo=timezone.utc)
        fallback = dict(starter='Example Starter', kickoff_deadline=(now + timedelta(hours=1)).isoformat(),
                        valid_until=(now + timedelta(minutes=5)).isoformat())
        byes = [dict(week=11, state='conditional', bye_starters=[[0, 'rb']], moves=[[0, 'other', None]])]
        first = first_action({'roster_id': 1}, 10, {'fallback': fallback}, byes, [], now=now)
        self.assertIn('If Example Starter can’t play', first['reason'])
        fallback['valid_until'] = (now + timedelta(hours=2)).isoformat()
        first = first_action({'roster_id': 1}, 10, {'fallback': fallback}, [], [], now=now)
        self.assertEqual(first['valid_until'], fallback['kickoff_deadline'])
        self.assertIsNone(first_action({'roster_id': 1}, 10, {'fallback': fallback}, [], [],
                                       now=now + timedelta(hours=1)))
        self.assertIn('depends on player availability', first_action({'roster_id': 1}, 10, {}, byes, [], now=now)['reason'])
        byes[0]['state'] = 'unknown'
        self.assertIsNone(first_action({'roster_id': 1}, 10, {}, byes, [], now=now))


class FrontOfficeBriefHTTPTests(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.DiagnosticHTTPTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.f.publish(datetime.now(timezone.utc).isoformat())
        self.client = self.f.f.f.client
        self.data = self.f.f.f.data

    def read(self):
        r = self.client.get('/api/trades/home-opportunities?front_office=1')
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_home_groups_missing_stats_and_keeps_the_supported_record(self):
        self.data.pop('season_matchups', None)
        team = self.data['teams'][0]
        for key in ('wins', 'losses', 'ties', 'points_for'):
            team.pop(key, None)
        home = self.client.get('/').text.split('<header class="ux-feature home-command home-team"', 1)[1].split('</header>', 1)[0]
        self.assertEqual(home.count('Record, league rank and weekly scoring can’t be confirmed yet.'), 1)
        self.assertNotIn('Not available', home)
        self.assertNotIn('<dl', home)
        supported = dict(team, wins=0, losses=1, ties=0)
        self.f.f.f.data = dict(self.data, teams=[supported, *self.data['teams'][1:]])
        home = self.client.get('/').text.split('<header class="ux-feature home-command home-team"', 1)[1].split('</header>', 1)[0]
        self.assertIn('<dt>Record</dt><dd>0-1-0</dd>', home)
        self.assertIn('<dt>League rank</dt><dd>—</dd>', home)
        self.assertIn('<dt>Points / week</dt><dd>—</dd>', home)
        self.assertEqual(home.count('Dashes show figures we can’t confirm.'), 1)

    def test_real_eligible_proposal_exact_token_and_prepared_hq_capital(self):
        self.f.f.seed()
        self.assertEqual(self.client.get('/teams/1').status_code, 200)
        meta = self.read()
        self.assertIn('Review recorded draft picks', meta['brief_html'])
        self.assertIn('remaining totals are unknown', meta['brief_html'])
        self.assertIn('2028', meta['brief_html'])
        self.assertIn('Explore / Edit', meta['brief_html'])
        self.assertIn(self.f.f.token, meta['brief_html'])
        original = self.client.get('/api/trades/home-opportunities', params={'front_office':1,'offer':self.f.f.token}).json()
        self.assertEqual(original['proposal']['assets_received'], ['2028-R1-4'])
        self.assertEqual(original['evaluation']['recommendation'], 'WORTH PURSUING')
        self.assertTrue(original['evaluation']['generated_trade_eligible'])

    def test_navigation_zero_added_expensive_calls_and_unchanged_durable_records(self):
        self.client.get('/teams/1')
        self.read()
        root = Path(self.f.f.f.folder.name)
        def hashes():
            return {str(p.relative_to(root)):sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
        before = hashes()
        with ExitStack() as stack:
            spies = [stack.enter_context(patch(target, side_effect=AssertionError(target))) for target in (
                'services.sleeper.sleeper_get', 'routes.trades.generate_trade_workflow',
                'services.team_headquarters.build_team_headquarters',
                'src.core.intelligence.orchestrator.IntelligenceOrchestrator.analyze',
                'src.core.intelligence.roster_diagnostics._compute',
                'src.core.trade_intelligence.lineup.optimal_legal_lineup',
                'src.core.intelligence.team_strength.prepare_for_data',
                'src.core.fois.service.FOISService._generate_sync',
                'src.core.historical_franchise_state.service.HistoricalFranchiseStateService.reconstruct',
                'src.core.market_trends.service.MarketTrendService.trend_for_asset')]
            for _ in range(10):
                response = self.client.get('/')
                self.assertEqual(response.status_code, 200)
                self.assertLess(response.text.index('Do this first'), response.text.index('Recent league trades'))
                for label in ('Front Office Brief', 'Team comparisons', 'League standings',
                              'All matchups this week', 'Market and league activity', 'My Assets'):
                    self.assertIn(label, response.text)
                self.read()
            for spy in spies:
                spy.assert_not_called()
        self.assertEqual(hashes(), before)

    def test_missing_market_does_not_hide_prepared_capital_or_allow_find_promotion(self):
        self.client.get('/teams/1')
        with patch('services.home_trade_opportunities.source_identity', return_value=None):
            meta = self.read()
        self.assertIsNone(meta['source_identity'])
        self.assertIn('Review recorded draft picks', meta['brief_html'])
        self.assertIn('remaining totals are unknown', meta['brief_html'])
        self.assertIn('Current pick pricing is unconfirmed', meta['brief_html'])
        self.assertNotIn('RECOMMENDED TRADE', meta['brief_html'])

    def test_source_changes_during_prepared_read_returns_retryable_response(self):
        from services.front_office_brief import select_insights
        def change(*args):
            result = select_insights(*args)
            self.data['week'] = 3
            return result
        with patch('services.front_office_brief.select_insights', side_effect=change):
            response = self.client.get('/api/trades/home-opportunities?front_office=1')
        self.assertEqual(response.status_code, 409)
        self.assertIn('draft is unchanged', response.text)

    def test_source_transition_after_final_fingerprint_cannot_relabel_old_facts(self):
        from services import home_trade_opportunities
        original = home_trade_opportunities.cache_key
        calls = []
        def transition(*args, **kwargs):
            key = original(*args, **kwargs)
            calls.append(key)
            if len(calls) == 2:
                self.data['week'] = 3
            return key
        with patch('services.home_trade_opportunities.cache_key', side_effect=transition):
            response = self.client.get('/api/trades/home-opportunities?front_office=1')
        self.assertEqual(len(calls), 2)
        self.assertEqual(response.status_code, 409)

    def test_account_and_franchise_scope_stays_with_authenticated_owner(self):
        response = self.client.get('/api/trades/home-opportunities?front_office=2')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['workspace_context']['roster_id'], 1)
        self.assertNotIn('/teams/2', response.json()['brief_html'])

    def test_home_reuses_current_my_team_need_and_destination_requalifies_it(self):
        for team in self.data['teams']:
            for player in team['players']:
                player['status'] = 'Active'
                self.data['players'][player['id']]['status'] = 'Active'
        self.f.f.source.points = {key: 40 - value for key, value in self.f.f.source.points.items()}
        self.f.publish(datetime.now(timezone.utc).isoformat())
        context = self.client.get('/api/trades/workspace?front_office=1').json()['workspace_context']
        saved = self.client.post('/account/franchise-goal', data={
            'strategy': 'WIN NOW', 'expected_revision': '0', 'league_id': context['league_id'],
            'roster_id': '1', 'csrf_token': self.f.f.f.csrf, 'strategy_scope': context['strategy_scope'],
        }, follow_redirects=False)
        self.assertEqual(saved.status_code, 303, saved.text)
        from tools.validation.smoke_http import validate_product_contract
        home = self.client.get('/')
        self.assertEqual(home.status_code, 200)
        validate_product_contract(home.content, '/')
        self.assertRegex(home.text, r'<header\b[^>]*data-signed-home[^>]*data-dtos-component="page-header"')
        team = self.client.get('/teams/1')
        match = re.search(r'id="my-team-trade-need"[^>]*href="([^"]+)"', team.text)
        self.assertIsNotNone(match)
        href = unescape(match[1])
        from services.front_office_brief import prepared_need
        with patch('services.front_office_brief.prepared_need', wraps=prepared_need) as admission:
            meta = self.read()
        admission.assert_called_once()
        self.assertEqual(meta['strategy'], 'WIN NOW')
        self.assertIn('Explore QB trades', meta['brief_html'])
        self.assertEqual(meta['priority']['href'], href)
        self.assertIn(match[1], meta['brief_html'])
        self.assertIn('Cost and uncertainty', meta['brief_html'])
        destination = self.client.get(href)
        self.assertEqual(destination.status_code, 200)
        self.assertIn('&quot;kind&quot;: &quot;starter&quot;', destination.text)
        self.assertIn('Incoming player position', destination.text)
        # Source degradation invalidates the hint; the underlying Depth remains readable.
        self.f.publish('2020-01-01T00:00:00+00:00')
        expired = self.client.get(href)
        self.assertIn('No roster-need filter was applied', expired.text)
        self.assertNotIn('Explore QB trades', self.read()['brief_html'])
