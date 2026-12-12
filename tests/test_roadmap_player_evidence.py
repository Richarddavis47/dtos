"""Replay exact retained score observations through account-scoped player surfaces."""
from datetime import datetime, timezone
import os
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit
import unittest
from unittest.mock import AsyncMock, patch

from playwright.sync_api import sync_playwright

from routes.accounts import create_accounts_router
from routes.history import create_history_router
from routes.trades import create_trades_router
from routes.transactions import create_transactions_router
from services.history import player_career
from src.core.history_context.season_cache import SleeperSeasonCache
from src.core.history_context.store import CanonicalHistoryStore
from src.core.valuation.ranking import RANK_METHODOLOGY
from src.platform.account_context import current_account
from tests import test_personal_rankings as personal
from tests.test_sleeper_actual_results import actual_data
from tools.validation.browser_runtime import launch_chromium

DANIELS = '11566'
DAY = '1313066632158924800'
GRANITE = '1314695233040052224'
PREVIOUS = {DAY: '1180090396074209280', GRANITE: '1212886823953506304'}
# Native public Sleeper player scores, replayed in disposable league accounts.
DAY_SCORES = (20.12, 19.7, 0, 0, 17.14, 21.64, 17.74, 0, 15.22, 0, 0, 0, 0, 2.72, 0, 0, 0, 0)
GRANITE_SCORES = DAY_SCORES[:5] + (19.64, 16.74) + DAY_SCORES[7:]


