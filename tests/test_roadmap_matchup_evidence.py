"""Archived projections and current coverage through the shared matchup routes."""
import asyncio
import copy
import os
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit
import unittest
from unittest.mock import AsyncMock, Mock, patch

from playwright.sync_api import sync_playwright

from routes.accounts import create_accounts_router
from routes.matchups import create_matchups_router
from services.matchup_projections import capture_pregame
from services.matchup_season import prepare_season_matchups, season_week_view
from src.core.fois.process_execution import compact_fois_input
from src.core.intelligence.lineup_review import METHOD as SCHEDULE_METHOD
from src.core.projection_intelligence.service import ProjectionService
from src.platform.account_context import current_account
from tests import test_personal_rankings as accounts
from tools.validation.browser_runtime import launch_chromium

DAY = '1313066632158924800'
GRANITE = '1314695233040052224'
WEEK = 11
LINEUP_CLOCK = '2026-11-19T12:00:00+00:00'
PROJECTION_CLOCK = '2026-11-19T13:00:00+00:00'
KICKOFF = '2026-11-20T01:15:00+00:00'


def prepared(data, rows, *, observed_at=LINEUP_CLOCK, previous=None):
    async def fetch(path):
        return rows if f'/matchups/{WEEK}' in path else []

    return asyncio.run(prepare_season_matchups(data['league'], data['week'], rows if data['week'] == WEEK else [],
                                               fetch, observed_at=observed_at, previous=previous))


def fixture(folder, league_id, *, partial=False):
    is_day = league_id == DAY
    scoring = {'pass_td': 4 if is_day else 6, 'rec': 1}
    slots = ['QB', 'SUPER_FLEX', 'WR', 'TE'] if is_day else ['QB', 'WR']
    league = {'league_id': league_id, 'name': 'Day Traders' if is_day else 'Granite Gridiron',
              'season': '2026', 'sport': 'nfl', 'status': 'in_season', 'scoring_settings': scoring,
              'roster_positions': slots + ['BN'], 'settings': {'best_ball': 0, 'leg': WEEK,
              'last_scored_leg': WEEK - 1, 'start_week': 1, 'playoff_week_start': 15,
              'playoff_teams': 6, 'playoff_round_type': 0, 'playoff_type': 0}}
    rosters = (2, 10) if is_day else (6, 10)
    data = {'league': league, 'week': WEEK, 'teams': [], 'players': {}}
    rows, payload = [], []
    for side, roster_id in enumerate(rosters):
        starters = []
        for index, slot in enumerate(slots):
            pid = f'{roster_id}{index + 1}'
            position = 'QB' if slot == 'SUPER_FLEX' else slot
            is_empty = partial and side == 0 and index == 1
            starters.append('0' if is_empty else pid)
            data['players'][pid] = {'id': pid, 'full_name': f'Week Eleven Fixture {pid}',
                                    'position': position, 'team': 'DAL'}
            if not (partial and side == 0 and index == 2):
                stats = {'pass_td': 2} if index == 0 else {'rec': 0}
                payload.append({'player_id': pid, 'season': '2026', 'week': WEEK,
                                'team': 'DAL', 'position': position, 'stats': stats})
        rows.append({'roster_id': roster_id, 'matchup_id': 1, 'points': 0,
                     'starters': starters, 'players': [pid for pid in starters if pid != '0']})
        data['teams'].append({'roster_id': roster_id, 'team_name': f'{league["name"]} Fixture {roster_id}'})
    data['season_matchups'] = prepared(data, rows)
    data['team_strength'] = {'lineup_review_schedule': {'method': SCHEDULE_METHOD, 'season': 2026,
        'games': {f'{WEEK}:DAL': {'kickoff': KICKOFF, 'reference': 'fixture-scheduled-kickoff'}}}}
    service = ProjectionService(Path(folder) / f'{league_id}.sqlite3', league_id=league_id)
    with patch('src.core.projection_intelligence.service._now', return_value=PROJECTION_CLOCK):
        service.publish_horizon({WEEK: payload}, data=data, league_id=league_id, season=2026, current_week=WEEK)
    return data, rows, service


def finish(data, rows, *, preserve_archive=True):
    last = data['season_matchups']
    if preserve_archive:
        archive = capture_pregame(data, data['projection_intelligence'])
        assert archive is not None
        last['pregame'] = {str(WEEK): archive}
    data['week'] = WEEK + 1
    data['league']['settings'].update(leg=WEEK + 1, last_scored_leg=WEEK)
    # Official totals from the public Week 11 Sleeper endpoint for the fixture pair.
    scores = (158.56, 98.60) if data['league']['league_id'] == DAY else (122.28, 98.64)
    for row, score in zip(rows, scores):
        row['points'] = score
    data['season_matchups'] = prepared(data, rows, previous=last, observed_at='2026-11-25T07:00:00+00:00')


