"""Prepared pick and dated roster evidence through the rendered phone routes."""
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from routes.teams import create_teams_router
from services.pick_watchlist import watchlist
from src.core.intelligence.pick_context import publish_pick_context
from tests import test_dynamic_pick_tiers as picks
from tests import test_market_trend_current_integration as market_fixture
from tests import test_standings_positioning as standings
from tests import test_trade_workspace_batch1 as auth
from tools.validation.browser_runtime import launch_chromium


def pick_fixture(league='league-1', *, superflex=True):
    data = picks.source(league_id=league, superflex=superflex)
    rules = standings.source_fixture()['league']
    rules.update(league_id=league, season='2026', name='Day Traders fixture' if superflex else '1-QB fixture')
    rules['settings'].update(leg=3, last_scored_leg=2, league_average_match=0)
    data.update(league=rules, week=3)
    weeks = {
        '1': [{'roster_id': rid, 'matchup_id': (rid + 1) // 2,
               'points': 120 + rid if rid % 2 else 70 - rid} for rid in range(1, 11)],
        '2': [{'roster_id': rid, 'matchup_id': (rid + 1) // 2,
               'points': 250 if rid == 1 else 150 + rid if rid % 2 == 0 else 100}
              for rid in range(1, 11)],
    }
    # Chase Bank starts last, then wins in Week 2 and leads the 1–1 cohort in Points For.
    weeks['1'][0]['points'] = 2
    weeks['2'][0]['points'] = 500
    for team in data['teams']:
        rid = team['roster_id']
        opponent = rid + 1 if rid % 2 else rid - 1
        wins = sum(rows[rid - 1]['points'] > rows[opponent - 1]['points'] for rows in weeks.values())
        team.update(wins=wins, losses=2-wins, points_for=sum(rows[rid - 1]['points'] for rows in weeks.values()),
                    owner=f'Owner {rid}')
        if rid in (1, 4):
            team['team_name'] = 'Chase Bank' if rid == 1 else 'Week3 is a bigger joke'
    for row in data['pick_ledger']:
        if row['original_roster_id'] == 1 and row['season'] == 2027 and row['round'] == 1:
            row['current_owner_id'] = 4
        row.update(original_team=data['teams'][row['original_roster_id'] - 1]['team_name'],
                   current_owner=data['teams'][row['current_owner_id'] - 1]['team_name'])
    data['market_data']['pick_quotes']['FantasyCalc'] = [
        row for row in data['market_data']['pick_quotes']['FantasyCalc'] if row['pick_type'] == 'generic_round']
    standings.prepare(data, weeks)
    publish_pick_context(data)
    return data