class PlayerEvidenceFixture:
    def __init__(self, case):
        import dtos_app
        editor = personal.PersonalRankingsHTTPTests()
        editor.setUp()
        case.addCleanup(editor.doCleanups)
        self.editor = editor
        self.cache = SleeperSeasonCache(Path(editor.temp.name) / 'history')
        self.history = CanonicalHistoryStore()
        case.enterContext(patch('src.core.history_context.store.sleeper_season_cache', self.cache))
        case.enterContext(patch('services.history.historical_store', self.history))
        case.enterContext(patch('routes.transactions.canonical_history_store', self.history))
        case.enterContext(patch.object(dtos_app, 'account_store', editor.store))
        case.enterContext(patch('services.sleeper.sync_sleeper', side_effect=AssertionError('player reads cannot sync')))
        self.datasets = {
            DAY: self.dataset(DAY, 'Day Traders', 7, superflex=True),
            GRANITE: self.dataset(GRANITE, 'Granite Gridiron', 2, superflex=False),
        }
        for league, data in self.datasets.items():
            self.history.update_current(league, data)
            self.archive(league, DAY_SCORES if league == DAY else GRANITE_SCORES)
            for account, roster in (('account-a', 1), ('account-b', 2)):
                editor.store.upsert_membership(account, data['league'], account, roster, f'Fixture Team {roster}', 'active')
        for account in ('account-a', 'account-b'):
            editor.store.activate(account, DAY)
        def current_league():
            return current_account().membership.league_id

        def current_data():
            return self.datasets[current_league()]

        self.runtime = SimpleNamespace(get=AsyncMock(side_effect=lambda league: self.datasets[league]))
        editor.app.include_router(create_accounts_router(service=editor.service, runtime_manager=self.runtime))
        editor.app.include_router(create_transactions_router(
            ensure_fresh=AsyncMock(), refresh_transactions=AsyncMock(side_effect=AssertionError('player reads cannot refresh')),
            require_data=current_data, state={}, page=dtos_app.page))
        editor.app.include_router(create_history_router(league_id=DAY, require_data=current_data,
                                                       league_resolver=current_league, page=dtos_app.page))
        editor.app.include_router(create_trades_router(ensure_fresh=AsyncMock(), require_data=current_data, page=dtos_app.page))
        self.set_editor_data(DAY)

    def dataset(self, league, name, above, *, superflex):
        scoring = {'pass_td': 4, 'pass_yd': 0.04, 'rec': 1} if superflex else {'pass_td': 6, 'pass_yd': 0.04, 'rec': 0.5}
        data = actual_data(league, player=DANIELS, scores=(18,), scoring=scoring)
        definition = data['league']
        definition['name'], definition['previous_league_id'] = name, PREVIOUS[league]
        if superflex:
            definition['roster_positions'] = [*definition['roster_positions'], 'SUPER_FLEX']
        peers = [f'qb-{n}' for n in range(above)]
        data['players'] = {DANIELS: {'full_name': 'Jayden Daniels', 'position': 'QB', 'team': 'WAS'},
                           **{key: {'full_name': f'Fixture {key}', 'position': 'QB', 'team': 'BUF'}
                              for key in [*peers, 'unpriced']}}
        data['teams'] = [
            {'roster_id': 1, 'owner_id': 'account-a', 'team_name': 'Fixture Team 1',
             'players': [{'id': DANIELS, 'name': 'Jayden Daniels', 'position': 'QB', 'roster_slot': 'Starter'}]},
            {'roster_id': 2, 'owner_id': 'account-b', 'team_name': 'Fixture Team 2',
             'players': [{'id': key, 'name': key, 'position': 'QB'} for key in [*peers, 'unpriced']]},
        ]
        market_receipt = datetime.now(timezone.utc).isoformat()
        data['market_data'] = {'generation': league + '-market', 'generated_at': market_receipt,
            'providers': {'FantasyCalc': {key: {'value': price, 'confidence': 90, 'format': 'dynasty_2qb',
                'retrieved_at': market_receipt, 'updated_at': market_receipt}
                for key, price in [(DANIELS, 1000), *((key, 2000 + 1000 * index) for index, key in enumerate(peers))]}}}
        from services.player_evidence import attach_sleeper_actuals
        from src.core.player_value_projection.sleeper_actuals import scoring_identity
        production = {'league_id': league, 'season': '2026', 'players': {},
                      'scoring_fingerprint': scoring_identity(scoring)}
        attach_sleeper_actuals(data, production)
        data['canonical_player_production'] = production
        return data

    def archive(self, league, scores, *, scoring=None):
        data = self.datasets[league]
        rules = data['league']['scoring_settings'] if scoring is None else scoring
        archive = self.cache.normalize(league, 2025, {
            'league': {'league_id': PREVIOUS[league], 'season': '2025', 'status': 'complete',
                       'scoring_settings': rules, 'roster_positions': data['league']['roster_positions']},
            'matchups': {str(week): [{'roster_id': 1, 'players': [DANIELS], 'starters': [DANIELS],
                                      'players_points': {DANIELS: points} if points is not None else {}}]
                         for week, points in enumerate(scores, 1)},
        })
        self.cache.write(archive)

    def set_editor_data(self, league):
        editor = self.editor
        editor.data = self.datasets[league]
        market = personal.PreparedMarket(editor.data)
        market.rows = [market.row('player:' + key, value, 'QB', row['full_name'])
                       for (key, row), value in zip(editor.data['players'].items(), range(500, 0, -20))]
        editor.market = market

    def switch(self, league):
        editor = self.editor
        result = editor.client.post(f'/account/leagues/{league}/activate', data={'csrf_token': editor.csrf},
                                    follow_redirects=False)
        if result.status_code == 303:
            self.set_editor_data(league)
        return result.status_code

    def asset(self):
        response = self.editor.client.get('/api/trades/workspace?mode=calculator')
        assert response.status_code == 200, response.text
        return next(row for team in response.json()['teams'] for row in team['assets']
                    if row['asset_id'] == DANIELS)

    def page(self, browser, width, height):
        page = browser.new_page(viewport={'width': width, 'height': height})

        def transport(route):
            url = urlsplit(route.request.url)
            if url.netloc != 'fixture':
                route.fulfill(status=404)
                return
            path = Path(url.path.lstrip('/'))
            if url.path.startswith('/static/') and path.is_file():
                route.fulfill(path=str(path))
                return
            response = self.editor.client.get(url.path + (f'?{url.query}' if url.query else ''))
            route.fulfill(status=response.status_code, body=response.content,
                          content_type=response.headers.get('content-type', 'text/html'))

        page.route('**/*', transport)
        return page


