"""Prepared roster opportunities and contextual Trade For handoff."""
from copy import deepcopy
import os
from pathlib import Path
from unittest import TestCase
from unittest.mock import AsyncMock, patch

from fastapi.staticfiles import StaticFiles
from routes.navigation import create_navigation_router
from routes.teams import create_teams_router
from src.core.intelligence.win_now_targets import targets
from tests import test_trade_actionable_week as replay


class RosterTargetTests(TestCase):
    def fixture(self, **kwargs):
        return replay.ActionableTradeWeekTests.fixture(self, **kwargs)

    def read(self, f):
        return targets(f.data, 1, f.data['team_strength'], f.f.reader, now=replay.OBSERVED)[0]

    def test_locked_week_superflex_without_market_and_incomplete_projection(self):
        f = self.fixture()
        f.data['market_data'] = {}
        original = deepcopy(f.data['teams'])
        rows = self.read(f)
        self.assertEqual((rows[0]['pid'], rows[0]['week'], rows[0]['gain'], rows[0]['price']),
                         (replay.BURROW, 14, 20, None))
        self.assertEqual(original, f.data['teams'])
        self.assertLessEqual(len(rows), 3)
        f.data['league']['total_rosters'] = 42
        self.assertFalse(self.read(f))
        self.assertFalse(self.read(self.fixture(missing_week=True)))

    def test_open_one_qb_and_best_ball_excludes_out(self):
        f = self.fixture(superflex=False, played=False)
        self.assertEqual(self.read(f)[0]['week'], 13)
        f = self.fixture(played=False)
        f.data['league']['settings']['best_ball'] = 1
        self.assertIn(replay.BURROW, [r['pid'] for r in self.read(f)])
        f.data['players'][replay.BURROW]['injury_status'] = 'Out'
        self.assertNotIn(replay.BURROW, [r['pid'] for r in self.read(f)])
        f.data['league']['settings']['disable_trades'] = 1
        self.assertFalse(self.read(f))

    def test_phone_handoff(self):
        import dtos_app
        for width in (320, 390):
            f = self.fixture(superflex=width == 320)
            f.auth.client.app.include_router(create_teams_router(ensure_fresh=AsyncMock(),
                require_data=lambda: f.data, state={'data': f.data}, page=dtos_app.page))
            f.auth.client.app.include_router(create_navigation_router())
            f.auth.client.app.mount('/static', StaticFiles(directory='static'))
            with patch('routes.teams.projection_service', f.f.reader), patch('src.core.intelligence.win_now_targets.datetime') as clock, f.browser(width) as page:
                clock.now.return_value = replay.OBSERVED
                page.goto('https://dtos.test/teams/1')
                panel = page.locator('#win-now-targets')
                self.assertIn('Week 14', panel.inner_text(timeout=3000))
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                if folder := os.getenv('DTOS_TARGET_CAPTURE'):
                    panel.screenshot(path=str(Path(folder) / f'targets-{width}.png'))
                panel.get_by_text('Trade For Joe Burrow').click()
                page.wait_for_url('**/trades/trade-for?**')
                self.assertIn('asset_id=6770', page.url)
                page.locator('#trade-context').get_by_text('Active league', exact=False).wait_for()
                self.assertIn('Joe Burrow', page.locator('body').inner_text())
                self.assertFalse(f.requests)
                page.locator('#dtos-back').click()
                page.wait_for_url('**/teams/1**')
                self.assertTrue(panel.is_visible())
                page.goto('https://dtos.test/teams/2')
                self.assertEqual(panel.count(), 0)
