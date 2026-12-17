"""Market segment boundaries over dated evidence and phone-sized routes."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import os
from unittest import TestCase
from unittest.mock import AsyncMock, patch

from playwright.sync_api import sync_playwright

from src.core.intelligence_memory.models import SourceObservation
from src.core.intelligence_memory.pipeline import CheckpointPipeline
from src.core.market_trends import MarketTrendService
from src.core.market_trends.compatibility import comparison_reasons
from src.core.market_trends.models import COMPACT_TREND_FIELDS
from src.core.valuation_intelligence.changes import METHODOLOGY_ID
from tests.test_market_history_coverage import MarketHistoryFixture
from tests.test_market_observation_producer_identity import checkpoint
from tests.test_market_trends_step7 import _row
from tests import test_pick_watch_and_roster_market
from tools.validation.browser_runtime import launch_chromium


ALLEN = 'player:4984'
OCTOBER = '2026-10-20T12:00:00Z'
DECEMBER = '2026-12-09T12:00:00Z'
LEGACY_QUOTES = (('2022-10-20T12:00:00Z', 10089), ('2023-10-20T12:00:00Z', 9948))
RECENT_QUOTES = ((OCTOBER, 942, 11013), (DECEMBER, 881, 9990))


def _sanitized_rows():
    older = [{**_row(f'legacy-{index}', stamp, raw, providers=('DynastyProcess',)),
              'asset_id': ALLEN, 'comparison_semantics': None, 'model_version': 'legacy'}
             for index, (stamp, raw) in enumerate(LEGACY_QUOTES)]
    recent = [{**_row(f'quote-{index}', stamp, value, providers=('FantasyCalc',)),
               'asset_id': ALLEN, 'normalization_version': '1.1', 'model_version': f'1.22.103:{METHODOLOGY_ID}'}
              for index, (stamp, value, _) in enumerate(RECENT_QUOTES)]
    for row in recent:
        row['comparison_semantics'].update(value_scale='0-1000', format_key='12-team-superflex-ppr')
    return older, recent


class MarketTrendSegmentTests(TestCase):
    def test_same_end_price_can_have_two_dated_changes(self):
        from src.ui.market_movement import price_movement

        service = MarketTrendService(None)
        _, saved = _sanitized_rows()
        endpoint = {**saved[-1], 'value': 858, 'observed_at': '2026-12-16T18:00:00Z'}
        for baseline, when, delta in ((942, OCTOBER, -84), (941, DECEMBER, -83)):
            with self.subTest(baseline=baseline):
                starting = {**saved[0], 'value': baseline, 'observed_at': when}
                result = service.trend_for_asset(ALLEN, 858, evidence={'observations': [starting, endpoint]},
                                                 compact=True, include_comparison_values=True)
                self.assertEqual(result['magnitude'], delta)
                self.assertEqual((result['comparison_start_value'], result['comparison_end_value']), (baseline, 858))
                shown = price_movement(result, ALLEN)
                for token in (f'{baseline:.2f}', '858.00', f'{delta:+.2f}', 'Dec 16, 2026'):
                    self.assertIn(token, shown)
                self.assertEqual(price_movement(result, 'player:unrelated'), '')

    def test_allen_latest_segment_and_current_endpoint(self):
        service = MarketTrendService(None)
        older, recent = _sanitized_rows()
        self.assertFalse(comparison_reasons(recent))
        self.assertTrue(comparison_reasons(older + recent))
        rows = older + recent
        retained = service.trend_for_asset(ALLEN, 881, evidence={'observations': rows},
            current_semantics=recent[-1], current_evidence_at=DECEMBER)
        self.assertEqual((retained['magnitude'], retained['comparison_start_at'], retained['comparison_end_at']),
                         (-61, OCTOBER, DECEMBER))
        self.assertEqual(retained['comparison_providers'], ('FantasyCalc',))
        self.assertEqual(retained['checkpoint_count'], 4)
        self.assertEqual(retained['provenance']['comparison_checkpoint_count'], 2)
        self.assertEqual([x['comparison_status'] for x in retained['checkpoints']],
                         ['outside_latest_segment'] * 2 + ['used'] * 2)
        self.assertEqual(retained['observed_high'], 942)
        self.assertEqual(retained['comparison_scope'], 'history_only')
        compatible = service.trend_for_asset(ALLEN, 870, evidence={'observations': rows},
            current_semantics=recent[-1], current_evidence_at='2026-12-10T00:01:00Z')
        self.assertEqual(compatible['comparison_scope'], 'historical_to_current')
        self.assertEqual(compatible['magnitude'], -72)
        incompatible = deepcopy(recent[-1])
        incompatible['comparison_semantics']['format_key'] = 'newer-1qb-reference'
        incompatible['observed_at'] = '2026-12-10T00:01:00Z'
        current = service.trend_for_asset(ALLEN, 900, evidence={'observations': rows},
            current_semantics=incompatible)
        self.assertEqual((current['current_value'], current['magnitude'], current['comparison_end_at']),
                         (900, -61, DECEMBER))
        self.assertIn('saved prices only', current['current_qualification'])
        no_latest = service.trend_for_asset(ALLEN, 900,
            evidence={'observations': rows + [{**incompatible, 'value': 900, 'observation_id': 'new-basis'}]})
        self.assertIsNone(no_latest['magnitude'])
        self.assertIn('latest saved prices', no_latest['current_qualification'])
        compact = service.trend_for_asset(ALLEN, 881, evidence={'observations': rows}, compact=True)
        self.assertEqual(tuple(compact), COMPACT_TREND_FIELDS)
        self.assertEqual(len(compact), 16)
        self.assertEqual((retained['comparison_start_value'], retained['comparison_end_value']), (942, 881))
        self.assertEqual(compact['magnitude'], -61)

    def test_temporal_and_identity_boundaries_do_not_manufacture_a_segment(self):
        service = MarketTrendService(None)
        older, recent = _sanitized_rows()
        self.assertIsNone(service.trend_for_asset(ALLEN, 881, evidence={'observations': []})['magnitude'])
        self.assertEqual(service.trend_for_asset(ALLEN, 942, evidence={
            'observations': older + [recent[0], {**recent[1], 'value': 942}],
        })['magnitude'], 0)
        conflict = {**recent[1], 'observed_at': '2026-12-09T07:00:00-05:00',
                    'observation_id': 'conflict', 'value': 950}
        ambiguous = service.trend_for_asset(ALLEN, 881, evidence={'observations': older + recent + [conflict]})
        self.assertIsNone(ambiguous['magnitude'])
        self.assertIn('TIME_ORDER_UNAVAILABLE', ambiguous['comparison_reasons'])
        self.assertIsNone(service.trend_for_asset(ALLEN, 950, evidence={'observations': older + recent},
            current_semantics=recent[1], current_evidence_at=DECEMBER)['magnitude'])
        cutoff = service.trend_for_asset(ALLEN, None, evidence={'observations': older + recent},
            as_of='2026-11-30T12:00:00Z')
        self.assertIsNone(cutoff['magnitude'])
        self.assertEqual(cutoff['checkpoint_count'], 3)
        unrecorded_context = {**recent[0], 'market_context_id': None}
        before_other_context = {**recent[0], 'observed_at': '2026-09-25T12:00:00Z',
                                'market_context_id': 'other-context', 'observation_id': 'unrelated'}
        rows = [before_other_context, unrecorded_context, {**recent[1], 'market_context_id': 'latest-context'}]
        paired = service.trend_for_asset(ALLEN, 881, evidence={'observations': rows})
        self.assertEqual(paired['comparison_start_at'], OCTOBER)
        self.assertEqual(paired['magnitude'], -61)

    def test_roster_and_dossier_history_show_the_same_segment_on_phones(self):
        import dtos_app
        from routes.transactions import create_transactions_router
        from src.core.data_platform import data_platform
        from src.core.data_platform.storage import SnapshotWarehouse
        from src.core.valuation.normalization import prepare_market_normalization
        from src.core.valuation.universe import ValuationUniverse
        from src.core.valuation_intelligence.engine import _score_asset

        class AllenMarket(MarketHistoryFixture):
            def priced_data(self, raw):
                data, _ = super().priced_data(raw)
                data['normalized_players']['4984'] = {
                    **data['normalized_players'].pop('1'), 'name': 'Josh Allen',
                    'full_name': 'Josh Allen', 'player_id': '4984',
                }
                for provider in data['market_data']['providers'].values():
                    if '1' in provider:
                        provider['4984'] = provider.pop('1')
                data['teams'][0]['players'][0]['id'] = '4984'
                quote = data['market_data']['providers']['FantasyCalc']['4984']
                quote.update(retrieved_at=DECEMBER, trend_30_day=-713)
                prepare_market_normalization(data['market_data'])
                asset = ValuationUniverse(data, {'data': data}).by_id[ALLEN]
                selected = _score_asset(asset, [], {}, None)
                selected['market_observation_evidence']['observations'][0]['raw_value'] = 9990
                data['valuation_intelligence']['assets'] = {ALLEN: selected}
                return data, asset

        engine = self.enterContext(sync_playwright())
        browser = launch_chromium(engine, headless=True)
        self.addCleanup(browser.close)
        output = os.getenv('DTOS_MARKET_SEGMENT_EVIDENCE')
        destination = Path(output) if output else None
        if destination:
            destination.mkdir(parents=True, exist_ok=True)
        for league, superflex, label in (
            ('1313066632158924800', True, 'day-traders'),
            ('1314695233040052224', False, 'granite'),
        ):
            with self.subTest(league=league):
                fixture = AllenMarket(self, points=(), current_raw=10572,
                                      league=league, superflex=superflex, page=dtos_app.page)
                fixture.app.include_router(create_transactions_router(ensure_fresh=AsyncMock(),
                    refresh_transactions=AsyncMock(), require_data=lambda: fixture.data,
                    state=fixture.state, page=dtos_app.page))
                selected = CheckpointPipeline._market_observations(fixture.data, ALLEN)[0]
                points = [
                    (stamp, raw, SourceObservation(provider='DynastyProcess', raw_value=raw,
                        normalized_value=raw, observed_at=stamp, source_identity=f'legacy-{stamp}',
                        temporal_distance_seconds=0))
                    for stamp, raw in LEGACY_QUOTES
                ]
                points.extend((stamp, price, replace(selected, raw_value=raw, normalized_value=price,
                    observed_at=stamp, source_identity=f'fantasycalc-{stamp}'))
                    for stamp, price, raw in RECENT_QUOTES)
                for stamp, value, observation in points:
                    recorded = replace(checkpoint('allen-' + stamp, value, stamp), asset_id=ALLEN,
                                       normalization_version='1.1', confidence=80 if value != 881 else 95)
                    fixture.memory.put_sparse(recorded, market_context_id='fixture', provider_evidence=(observation,))
                active = int(fixture.data['teams'][0]['roster_id'])
                account = SimpleNamespace(membership=SimpleNamespace(roster_id=active, league_id=league))
                with (patch.object(data_platform, 'warehouse', SnapshotWarehouse()),
                      patch('routes.market.current_account', return_value=account),
                      patch('services.market_roster_relevance.current_account', return_value=account)):
                    for width in (320, 390):
                        with self.subTest(width=width):
                            page = browser.new_page(viewport={'width': width, 'height': 844}, has_touch=True)
                            try:
                                page.route('**/*', lambda route: test_pick_watch_and_roster_market.WatchlistTests.bridge(route, fixture.client))
                                page.goto('http://fixture/market')
                                page.get_by_role('link', name='View my roster price history').tap()
                                card = page.locator(f'[data-roster-market-asset="{ALLEN}"]')
                                self.assertIn('881 Market points', card.inner_text())
                                summary = card.locator('p').nth(1).inner_text()
                                self.assertIn('-61.00 Market points', summary)
                                self.assertIn('2 of 4 saved prices', summary)
                                self.assertIn('942.00', summary)
                                self.assertIn('881.00', summary)
                                self.assertIn('Oct 20, 2026', summary)
                                self.assertIn('Dec 9, 2026', summary)
                                if destination:
                                    card.screenshot(path=str(destination / f'{label}-roster-{width}.png'))
                                page.goto(f'http://fixture/players/4984?front_office={active}')
                                page.get_by_text('Market and player sources', exact=True).tap()
                                page.get_by_role('link', name='Observed Market history').tap()
                                details = page.get_by_text('Observed trends and comparison details', exact=True)
                                details.tap()
                                self.assertIn(summary, details.locator('..').inner_text())
                                first_quote = details.locator('..').locator('.market-trend-checkpoints tbody tr').first
                                clock = first_quote.locator('time')
                                self.assertEqual(clock.get_attribute('datetime'), LEGACY_QUOTES[0][0])
                                self.assertIn('Oct 20, 2022', clock.inner_text())
                                provider = first_quote.locator('td').first.locator('small')
                                self.assertEqual(provider.inner_text(), 'DynastyProcess')
                                self.assertEqual(provider.evaluate('''element => {
                                    const label = document.createRange();
                                    label.selectNodeContents(element);
                                    return label.getClientRects().length;
                                }'''), 1)
                                table = page.locator('.market-trend-checkpoints')
                                self.assertEqual(table.locator('tbody tr').count(), 4)
                                self.assertIn('10,089.00 · scale unverified', table.inner_text())
                                self.assertIn('9,948.00 · scale unverified', table.inner_text())
                                self.assertEqual(table.get_by_text('Outside the latest comparison', exact=False).count(), 2)
                                self.assertEqual(table.get_by_text('Used in this comparison', exact=True).count(), 2)
                                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                                if destination:
                                    details.locator('..').screenshot(path=str(destination / f'{label}-detail-{width}.png'))
                            finally:
                                page.close()
