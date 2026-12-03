"""Matched disposable Week 13 roster with a recorded bye and distinct score gaps."""
import asyncio
from copy import deepcopy
from datetime import datetime, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from routes.matchups import create_matchups_router
from services.matchup_season import prepare_season_matchups, season_week_view
from src.core.intelligence.team_strength import prepare_for_data
from tests.projection_coverage_fixture import prepared


def reason_fixture(owner, *, one_qb=False):
    import dtos_app

    fixture, data, service = prepared(owner)
    slots = ['QB', 'RB', 'WR'] if one_qb else ['QB', 'RB', 'WR', 'TE', 'FLEX', 'SUPER_FLEX']
    data['week'] = 13
    data['nfl_state']['week'] = 13
    league = data['league']
    league.update(name='Granite format fixture' if one_qb else 'Day Traders format fixture',
                  roster_positions=slots + ['BN'] * 4)
    league['settings'].update(leg=13, last_scored_leg=12, best_ball=0)
    if one_qb:
        league['scoring_settings'] = {**league['scoring_settings'], 'pass_td': 6}
        data['scoring_settings'] = league['scoring_settings']
    henry = dict(data['players'].pop('1-r'), id='584', player_id='584',
                 name='Derrick Henry', full_name='Derrick Henry', team='BAL')
    data['players']['584'] = henry
    data['players']['1-t']['injury_status'] = 'Out'
    data['players']['1-rb-ir'] = dict(henry, id='1-rb-ir', player_id='1-rb-ir',
                                    name='Reserve Fixture', injury_status='IR', roster_slot='IR')
    data['teams'][0]['players'] = [deepcopy(henry if player['id'] == '1-r' else data['players'][player['id']])
                                  for player in data['teams'][0]['players']]
    data['teams'][0]['players'].append(deepcopy(data['players']['1-rb-ir']))
    now = datetime.now(timezone.utc).isoformat()
    payload = [dict(player_id=pid, season=2026, week=13, team=row['team'], position=row['position'],
                    updated_at=now, stats=({'adp_dd_ppr': 103} if pid == '1-w' else
                                          {'rec': 0} if pid == '1-q' else {'rec': 7}))
               for pid, row in data['players'].items() if pid != '584']
    service.publish_horizon({13: payload}, data=data, league_id=league['league_id'], season=2026, current_week=13)
    with patch('services.global_evidence.retained_global_evidence', return_value=None):
        prepare_for_data(service, data, bye_evidence={'season': 2026, 'reference': 'fixture-nfl-byes',
                                                     'player_weeks': {'584': 13}})
    rows = [dict(roster_id=rid, matchup_id=1, points=0, starters=ids[:len(slots)], players=ids)
            for rid, ids in ((1, ['1-q', '584', '1-w', '1-t', '1-f', '1-s']),
                             (2, ['2-q', '2-r', '2-w', '2-t', '2-f', '2-s']))]
    past = [dict(row, points=99 + index, starters_points=[0] * len(slots)) for index, row in enumerate(rows)]

    async def fetch(path):
        return past if path.endswith('/12') else []

    data['season_matchups'] = asyncio.run(prepare_season_matchups(league, 13, rows, fetch, observed_at=now))
    fixture.f.f.client.app.include_router(create_matchups_router(
        ensure_fresh=AsyncMock(), require_data=lambda: data, page=dtos_app.page))
    owner.enterContext(patch('routes.matchups.current_league_context', return_value=SimpleNamespace(projection=service)))
    return fixture, data, service


class PlayerWeekReasonsTests(unittest.TestCase):
    def test_submitted_lineup_distinguishes_bye_out_zero_source_gap_and_history(self):
        _, data, service = reason_fixture(self)
        side = season_week_view(data, 13, service)['groups']['1'][0]
        rows = {row['player_id']: row for row in side['lineup']}
        self.assertEqual(side['projection_gaps']['bye'], 1)
        self.assertEqual(side['projection_gaps']['absent'], 1)
        self.assertEqual(side['projection_gaps']['missing'], 1)
        self.assertEqual(side['known_subtotal'], 14)
        self.assertIsNone(side['projection'])
        self.assertEqual(rows['584']['participation_label'], 'On bye')
        self.assertEqual(rows['1-q']['projection'], 0)
        self.assertEqual(rows['1-t']['projection'], 7)
        self.assertEqual(rows['1-t']['participation_label'], 'Out')
        self.assertEqual(side['reserve'][0]['participation_label'], 'Injured reserve')
        past = season_week_view(data, 12, service)['groups']['1'][0]
        self.assertEqual(past['actual'], 99)
        self.assertTrue(all(row['actual'] == 0 for row in past['lineup']))
        self.assertTrue(all(not row.get('participation_label') and not row['status'] for row in past['lineup']))

    def test_second_format_and_foreign_publication_do_not_borrow_availability(self):
        from services.player_projection_view import player_projection_view

        _, data, service = reason_fixture(self, one_qb=True)
        view = season_week_view(data, 13, service)['groups']['1'][0]
        self.assertEqual(view['expected_slots'], 3)
        self.assertEqual(view['known_subtotal'], 0)
        self.assertEqual(view['supported_slots'], 1)
        self.assertEqual(view['projection_gaps']['bye'], 1)
        self.assertEqual(view['projection_gaps']['missing'], 1)
        self.assertEqual(view['projection_gaps']['absent'], 0)
        pinned = service.snapshot()
        foreign = SimpleNamespace(snapshot=lambda: {**pinned, 'league_id': 'different-league'})
        view = player_projection_view(data, '584', foreign, 13)
        self.assertIsNone(view.get('participation_label'))
        self.assertIsNone(view['value'])
        past = player_projection_view(data, '1-t', service, 12)
        self.assertIsNone(past.get('participation_label'))

    def test_submitted_starter_matchup_and_dossier_agree_on_phone(self):
        from playwright.sync_api import sync_playwright
        from tools.validation.browser_runtime import launch_chromium

        editor, _, _ = reason_fixture(self)
        with sync_playwright() as engine:
            browser = launch_chromium(engine, headless=True)
            try:
                for width in (320, 390):
                    with self.subTest(width=width):
                        page = editor.f.browser_page(browser, width, 844)
                        try:
                            for path, selector in (
                                ('/teams/1#my-team-submitted', '#my-team-submitted a[href*="/players/584?"]'),
                                ('/matchups/1?week=13', '.matchup-player:has(a[href^="/players/584?"])'),
                                ('/players/584?week=13', '#player-weekly-projections'),
                            ):
                                self.assertEqual(page.goto('https://dtos.test' + path).status, 200)
                                row = page.locator(selector).first
                                self.assertTrue(row.is_visible())
                                self.assertIn('On bye', row.inner_text())
                                self.assertNotIn('Sleeper Unavailable', row.inner_text())
                                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                            page.goto('https://dtos.test/matchups/1?week=13')
                            self.assertIn('1 on bye', page.locator('.matchup-projected').first.inner_text())
                            self.assertIn('1 missing a player projection', page.locator('.matchup-projected').first.inner_text())
                            out = page.locator('.matchup-player:has(a[href^="/players/1-t?"])').first.inner_text()
                            self.assertIn('Out', out)
                            self.assertIn('excluded from subtotal', out)
                            self.assertIn('7.00', out)
                        finally:
                            page.close()
            finally:
                browser.close()
