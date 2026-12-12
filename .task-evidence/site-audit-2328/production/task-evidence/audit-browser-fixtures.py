"""Render the build 2328 audit changes with disposable prepared league data."""
from datetime import datetime, timedelta, timezone
import asyncio
from pathlib import Path
import json
from unittest import TestCase, TextTestRunner
from unittest.mock import AsyncMock, patch

from routes.front_offices import create_front_offices_router
from routes.history import create_history_router
from routes.matchups import create_matchups_router
from routes.navigation import create_navigation_router
from routes.teams import create_teams_router
from services.matchup_season import prepare_season_matchups, season_week_view
from src.core.intelligence.trade_window import DEADLINE_PASSED
from tests import test_trade_actionable_week as replay
from tests.test_pick_watch_and_roster_market import pick_fixture
import dtos_app
from fastapi.staticfiles import StaticFiles

OUTPUT = Path('/evidence/task-evidence')
CLOCK = replay.OBSERVED
RESULTS = []


class AuditJourney(TestCase):
    def snapshot(self, page, name, heading, width):
        panel = page.get_by_role('heading', name=heading, exact=True).first
        panel.wait_for()
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
        panel.scroll_into_view_if_needed()
        page.screenshot(path=str(OUTPUT / f'audit-{name}-{width}.png'), animations='disabled')
        RESULTS.append(dict(case=name, width=width, rendered=True, max_document_width=width))

    def test_disposable_postseason_journeys(self):
        for width, superflex in ((320, True), (390, False), (1280, True)):
            fixture = replay.ActionableTradeWeekTests.fixture(
                self, superflex=superflex, current=14, deadline=13, played=True,
                bracket=({'m': 1, 'r': 1, 't1': 1, 't2': 2},))
            data = fixture.data
            league = data['league']
            league['status'] = 'post_season'
            data['teams'][0]['team_name'] = 'Chase Bank'
            data['teams'][1]['team_name'] = 'Other Franchise'
            week = data['season_matchups']['weeks']['14']
            week['rows'][1]['matchup_id'] = week['rows'][0]['matchup_id']
            week['rows'][0]['players_points']['b'] = 0
            prior_weeks = data['season_matchups']['weeks']

            async def sleeper(path):
                if path.endswith('/winners_bracket'):
                    return [{'m': 1, 'r': 1, 't1': 1, 't2': 2}]
                if path.endswith('/losers_bracket'):
                    return []
                return prior_weeks[path.rsplit('/', 1)[-1]]['rows']

            data['season_matchups'] = asyncio.run(prepare_season_matchups(
                league, 14, week['rows'], sleeper, observed_at=CLOCK.isoformat(), nfl_state=data.get('nfl_state')))
            for team in data['teams']:
                team.update(wins=8, losses=5, ties=0, points_for=2151.44,
                            official_standing_rank=team['roster_id'])
            schedule = data['team_strength']['lineup_review_schedule']
            schedule['games']['14:ATL']['kickoff'] = (CLOCK - timedelta(hours=1)).isoformat()
            data['team_strength']['calendar_reference'] = data['season_matchups']['calendar_reference']
            app = fixture.auth.client.app
            rendering = dict(require_data=lambda: data, page=dtos_app.page)
            app.include_router(create_history_router(league_id=league['league_id'], **rendering))
            app.include_router(create_front_offices_router(ensure_fresh=AsyncMock(), **rendering))
            app.include_router(create_matchups_router(ensure_fresh=AsyncMock(), **rendering))
            app.include_router(create_teams_router(
                ensure_fresh=AsyncMock(), state={'data': data}, **rendering))
            app.include_router(create_navigation_router())
            app.mount('/static', StaticFiles(directory='static'))
            positions = pick_fixture(league=league['league_id'], superflex=superflex)

            def read_at_kickoff(*args, **kwargs):
                return season_week_view(*args, **kwargs, now=CLOCK)

            with patch('routes.matchups.season_week_view', side_effect=read_at_kickoff), \
                 patch('routes.matchups.projection_service', fixture.f.reader), \
                 patch('routes.teams.projection_service', fixture.f.reader), \
                 fixture.browser(width, 844 if width < 1000 else 900) as page:
                base = 'https://dtos.test'
                for path in ('/', '/front-offices?front_office=1', '/trades/recommended?front_office=1'):
                    self.assertEqual(page.goto(base + path).status, 200)
                    self.assertIn(DEADLINE_PASSED, page.locator('body').inner_text())
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                fixture.ready(page, '/trades/calculator?front_office=1')
                page.select_option('#trade-partner', '2')
                fixture.select(page, 'sent', replay.BIJAN if superflex else 'g')
                fixture.select(page, 'received', replay.BURROW)
                with page.expect_response(lambda response: response.url.endswith('/api/trades/balance')) as preview:
                    page.locator('#trade-balance-offer').click()
                self.assertEqual(preview.value.status, 200, preview.value.text())
                with page.expect_response(lambda response: response.url.endswith('/api/trades/evaluate')) as manual:
                    page.locator('#trade-run').click()
                self.assertEqual(manual.value.status, 200, manual.value.text())
                context = manual.value.json()['evaluation']['decision_context']
                self.assertEqual(context['lineup_timing']['sides']['active']['state'], 'closed')
                page.locator('#trade-window-closed').scroll_into_view_if_needed()
                page.screenshot(path=str(OUTPUT / f'audit-manual-calculator-{width}.png'), animations='disabled')
                self.assertEqual(page.goto(base + '/history/2026').status, 200)
                self.assertIn('Provisional standings', page.locator('body').inner_text())
                self.assertIn('Published Sleeper bracket', page.locator('body').inner_text())
                page.get_by_text('View recorded playoff results', exact=True).press('Enter')
                self.snapshot(page, 'season-bracket', 'Postseason', width)
                self.assertEqual(page.goto(base + '/matchups/1?week=14').status, 200)
                watch = page.get_by_role('region', name='Playoff Matchup Watch')
                watch.wait_for()
                for expected in ('Sleeper score so far', 'Next verified kickoff', 'could not be confirmed'):
                    self.assertIn(expected, watch.inner_text())
                self.snapshot(page, 'playoff-matchup-watch', 'Playoff Matchup Watch', width)
                self.assertEqual(page.goto(base + '/teams/1').status, 200)
                self.snapshot(page, 'my-team', 'Starting lineup outlook', width)
                self.assertFalse(any(path.endswith('/generate') for path, _ in fixture.requests))
                data.update(positions)
                self.assertEqual(page.goto(base + '/').status, 200)
                self.snapshot(page, 'pick-watch', 'Pick Watch', width)
                section = page.get_by_role('heading', name='Pick Watch', exact=True).locator('..')
                self.assertIn('Early → Late', section.inner_text())
                self.assertIn('Week3 is a bigger joke', section.inner_text())
                self.assertEqual(section.get_by_role('link').first.get_attribute('href'), '/picks/PICK-2027-R1-ORIG1')


if __name__ == '__main__':
    import subprocess
    import sys

    received = TextTestRunner(verbosity=2).run(AuditJourney('test_disposable_postseason_journeys'))
    result = {'candidate': subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
              'tree': subprocess.check_output(['git', 'rev-parse', 'HEAD^{tree}'], text=True).strip(),
              'fixtures': RESULTS, 'passed': received.wasSuccessful(),
              'physical_iphone_safari': False, 'signed_in_production': False,
              'memory_cap_bytes': int(Path('/sys/fs/cgroup/memory.max').read_text())}
    (OUTPUT / 'audit-browser-exact.json').write_text(json.dumps(result, indent=2) + '\n')
    sys.exit(not received.wasSuccessful())
