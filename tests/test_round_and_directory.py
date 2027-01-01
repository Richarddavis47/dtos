"""Authenticated destination and paired actuals, independently of lineup estimates."""
import asyncio
import unittest
from unittest.mock import AsyncMock, patch
from urllib.parse import urlsplit

from services.matchup_season import season_week_view
from src.core.intelligence.season_calendar import season_calendar
from src.ui.badges import franchise_season_result
from src.ui.club import matchup
from src.ui.league_hub import matchup_preview
from src.ui.matchup_season import render_season_week
from tests.test_batch6_matchup_season import fixture
from tests.test_my_team_league_depth import authenticated_depth


def championship():
    data, service, _ = fixture()
    data['season_matchups']['brackets'] = {'winners_bracket': [
        {'m': 5, 'r': 3, 't1': 1, 't2': 2, 'p': 1}]}
    data['week'] = 17
    data['league']['settings'].update(leg=17, last_scored_leg=16)
    data['season_matchups']['calendar_reference'] = season_calendar(data['league'])['reference']
    for team, name in zip(data['teams'], ('Chase Bank', 'Mears30')):
        team['team_name'] = name
    for week, scores in ((16, (127.98, 187.84)), (17, (48.50, 17.60))):
        for row, score in zip(data['season_matchups']['weeks'][str(week)]['rows'], scores):
            row.update(points=score, matchup_id=week)
    return data, service


class ChampionshipTests(unittest.TestCase):
    def test_active_two_week_opposite_leaders(self):
        from services.weekly_report import weekly_facts
        from services.weekly_report_stories import compose_report
        data, service = championship()
        full = season_week_view(data, 17, service)
        short = season_week_view(data, 17, service, preview_roster_id=1)
        for view in (short, full):
            sides = view['groups']['17']
            self.assertEqual([s['round_to_date'] for s in sides], [176.48, 205.44])
            self.assertTrue(all(s['round_actual'] is None for s in sides))
        for body in (matchup(short, 1, 17), matchup_preview(17, short, 1, ''),
                     render_season_week(full), render_season_week(full, matchup_id='17')):
            for value in ('176.48', '205.44', '28.96', 'Week 17 · 48.50 vs 17.60 · +30.90'):
                self.assertIn(value, body)
            self.assertNotIn('wins the round', body)
        packet = weekly_facts(data, 17, service)
        self.assertIsNone(packet['matchups'][0]['round_winner'])
        self.assertIn('176.48', str(compose_report(packet)['around_the_league']))

    def test_pair_integrity_override_and_no_hindsight(self):
        data, service = championship()
        weeks = data['season_matchups']['weeks']
        def totals():
            return [s['round_to_date'] for s in season_week_view(data, 17, service)['groups']['17']]
        weeks['17']['rows'][0]['custom_points'] = 0
        self.assertEqual(totals(), [127.98, 205.44])
        weeks['17']['rows'][1]['custom_points'] = -59.86
        self.assertEqual(totals(), [127.98, 127.98])
        weeks['16']['rows'][1]['matchup_id'] = 9
        self.assertEqual(totals(), [None, None])
        weeks['16']['rows'][1]['matchup_id'] = 16
        weeks['16']['rows'][0]['points'] = None
        self.assertEqual(totals(), [None, None])
        weeks['16']['rows'][0]['points'] = 129
        self.assertEqual(totals(), [129, 127.98])
        earlier = season_week_view(data, 16, service, evidence_through_week=16)
        self.assertEqual(earlier['groups']['16'][1]['round_to_date'], 187.84)
        weeks['16']['rows'].append(weeks['16']['rows'][0])
        self.assertEqual(totals(), [None, None])

    def test_regular_second_postseason_first(self):
        data, _ = championship()
        history = dict(season_context=dict(status='complete', season=2025, sleeper_season=2025,
                                            sleeper_season_league_id='A'), historical_roster_ids=[1, 2],
                       result=dict(champion_roster_id=1, runner_up_roster_id=2, championship_roster_ids=[2, 1]))
        with patch('services.history.season_archive_section', return_value=history):
            body = franchise_season_result(data, 2025, 1, 2)
            self.assertIn('2025 regular season · 2nd', body)
            self.assertIn('2025 postseason · League champion', body)
            history['season_context']['sleeper_season_league_id'] = 'different'
            self.assertNotIn('champion', franchise_season_result(data, 2025, 1, 2))


