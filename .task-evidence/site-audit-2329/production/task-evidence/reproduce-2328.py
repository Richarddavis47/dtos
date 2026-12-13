"""Source-to-screen controls for league names and current playoff game evidence."""
import asyncio
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import os
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import sync_playwright

from routes.historical_assets import create_historical_assets_router
from routes.matchups import create_matchups_router
from routes.navigation import create_navigation_router
from services import global_evidence
from services.matchup_season import prepare_season_matchups, season_week_view
from services.pick_watchlist import home_pick_movement
from src.core.data_platform.global_evidence import GlobalEvidenceStore
from src.core.data_platform.schedule_ingestion import ingest_schedule
from src.core.history_context.metadata import MinimalMetadataStore
from src.core.intelligence.pick_context import RANGE_METHOD, publish_pick_context, record_range_history
from src.global_evidence_worker import run_job
from tests import test_trade_actionable_week as replay
from tests import test_accounts_v11060 as account_fixture
from tests import test_pick_watch_and_roster_market as picks
from tools.validation.browser_runtime import launch_chromium


CLOCK = datetime(2026, 12, 12, 22, tzinfo=timezone.utc)
RECENT = '2026-12-12T18:00:00+00:00'
SCHEDULE = (
    'game_id,season,week,gameday,gametime,home_team,away_team,game_type,home_score,away_score,result,total,overtime\n'
    'future,2026,14,2026-12-13,13:00,BUF,ATL,REG,,,,,\n'
    'complete,2026,14,2026-12-10,20:15,CIN,NE,REG,9,10,-1,19,0\n'
)