class WatchlistTests(unittest.TestCase):
    def test_exact_transfer_comparison_and_confirmed_slot(self):
        data = pick_fixture()
        row = watchlist(data, 1)[(2027, 1, 1)]
        self.assertEqual(row['current_owner_id'], 4)
        self.assertEqual(row['previous_tier'], 'Early')
        self.assertEqual(row['watch_change'], 'Tier estimate: Early → Late since completed Week 1.')
        key = (2027, 1, 1)
        data['pick_ledger'].append(dict(row, league_id='other-league', current_owner_id=9))
        self.assertEqual(watchlist(data, 1)[key]['current_owner_id'], 4)
        data['season_matchups']['weeks']['1']['availability'] = 'unavailable'
        self.assertIn('missing a verified score', watchlist(data, 1)[key]['watch_change'])
        data['pick_ledger'].pop()
        data['drafts'] = [dict(league_id='league-1', draft_id='native', season='2027', type='linear',
            status='drafting', settings={'player_type': 1, 'rounds': 4, 'teams': 10},
            slot_to_roster_id={str(i): i for i in range(1, 11)})]
        publish_pick_context(data)
        self.assertEqual(watchlist(data, 1)[key]['pick_tier_label'], 'Confirmed Sleeper slot 1.01')

    def test_phone_my_team_shows_moved_tier_and_exact_holder(self):
        import dtos_app
        fixture = auth.AuthenticatedTradeBoundaryTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        variants = [(320, pick_fixture()), (390, pick_fixture(superflex=False))]
        fixture.client.app.include_router(create_teams_router(ensure_fresh=AsyncMock(),
            require_data=lambda: fixture.data, state={'data': fixture.data}, page=dtos_app.page))
        target = '/teams/1#team-picks'
        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            for width, data in variants:
                fixture.data.clear()
                fixture.data.update(data)
                page = browser.new_page(viewport={'width': width, 'height': 844})
                page.route('**/*', lambda route: self.bridge(route, fixture.client))
                self.assertEqual(page.goto('http://fixture' + target).status, 200)
                card = page.locator('.thq-pick').filter(has_text='2027 Round 1 · Chase Bank')
                self.assertEqual(card.count(), 1)
                text = card.inner_text()
                self.assertIn('Week3 is a bigger joke', text)
                self.assertIn('Early → Late', text)
                self.assertIn('tier changes', page.locator('#team-picks').inner_text())
                self.assertIn('tier change can leave the price unchanged', text)
                self.assertEqual(card.get_by_role('link', name='Shop pick').count(), 0)
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                self.capture(page, f'picks-{width}.png')
                page.close()
            browser.close()

    def test_roster_market_missing_same_instant_and_zero(self):
        from routes.market import _owned_movement_panel
        from tests.test_market_history_coverage import MarketHistoryFixture

        for case, dates in (
            ('missing', ()),
            ('same', ('2026-08-31', '2026-08-31')),
            ('zero', ('2026-08-31', '2026-08-31', '2026-08-24')),
        ):
            with self.subTest(case=case):
                fixture = MarketHistoryFixture(self, points=(), current_raw=7800)
                for n, day in enumerate(dates):
                    fixture.add_point(f'{case}-{n}', 7800, day, confidence=95 if n == 1 else 80)
                panel = _owned_movement_panel([{'asset_id': 'player:1', 'display_name': 'Fixture QB',
                                               'values': {'market_value': 650}, 'market_trend': fixture.trend()}], 0, {})
                self.assertIn('650 Market points', panel)
                if case == 'zero':
                    self.assertIn('Price unchanged', panel)
                    self.assertIn('FantasyCalc', panel)
                    self.assertIn('Aug 31, 2026', panel)
                else:
                    self.assertNotIn('Price unchanged', panel)
                    self.assertIn('earlier comparable Market price is missing', panel)
                    if case == 'same':
                        self.assertIn('These prices were recorded at the same time', panel)

    def test_roster_market_real_dated_comparison_and_access_boundary(self):
        import dtos_app
        fixture = market_fixture.CurrentMarketHTTPTests()
        fixture.page_renderer = dtos_app.page
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        league = fixture.data['league']['league_id']
        fixture.data['teams'] = [{'roster_id': 1, 'team_name': 'Fixture Team', 'players': [{'id': '1'}]},
                                 {'roster_id': 2, 'team_name': 'Other Team', 'players': []}]
        account = SimpleNamespace(membership=SimpleNamespace(roster_id=1, league_id=league))
        fixture.cache.get(fixture.data, fixture.state, fixture.history, league)
        with (patch('routes.market.current_account', return_value=account),
              patch('services.market_roster_relevance.current_account', return_value=account),
              sync_playwright() as pw):
            browser = launch_chromium(pw, headless=True)
            for width in (320, 390):
                page = browser.new_page(viewport={'width': width, 'height': 844})
                page.route('**/*', lambda route: self.bridge(route, fixture.client))
                page.goto('http://fixture/market')
                page.get_by_role('link', name='View my roster price history').click()
                card = page.locator('[data-roster-market-asset="player:1"]')
                self.assertIn('200 Market points', card.inner_text())
                self.assertIn('+100.00 Market points', card.inner_text())
                self.assertIn('FantasyCalc', card.inner_text())
                self.assertIn('Jul 1, 2026', card.inner_text())
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                self.capture(page, f'market-roster-{width}.png')
                page.close()
            browser.close()
            account.membership.league_id = 'other-account-league'
            denied = fixture.client.get('/market?movement=roster&front_office=1')
            self.assertNotIn('data-roster-market-asset=', denied.text)

    @staticmethod
    def bridge(route, client):
        url = urlsplit(route.request.url)
        if url.netloc != 'fixture':
            return route.fulfill(status=404)
        if url.path.startswith('/static/'):
            local = Path(url.path.lstrip('/'))
            if local.is_file():
                return route.fulfill(path=str(local))
        response = client.get(url.path + ('?' + url.query if url.query else ''))
        route.fulfill(status=response.status_code, body=response.content,
                      content_type=response.headers.get('content-type', 'text/html'))

    @staticmethod
    def capture(page, name):
        if path := os.getenv('DTOS_WATCH_EVIDENCE'):
            page.screenshot(path=str(Path(path) / name))