class RoadmapMatchupEvidenceTests(unittest.TestCase):
    def editor(self):
        fixture = accounts.PersonalRankingsHTTPTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        return fixture

    def test_capture_rejects_unverified_kickoff_and_late_projection(self):
        editor = self.editor()
        data, _, service = fixture(editor.temp.name, DAY)
        pinned = service.snapshot()
        captured = capture_pregame(data, pinned)
        self.assertEqual(captured['matchups']['1']['teams']['2']['points'], [8, 0, 0, 0])
        no_prepared_row = {**pinned, 'players': {pid: row for pid, row in pinned['players'].items() if pid != '23'}}
        with patch.object(service, 'snapshot', return_value=no_prepared_row):
            starter = season_week_view(data, WEEK, service)['groups']['1'][0]['lineup'][2]
        self.assertIsNone(starter['projection'])
        self.assertEqual(starter['availability_reason'], 'No projection for this player is prepared for this week.')
        self.assertIsNone(capture_pregame(data, {**pinned, 'generated_at': KICKOFF}))
        self.assertIsNone(capture_pregame(data, {**pinned, 'league_id': GRANITE}))
        original = copy.deepcopy(data['season_matchups'])
        data['season_matchups']['weeks'][str(WEEK)]['observed_at'] = KICKOFF
        self.assertIsNone(capture_pregame(data, pinned))
        data['season_matchups'] = original
        data['team_strength']['lineup_review_schedule']['games'].clear()
        self.assertIsNone(capture_pregame(data, pinned))

    def test_historical_reconciliation_keeps_overrides_and_withholds_mismatched_projections(self):
        editor = self.editor()
        data, rows, _ = fixture(editor.temp.name, DAY)
        rows[0]['custom_points'] = 0
        finish(data, rows)
        compact = compact_fois_input(data)['season_matchups']
        self.assertNotIn('pregame', compact)
        self.assertIs(compact['weeks'], data['season_matchups']['weeks'])
        source = SimpleNamespace(snapshot=Mock(side_effect=AssertionError('historical render cannot read the live snapshot')))
        def blurb():
            return season_week_view(data, WEEK, source)['groups']['1'][0]
        side = blurb()
        self.assertEqual(side['actual'], 0)
        self.assertEqual(side['projection'], 8)
        self.assertEqual(side['pregame_observed_at'], PROJECTION_CLOCK)
        self.assertEqual(side['lineup'][1]['projection'], 0)
        stored = data['season_matchups']['weeks'][str(WEEK)]['rows'][0]
        stored['starters'] = ['99', *stored['starters'][1:]]
        self.assertIn('does not match the submitted lineup', blurb()['projection_reason'])
        self.assertEqual(blurb()['actual'], 0)
        data['league']['scoring_settings'] = {'pass_td': 6, 'rec': 1}
        self.assertIn('different or unverified league scoring', blurb()['projection_reason'])
        data['season_matchups'].pop('pregame')
        self.assertEqual(blurb()['projection_reason'], 'No pregame projection was saved for Week 11.')
        self.assertEqual(blurb()['actual'], 0)
        source.snapshot.assert_not_called()

    def test_phone_matchup_list_detail_and_account_league_scope(self):
        import dtos_app
        editor = self.editor()
        day, day_rows, day_service = fixture(editor.temp.name, DAY, partial=True)
        granite, granite_rows, granite_service = fixture(editor.temp.name, GRANITE)
        historical_day = copy.deepcopy(day)
        finish(historical_day, copy.deepcopy(day_rows))
        proof_without_clocks = copy.deepcopy(historical_day)
        saved_without_clocks = proof_without_clocks['season_matchups']['pregame'][str(WEEK)]['matchups']['1']
        saved_without_clocks.pop('projection_observed_at')
        saved_without_clocks.pop('lineup_observed_at')
        unverified_day = copy.deepcopy(proof_without_clocks)
        unverified_day['season_matchups']['pregame'][str(WEEK)]['matchups']['1'].pop('capture_receipt')
        finish(granite, granite_rows, preserve_archive=False)
        datasets = {DAY: day, GRANITE: granite}
        sources = {DAY: day_service, GRANITE: granite_service}
        for account, league, roster in (('account-a', day['league'], 2), ('account-a', granite['league'], 6),
                                         ('account-b', granite['league'], 10)):
            editor.store.upsert_membership(account, league, account, roster, account, 'active')
        editor.store.activate('account-a', DAY)
        editor.store.activate('account-b', GRANITE)

        def active_league():
            return current_account().membership.league_id

        runtime = SimpleNamespace(get=AsyncMock(side_effect=lambda league: datasets[league]))
        editor.app.include_router(create_accounts_router(service=editor.service, runtime_manager=runtime))
        editor.app.include_router(create_matchups_router(ensure_fresh=AsyncMock(), require_data=lambda: datasets[active_league()],
                                                        page=dtos_app.page))
        self.enterContext(patch.object(dtos_app, 'account_store', editor.store))
        self.enterContext(patch('routes.matchups.current_league_context', side_effect=lambda: SimpleNamespace(projection=sources[active_league()])))
        self.enterContext(patch('services.sleeper.sync_sleeper', side_effect=AssertionError('matchup reads cannot sync')))
        engine = self.enterContext(sync_playwright())
        browser = launch_chromium(engine, headless=True)
        self.addCleanup(browser.close)
        for case, league_id, team, expected in (
            ('partial', DAY, 'Day Traders', 'Known submitted-starter subtotal'),
            ('saved', DAY, 'Day Traders', 'Recorded Nov 19, 2026 8:00 AM EST'),
            ('proof-without-clock', DAY, 'Day Traders', 'Pregame projection'),
            ('unverified-capture', DAY, 'Day Traders', 'DTOS couldn’t verify that the saved projection was from before kickoff'),
            ('missing', GRANITE, 'Granite Gridiron', 'No pregame projection was saved for Week 11.'),
        ):
            if case == 'saved':
                datasets[DAY] = historical_day
            elif case == 'proof-without-clock':
                datasets[DAY] = proof_without_clocks
            elif case == 'unverified-capture':
                datasets[DAY] = unverified_day
            if league_id == GRANITE:
                self.assertEqual(editor.client.post(f'/account/leagues/{league_id}/activate', data={'csrf_token': editor.csrf},
                                                    follow_redirects=False).status_code, 303)
            for width, height in ((320, 568), (390, 844)):
                page = browser.new_page(viewport={'width': width, 'height': height})
                self.addCleanup(page.close)

                def transport(route):
                    url = urlsplit(route.request.url)
                    if url.netloc != 'fixture':
                        route.fulfill(status=404)
                        return
                    path = Path(url.path.lstrip('/'))
                    if url.path.startswith('/static/') and path.is_file():
                        route.fulfill(path=str(path))
                        return
                    response = editor.client.get(url.path + ('?' + url.query if url.query else ''))
                    route.fulfill(status=response.status_code, body=response.content,
                                  content_type=response.headers.get('content-type', 'text/html'))

                page.route('**/*', transport)
                for view, path in (('list', '/matchups'), ('detail', '/matchups/1')):
                    self.assertEqual(page.goto(f'http://fixture{path}?week={WEEK}').status, 200)
                    self.assertIn(team, page.locator('.account-context').inner_text())
                    card = page.locator('.season-matchup').first
                    self.assertIn(expected, card.inner_text())
                    if case == 'proof-without-clock':
                        self.assertNotIn('Recorded Nov', card.inner_text())
                        self.assertIn('8.00', card.inner_text())
                    elif case == 'unverified-capture':
                        self.assertIn('158.56', card.inner_text())
                        self.assertNotIn('8.00', card.inner_text())
                    self.assertEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                    if case == 'partial':
                        self.assertIn('8.00', card.inner_text())
                        self.assertIn('2/4 slots projected · 1 empty · 1 missing a player projection', card.inner_text())
                        if view == 'detail':
                            self.assertIn('Empty submitted slot', card.inner_text())
                            self.assertIn('Sleeper did not supply a projection for this player and week', card.inner_text())
                            self.assertIn('0.00', card.locator('[data-dtos-value="0.00"]').first.inner_text())
                    elif case == 'saved':
                        self.assertIn('158.56', card.inner_text())
                        self.assertIn('2/4 slots projected · 1 empty · 1 missing a player projection', card.inner_text())
                    elif case == 'missing':
                        self.assertIn('122.28', card.inner_text())
                    if folder := os.environ.get('DTOS_MATCHUP_EVIDENCE'):
                        page.screenshot(path=str(Path(folder) / f'{league_id}-{case}-{view}-{width}.png'), full_page=True)
                page.close()
        editor.use_account('account-b')
        denied = editor.client.post(f'/account/leagues/{DAY}/activate', data={'csrf_token': editor.csrf}, follow_redirects=False)
        self.assertEqual(denied.status_code, 403)
        self.assertIn('Granite Gridiron Fixture 10', editor.client.get('/matchups/1?week=11').text)