class GradeRetryTests(unittest.IsolatedAsyncioTestCase):
    async def test_single_pressure_retry_and_generation_fence(self):
        from types import SimpleNamespace
        from services.league_maintenance import ensure_fois_refresh
        from src.core.league_runtime import LeagueRuntime, RuntimeState
        from src.platform.fois_admission import FOISMemoryDeferred
        for changed in (True, False):
            runtime = LeagueRuntime('one', status=RuntimeState.WARM)
            runtime.state['data'] = {'league': {'league_id': 'one'}}
            runtime.canonical_context = SimpleNamespace(fois_state='retained')
            generate = AsyncMock(side_effect=[FOISMemoryDeferred(), [SimpleNamespace(generated_at='later')]])
            with patch('src.platform.fois_admission.require_fois_headroom'):
                ensure_fois_refresh(runtime, generate)
                await asyncio.gather(*tuple(runtime.background_tasks))
                self.assertEqual(runtime.canonical_context.fois_state, 'retained')
                if changed:
                    runtime.fois_publication_revision += 1
                runtime.lifecycle['fois_retry_after_monotonic'] = 0
                # Advance just the delayed retry, keeping real event-loop scheduling.
                waiting = next(t for t in runtime.background_tasks if t.get_name() == 'dtos-league-grade-retry')
                waiting.cancel()
                await asyncio.gather(waiting, return_exceptions=True)
                from services.league_maintenance import _schedule_grade_retry
                _schedule_grade_retry(runtime, generate, runtime.fois_publication_revision - int(changed))
                while runtime.background_tasks:
                    await asyncio.gather(*tuple(runtime.background_tasks))
                self.assertEqual(generate.await_count, 1 if changed else 2)
                self.assertEqual(runtime.canonical_context.fois_state, 'retained' if changed else 'ready')


class LeagueDirectoryTests(unittest.TestCase):
    def test_power_destination_from_signed_in_league(self):
        import dtos_app
        from routes.home import create_home_router
        from fastapi.staticfiles import StaticFiles
        from playwright.sync_api import sync_playwright
        from tools.validation.browser_runtime import launch_chromium
        boundary, _ = authenticated_depth(self)
        client = boundary.client
        client.app.include_router(create_home_router(ensure_fresh=AsyncMock(), require_data=lambda: boundary.data,
                                                     page=dtos_app.page))
        client.app.mount('/static', StaticFiles(directory='static'))
        with sync_playwright() as runner:
            browser = launch_chromium(runner, headless=True)
            page = browser.new_page(viewport={'width': 320, 'height': 432}, has_touch=True)
            page.set_default_timeout(5000)

            def serve(route):
                url = urlsplit(route.request.url)
                if url.hostname != 'dtos.test' or route.request.method != 'GET':
                    return route.abort()
                result = client.get(url.path + ('?' + url.query if url.query else ''))
                route.fulfill(status=result.status_code, content_type=result.headers.get('content-type'), body=result.content)

            page.route('**/*', serve)
            page.goto('https://dtos.test/league')
            page.get_by_role('link', name='Power rankings', exact=True).tap()
            for origin in (None, '/teams/power#power', '/teams#power'):
                if origin:
                    page.goto('https://dtos.test' + origin)
                page.locator('#power h2').wait_for()
                self.assertEqual(page.locator('#power h2').inner_text(), 'Power rankings')
                self.assertEqual(page.locator('#power .ds-you').count(), 1)
                self.assertGreater(page.locator('#power details').count(), 1)
            page.locator('#power summary').first.click()
            page.locator('#power details a').first.click()
            self.assertEqual(page.locator('#power').count(), 0)
            page.go_back()
            page.locator('#power h2').wait_for()
            page.goto('https://dtos.test/teams')
            self.assertEqual(page.locator('#full-roster').count(), 1)
            browser.close()


class RecordNavigationTests(unittest.TestCase):
    def test_duplicate_surnames_and_punctuation_keep_identity(self):
        from tests.test_historical_asset_graph import HistoricalAssetGraphTests
        case = HistoricalAssetGraphTests()
        case.setUp()
        self.addCleanup(case.tearDown)
        case.current_data['players'].update({
            '720': {'full_name': "D.J. O'Neal Jr."}, '721': {'full_name': 'D.J. O’Neal Jr.'}})
        graph = case.graph()
        for term in ('DJ Oneal', "O'Neal", 'O’Neal Jr', 'D.J.'):
            matches = [row['canonical_url'] for row in graph.search(term)]
            self.assertEqual(matches, ['/players/720', '/players/721'])
        self.assertFalse(graph.search(' ' * 50))
        self.assertFalse(graph.search('none' * 40))

    def test_transaction_clock_keeps_dates_and_identifies_repeated_hour(self):
        from routes.transactions import _format_refresh_time
        self.assertEqual(_format_refresh_time('2026-12-31'), 'Dec 31, 2026')
        self.assertIn('1:30 AM EDT', _format_refresh_time('2026-11-01T05:30:00Z'))
        self.assertIn('1:30 AM EST', _format_refresh_time('2026-11-01T06:30:00Z'))
        self.assertIn('timezone not recorded', _format_refresh_time('2026-11-01T01:30:00'))