class SiteAcceptanceTests(unittest.TestCase):
    def capture(self, page, name, width):
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
        if evidence := os.getenv('DTOS_SITE_ACCEPTANCE_OUTPUT'):
            page.screenshot(path=str(Path(evidence) / f'before-{name}-{width}.png'))

    def test_account_and_league_picker_resolve_resident_and_restored_names(self):
        fixture = account_fixture.MultiLeagueOnboardingTests()
        fixture.setUp()
        self.addCleanup(fixture.tearDown)
        league = account_fixture._league('100', 2026, name='Day Traders')
        second = account_fixture._league('200', 2026, name='Second League')
        fixture.store.upsert_membership(fixture.account_id, league, 'user-a', 1, 'Manager', 'active')
        fixture.store.upsert_membership(fixture.account_id, second, 'user-a', 1, 'Former name', 'active')
        other, _ = fixture.service.create_account('other', 'Other', 'a secure password')
        fixture.store.link_sleeper(other, sleeper_user_id='user-b', username='other', display_name='Other')
        fixture.store.upsert_membership(other, league, 'user-b', 2, 'Another old name', 'active')
        fixture.store.activate(other, '100')
        other_token, _ = fixture.service.new_session(other)
        fixture._member_mocks(second)
        first = {'league': league, 'teams': [
            {'roster_id': 1, 'owner_id': 'primary-a', 'co_owners': ['user-a'],
             'owner': 'Manager', 'team_name': 'Chase Bank', 'verified_franchise_name': 'Chase Bank'},
            {'roster_id': 2, 'owner_id': 'user-b', 'co_owners': [],
             'owner': 'Other', 'team_name': 'Other', 'verified_franchise_name': 'Other'},
        ]}
        restored = json.loads(json.dumps({'league': second, 'teams': [
            {'roster_id': 1, 'owner_id': 'user-a', 'co_owners': [],
             'owner': 'Manager', 'team_name': 'New team name', 'verified_franchise_name': 'New team name'},
        ]}))
        residents = {'100': SimpleNamespace(state={'data': first}),
                     '200': SimpleNamespace(state={'data': restored})}
        fixture.runtime.resident = residents.get
        with fixture.client() as client, sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                for width in (320, 390, 1280):
                    page = browser.new_page(viewport={'width': width, 'height': 844})
                    page.route('**/*', lambda route: picks.WatchlistTests.bridge(route, client))
                    self.assertEqual(page.goto('http://fixture/account').status, 200)
                    self.assertIn('Your team: Manager', page.locator('body').inner_text())
                    self.assertIn('Sleeper username: manager', page.locator('body').inner_text())
                    self.capture(page, 'account', width)
                    page.get_by_role('link', name='Your leagues', exact=True).click()
                    body = page.locator('body').inner_text()
                    self.assertEqual(body.count('Your team:'), 4)
                    self.assertIn('Your team: Manager', body)
                    self.assertIn('Your team: Former name', body)
                    self.capture(page, 'your-leagues', width)
                    page.close()
            finally:
                browser.close()
    def test_drawn_playoff_watch_reuses_published_schedule_without_projection_or_page_work(self):
        import dtos_app

        with TemporaryDirectory() as directory, patch.object(global_evidence, '_current_schedule', {}, create=True):
            path = Path(directory) / 'evidence.sqlite3'
            store = GlobalEvidenceStore(path)
            transport = httpx.MockTransport(lambda _: httpx.Response(200, text=SCHEDULE))
            with httpx.Client(transport=transport) as client:
                ingest_schedule(client, store, season=2026, retrieved_at=RECENT, temporary_directory=Path(directory))
            for width, flex, rounds in ((320, True, 1), (390, False, 2), (1280, True, 0)):
                fixture = replay.ActionableTradeWeekTests.fixture(self, superflex=flex, current=14)
                data = fixture.data
                league = data['league']
                league['status'] = 'post_season'
                league['settings'].update(playoff_round_type=rounds, playoff_teams=4 if rounds == 2 else 6)
                data['teams'][0]['team_name'] = 'Chase Bank'
                data['teams'][1]['team_name'] = 'Granite Franchise'
                rows = data['season_matchups']['weeks']['14']['rows']
                rows[0]['points'], rows[1]['points'] = 0, 6.5
                rows[0]['players_points'] = {}
                rows[1]['players_points'] = {}
                rows[1]['matchup_id'] = rows[0]['matchup_id']
                rows[1]['starters'][2] = '0'
                # One active player has a verified football identity and no admitted game.
                data['players'][replay.BIJAN]['team'] = 'SEA'
                next(p for p in data['teams'][0]['players'] if p['id'] == replay.BIJAN)['team'] = 'SEA'

                async def fetch(path):
                    if path.endswith('/winners_bracket'):
                        return [{'m': 1, 'r': 1, 't1': 1, 't2': 2}]
                    return []

                data['season_matchups'] = asyncio.run(prepare_season_matchups(
                    league, 14, rows, fetch, observed_at=RECENT, nfl_state=data.get('nfl_state')))
                data.pop('team_strength')
                self.assertEqual(len(data['season_matchups']['brackets']['winners_bracket']), 1)
                projection = SimpleNamespace(snapshot=lambda: None)
                def read_at_kickoff(*args, **kwargs):
                    return season_week_view(*args, **kwargs, now=CLOCK)

                app = fixture.auth.client.app
                app.include_router(create_matchups_router(ensure_fresh=AsyncMock(), require_data=lambda: data,
                                                           page=dtos_app.page))
                app.mount('/static', StaticFiles(directory='static'))
                with patch('routes.matchups.season_week_view', side_effect=read_at_kickoff), \
                     patch('routes.matchups.projection_service', projection), \
                     patch('services.global_evidence.retained_global_evidence',
                           side_effect=AssertionError('Read tried to prepare the schedule')), \
                     fixture.browser(width, 844) as page:
                    page.context.new_cdp_session(page).send(
                        'Emulation.setTimezoneOverride', {'timezoneId': 'America/New_York'})
                    self.assertEqual(page.goto('https://dtos.test/matchups/1?week=14').status, 200)
                    watch = page.get_by_role('region', name='Playoff Matchup Watch')
                    text = watch.inner_text()
                    self.assertIn('Chase Bank', text)
                    self.assertIn('Granite Franchise', text)
                    self.assertIn('Sleeper score so far · 0.00', text)
                    self.assertNotIn('Next verified kickoff', text)
                    self.assertNotIn('Completed games', text)
                    watch.scroll_into_view_if_needed()
                    self.capture(page, 'playoff-watch', width)
                    self.assertEqual(fixture.requests, [])

if __name__ == '__main__':
    unittest.main(verbosity=2)
