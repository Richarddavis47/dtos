"""Prepared Day Traders findings and isolated closed-window controls."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient

from routes.history import create_history_router
from routes.front_offices import create_front_offices_router
from services.commissioner import comparable_pick_leader
from services.history import prepared_season_sections
from services.matchup_season import METHOD, matchup_calendar, playoff_starter_watch
from services.pick_watchlist import home_pick_movement
from src.core.intelligence.trade_window import DEADLINE_PASSED, trade_window_reason
from src.core.team_identity import prepared_membership_name, sleeper_franchise_name
from src.ui.matchup_season import render_playoff_watch
from tests import test_pick_watch_and_roster_market as pick_fixture
from tests import test_trade_actionable_week as trade_fixture
from types import SimpleNamespace


class SiteAuditPlayoffTests(unittest.TestCase):
    def test_deadline_banner_and_actual_postseason_discovery(self):
        from tests.test_trade_actionable_week import ActionableTradeWeekTests, BIJAN, BURROW
        case = ActionableTradeWeekTests()
        self.addCleanup(case.doCleanups)
        fixture = case.fixture(current=14, deadline=13, played=False)
        league = fixture.data['league']
        league['status'] = 'post_season'
        http = fixture.auth.client
        workspace = http.get('/api/trades/workspace?front_office=1').json()
        self.assertEqual(workspace['closed_trade_window'], DEADLINE_PASSED)
        self.assertIsNone(workspace['discovery_restriction'])
        landing = http.get('/trades?front_office=1')
        self.assertEqual(landing.status_code, 200)
        self.assertIn(DEADLINE_PASSED, landing.text)
        self.assertIn('Find Recommended Trades', landing.text)
        payload = dict(active_roster_id=1, partner_roster_id=0, strategy='WIN NOW',
                       workspace_context=workspace['workspace_context'])
        headers = {'X-CSRF-Token': fixture.auth.csrf}
        for name, workflow, target in (
            ('recommended', 'recommended', None), ('trade-for', 'trade_for', BURROW), ('shop', 'shop', BIJAN),
        ):
            with self.subTest(workflow=workflow):
                page = http.get(f'/trades/{name}?front_office=1')
                self.assertIn(DEADLINE_PASSED, page.text)
                self.assertNotIn('id="trade-window-closed"', page.text)
                result = http.post('/api/trades/generate', json=dict(payload, workflow=workflow, asset_id=target), headers=headers)
                self.assertEqual(result.status_code, 200, result.text[:600])
                body = result.json()
                self.assertTrue(body['search_evidence']['bounded'])
                self.assertGreater(body['search_evidence']['full_evaluations'], 0)
                self.assertEqual(body['provider_requests'], 0)
        league['settings']['disable_trades'] = 1
        self.assertEqual(trade_window_reason(league, 14), 'Trading is disabled in this league.')
        with patch('routes.trades.run_trade_operation', side_effect=AssertionError('Discovery started')) as expensive:
            refused = http.post('/api/trades/generate', json=dict(payload, workflow='recommended'), headers=headers)
            self.assertEqual(refused.json()['detail']['code'], 'trade_window_closed')
            expensive.assert_not_called()
        for phase, deadline in [('post_season', 16), ('in_season', 16), ('post_season', None)]:
            league.update(status=phase)
            league['settings'].update(disable_trades=0, trade_deadline=deadline)
            self.assertIsNone(trade_window_reason(league, 14))

    def test_active_archive_and_standings_endpoint_share_same_rank_and_week(self):
        data = pick_fixture.pick_fixture()
        league = data['league']
        league.update(status='post_season')
        league['settings'].update(last_scored_leg=13, leg=14, playoff_week_start=14, playoff_round_type=1)
        data['week'] = 14
        for index, team in enumerate(data['teams'], 1):
            team.update(official_standing_rank=index, wins=8, losses=5, ties=0, points_for=2151.44)
        calendar = matchup_calendar(league, 14, data.get('nfl_state'))
        data['season_matchups'] = {
            'league_id': 'league-1', 'season': str(league['season']), 'calendar_reference': calendar['reference'],
            'methodology': METHOD,
            'brackets': {'winners_bracket': [{'m': 1, 'r': 1, 't1': 1, 't2': 4, 'w': 1, 'l': 4}]},
        }
        app = FastAPI()
        app.include_router(create_history_router(league_id='league-1', require_data=lambda: data,
            page=lambda title, body: HTMLResponse(body)))
        with TestClient(app) as client:
            api = client.get('/api/history/seasons/2026/standings').json()
            self.assertEqual(api['standings_week'], 13)
            self.assertTrue(api['standings_provisional'])
            self.assertEqual(api['standings'][0]['points_for'], 2151.44)
            text = client.get('/history/2026').text
            self.assertIn('Provisional standings', text)
            self.assertIn('Chase Bank', text)
            self.assertIn('Published Sleeper bracket', text)
            self.assertIn('Pending matchup or final result', text)
            self.assertNotIn('Winner: Chase Bank', text)
        self.assertFalse(prepared_season_sections(data, 'other-league', 2026))
        self.assertFalse(prepared_season_sections(data, 'league-1', 2025))

    def test_prepared_franchise_identity_and_pick_views(self):
        data = pick_fixture.pick_fixture()
        self.assertEqual(sleeper_franchise_name({}, {'display_name': 'Manager',
                             'metadata': {'team_name': 'Chase Bank'}}), 'Chase Bank')
        membership = SimpleNamespace(league_id='league-1', roster_id=1, franchise_name='Manager')
        self.assertEqual(prepared_membership_name(membership, data), 'Chase Bank')
        membership.league_id = 'other-league'
        self.assertEqual(prepared_membership_name(membership, data), 'Manager')
        leader = comparable_pick_leader(data)
        self.assertGreater(leader['priced'], 0, leader)
        self.assertLessEqual(leader['priced'], leader['pool'])
        with TemporaryDirectory() as folder:
            data['pick_ledger'] = [row for row in data['pick_ledger'] if
                                   (row['season'], row['round'], row['original_roster_id']) == (2027, 1, 1)]
            path = Path(folder) / 'absent.sqlite3'
            rows = home_pick_movement(data, 1, path)
            self.assertEqual(len(rows), 1)
            self.assertIn('Early → Late', rows[0]['change'])
            self.assertEqual(rows[0]['holder'], 'Week3 is a bigger joke')
            self.assertEqual(home_pick_movement(data, 2, path), [])

    def test_playoff_watch_uses_kickoffs_even_when_zero_and_discloses_unknown_status(self):
        from src.core.intelligence.lineup_review import METHOD as schedule_method
        clock = datetime(2026, 12, 10, 18, tzinfo=timezone.utc)
        players = {'future': {'team': 'BUF'}, 'past': {'team': 'CIN'}, 'unconfirmed': {'team': 'ATL'}}
        data = {'league': {'season': '2026', 'roster_positions': ['QB', 'RB', 'FLEX']}, 'players': players}
        side = {'team': 'Chase Bank', 'actual': 12.0, 'lineup': [
            {'player_id': key, 'name': key.title(), 'actual': 0, 'identity_available': True} for key in players]}
        schedule = {'method': schedule_method, 'season': 2026, 'games': {
            '14:BUF': {'kickoff': (clock + timedelta(hours=2)).isoformat(), 'reference': 'prepared-a'},
            '14:CIN': {'kickoff': (clock - timedelta(hours=2)).isoformat(), 'reference': 'prepared-b'},
        }}
        watch = playoff_starter_watch(data, side, schedule, 14, now=clock)
        self.assertEqual([row['name'] for row in watch['upcoming']], ['Future'])
        self.assertEqual(watch['unverified'], 2)
        html = render_playoff_watch([{**side, 'playoff_watch': watch}], 'in-game')
        self.assertIn('Sleeper score so far', html)
        self.assertIn('Next verified kickoff', html)
        self.assertNotIn('Past', html.split('<details>', 1)[0])
        self.assertIn('Past · Kickoff has passed', html)

    def test_closed_calculator_renders_exact_package_and_manual_evaluate(self):
        fixture = trade_fixture.ActionableTradeWeekTests.fixture(self, current=14, deadline=13, played=False)
        fixture.data['league']['status'] = 'post_season'
        fixture.auth.client.app.include_router(create_front_offices_router(
            ensure_fresh=AsyncMock(), require_data=lambda: fixture.data,
            page=lambda title, body: HTMLResponse(body)))
        home = fixture.auth.client.get('/')
        front = fixture.auth.client.get('/front-offices?front_office=1')
        self.assertIn(DEADLINE_PASSED, home.text)
        self.assertIn('id="home-find-ideas"', home.text)
        self.assertNotIn('id="home-find-ideas" disabled', home.text)
        self.assertIn(DEADLINE_PASSED, front.text)
        for width in (320, 390, 1280):
            with fixture.browser(width, 844) as page:
                fixture.ready(page, '/trades/calculator?front_office=1')
                self.assertIn(DEADLINE_PASSED, page.locator('.tw-planning-notice').first.inner_text())
                page.select_option('#trade-partner', '2')
                fixture.select(page, 'sent', 'g' if width == 390 else trade_fixture.BIJAN)
                fixture.select(page, 'received', trade_fixture.BURROW)
                if width == 1280:
                    fixture.select(page, 'received', trade_fixture.THIRD)
                self.assertTrue(page.locator('#trade-balance-offer').is_enabled())
                with page.expect_response(lambda response: response.url.endswith('/api/trades/balance')) as preview:
                    page.locator('#trade-balance-offer').click()
                self.assertEqual(preview.value.status, 200, preview.value.text())
                with page.expect_response(lambda response: response.url.endswith('/api/trades/evaluate')) as result:
                    page.locator('#trade-run').click()
                self.assertEqual(result.value.status, 200, result.value.text())
                completed = result.value.json()
                evaluation = completed['evaluation']
                self.assertEqual(evaluation['decision_context']['lineup_timing']['sides']['active']['state'], 'closed')
                values = evaluation['values']
                if width == 390:
                    self.assertGreater(values['received'] - values['sent'], 400)
                    workspace = fixture.auth.client.get('/api/trades/workspace?front_office=1').json()
                    draft = fixture.state(page)
                    with patch('services.trade_intelligence._bounded_adjustment_candidates',
                               side_effect=AssertionError('No actionable week for bilateral revisions')):
                        revised = fixture.auth.client.post('/api/trades/assist', json={
                            **completed['proposal'], 'workspace_context': workspace['workspace_context'],
                            'repair_mode': 'BETTER_OFFER', 'origin_workflow': 'create',
                        }, headers={'X-CSRF-Token': fixture.auth.csrf})
                    self.assertEqual(revised.status_code, 200, revised.text)
                    checked = revised.json()
                    self.assertTrue(checked['preview_only'])
                    self.assertEqual(checked['results'], [])
                    self.assertIn(DEADLINE_PASSED, checked['quiet_state'])
                    self.assertIn('Even out the price', checked['quiet_state'])
                    self.assertEqual(checked['original_proposal']['assets_sent'], ['g'])
                    self.assertEqual(checked['original_proposal']['assets_received'], [trade_fixture.BURROW])
                    self.assertEqual(fixture.state(page), draft)
                else:
                    self.assertGreater(values['sent'], 700)
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                self.assertFalse(any(path.endswith('/generate') for path, _ in fixture.requests))