class RoadmapPlayerEvidenceTests(unittest.TestCase):
    def test_rendered_daniels_history_and_trade_ranks_across_leagues_and_accounts(self):
        f = PlayerEvidenceFixture(self)
        editor = f.editor
        first = editor.initialize()
        self.assertEqual(editor.post('reorder', asset_id='player:' + DANIELS,
                                     to_position=3, state=first).status_code, 200)
        self.assertEqual(editor.post('mode', mode='custom').status_code, 200)
        self.assertEqual(next(row['personal_rank'] for row in editor.state()['rows']
                              if row['asset_id'] == 'player:' + DANIELS), 3)
        expected = [(DAY, 'Day Traders', '6.35', 'QB8'), (GRANITE, 'Granite Gridiron', '6.18', 'QB3')]
        engine = self.enterContext(sync_playwright())
        browser = launch_chromium(engine, headless=True)
        self.addCleanup(browser.close)
        for league, name, average, rank in expected:
            if league != DAY:
                self.assertEqual(f.switch(league), 303)
                self.assertFalse(editor.state()['initialized'])
            self.assertEqual(f.asset()['positional_rank'], rank)
            sample = player_career(league, DANIELS)['seasons']['2025']
            self.assertEqual(sample['scored_observation_count'], 18)
            self.assertEqual(f'{sample["points_per_observation"]:.2f}', average)
            for width, height in ((320, 432), (390, 844)):
                page = f.page(browser, width, height)
                self.assertEqual(page.goto(f'http://fixture/players/{DANIELS}').status, 200)
                self.assertIn(name, page.locator('.account-context').inner_text())
                prior = page.locator('.previous-season-actuals')
                self.assertIn(f'{average} fantasy points per score observation', prior.inner_text())
                self.assertIn('18 of 18 retained observations with scores', prior.inner_text())
                body = page.locator('main').text_content()
                self.assertNotRegex(body, r'Previous Season Average:\s*Unavailable')
                self.assertIn(f'{average} across 18 retained', body)
                self.assertIn(rank, page.locator('.ai-market-position').inner_text())
                self.assertEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                if folder := os.environ.get('DTOS_PLAYER_EVIDENCE'):
                    page.screenshot(path=str(Path(folder)/f'dossier-{league}-{width}.png'), full_page=True)
                self.assertEqual(page.goto(f'http://fixture/history/player/{DANIELS}').status, 200)
                self.assertIn(f'{average} fantasy points per score observation', page.locator('main').inner_text())
                page.close()
        editor.use_account('account-b')
        f.set_editor_data(DAY)
        self.assertFalse(editor.state()['initialized'])
        self.assertEqual(f.asset()['positional_rank'], 'QB8')
        page = f.page(browser, 390, 844)
        self.assertEqual(page.goto(f'http://fixture/players/{DANIELS}').status, 200)
        self.assertIn('6.35 fantasy points per score observation', page.locator('.previous-season-actuals').inner_text())
        self.assertIn('QB8', page.locator('.ai-market-position').inner_text())
        if folder := os.environ.get('DTOS_PLAYER_EVIDENCE'):
            page.screenshot(path=str(Path(folder)/'dossier-second-account-390.png'), full_page=True)
        self.assertEqual(len(f.runtime.get.call_args_list), 1)

    def test_missing_partial_incompatible_and_zero_evidence_remain_distinct(self):
        f = PlayerEvidenceFixture(self)
        data = f.datasets[DAY]
        path = f'/players/{DANIELS}'
        history = f'/history/player/{DANIELS}'
        get = f.editor.client.get
        f.archive(DAY, (0,))
        self.assertIn('0.00 fantasy points per score observation', get(path).text)
        self.assertIn('0.00 fantasy points per score observation', get(history).text)
        f.archive(DAY, (0, None))
        self.assertIn('Some 2025 observations have no verified score', get(path).text)
        self.assertIn('1 of 2 retained observations with scores', get(history).text)
        f.archive(DAY, DAY_SCORES, scoring={'pass_td': 6})
        self.assertIn('2025 scoring rules differ from this season', get(path).text)
        self.assertIn('6.35 fantasy points per score observation', get(history).text)
        f.archive(DAY, ())
        self.assertIn('No 2025 scores retained for this player in this league', get(path).text)

        data['global_player_ranks'] = {'methodology': RANK_METHODOLOGY, 'market_source_generation': 'foreign',
                                      'players': {'player:' + DANIELS: {'global_market': {'overall': {'rank': 19}}}}}
        self.assertNotIn('#19 overall', get(path).text)
        data['global_player_ranks']['market_source_generation'] = data['market_data']['generation']
        self.assertIn('#19 overall', get(path).text)
        # The rostered neutral rank retains its separate comparison universe.
        self.assertIn('QB8 among 8 priced players', get(path).text)
        data['market_data']['providers']['FantasyCalc'].pop(DANIELS)
        self.assertIsNone(f.asset()['positional_rank'])
        self.assertIn('No supported Market evidence is available for this player', get(path).text)
        self.assertEqual(f.switch('9999999999999999999'), 403)
