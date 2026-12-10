"""Audits the released readers using disposable prices and real route renderers."""
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, patch
import json
import os

from fastapi.responses import HTMLResponse
from playwright.sync_api import sync_playwright

import dtos_app
from routes.transactions import create_transactions_router
from src.core.data_platform import data_platform
from src.core.data_platform.storage import SnapshotWarehouse
from src.core.valuation.normalization import prepare_market_normalization
from src.core.valuation.universe import ValuationUniverse
from src.core.valuation_intelligence.engine import _score_asset
from tests.test_market_history_coverage import MarketHistoryFixture
from tests.test_pick_watch_and_roster_market import WatchlistTests
from tools.validation.browser_runtime import launch_chromium

from src.core.intelligence_memory.models import CheckpointTrigger
from src.core.intelligence_memory.pipeline import CheckpointPipeline
from src.core.intelligence_memory.service import IntelligenceMemoryService

OUTPUT = Path(os.environ['DTOS_MARKET_AUDIT_OUTPUT'])
PHASE = os.environ['DTOS_MARKET_AUDIT_PHASE']
CONTROLS = [
    ('day-traders-cross-release', '4984', 'Josh Allen', '1313066632158924800', True, None, None, 85 if PHASE == 'after' else None),
    ('granite-cross-release', '4984', 'Josh Allen', '1314695233040052224', False, None, None, 85 if PHASE == 'after' else None),
    ('day-traders-no-history', '4984', 'Josh Allen', '1313066632158924800', True, None, None, None),
    ('day-traders-compatible', '4984', 'Josh Allen', '1313066632158924800', True, 10284, None, 8),
    ('day-traders-incompatible', '4984', 'Josh Allen', '1313066632158924800', True, 10284, {'format_key': 'fixture-incompatible-external-format'}, None),
    ('day-traders-same-instant', '4984', 'Josh Allen', '1313066632158924800', True, 10380, None, None),
    ('granite-bijan-dated-control', '9509', 'Bijan Robinson', '1314695233040052224', False, 10140, None, 20),
    ('granite-true-zero', '4984', 'Josh Allen', '1314695233040052224', False, 10380, None, 0),
]


class ExactPlayer(MarketHistoryFixture):
    def priced_data(self, raw):
        data, _ = super().priced_data(raw)
        row = data['normalized_players'].pop('1')
        row.update(name=self.name, full_name=self.name, player_id=self.pid,
                   position='QB' if self.pid == '4984' else 'RB')
        data['normalized_players'][self.pid] = row
        for rows in data['market_data']['providers'].values():
            if '1' in rows:
                rows[self.pid] = rows.pop('1')
        data['teams'][0]['players'][0]['id'] = self.pid
        prepare_market_normalization(data['market_data'])
        universe = ValuationUniverse(data, {'data': data})
        asset = universe.by_id['player:' + self.pid]
        data['valuation_intelligence']['assets'] = {asset['asset_id']: _score_asset(asset, [], {}, None)}
        return data, asset


results = []
with sync_playwright() as engine:
    browser = launch_chromium(engine, headless=True)
    for scenario, pid, name, league, superflex, raw, semantics, expected in CONTROLS:
        case = TestCase()
        try:
            ExactPlayer.pid, ExactPlayer.name = pid, name
            fixture = ExactPlayer(case, points=(), current_raw=10380, league=league,
                                 superflex=superflex, page=dtos_app.page)
            fixture.data['league']['name'] = ('Day Traders' if superflex else 'Granite Gridiron') + ' (fixture)'
            fixture.data['market_data']['providers']['FantasyCalc'][pid]['trend_30_day'] = -713
            active = int(fixture.data['teams'][0]['roster_id'])
            account = SimpleNamespace(membership=SimpleNamespace(league_id=league, roster_id=active))
            asset_id = 'player:' + pid
            if 'cross-release' in scenario:
                pipeline = CheckpointPipeline(IntelligenceMemoryService(fixture.memory))
                for version, raw_quote, date in (('1.22.93', 9360, '2026-08-24'), ('1.22.96', 10380, '2026-08-31')):
                    data, _ = fixture.priced_data(raw_quote)
                    stamp = date + 'T12:00:00+00:00'
                    data['market_data']['providers']['FantasyCalc'][pid]['retrieved_at'] = stamp
                    prepare_market_normalization(data['market_data'])
                    item = ValuationUniverse(data, {'data': data}).by_id[asset_id]
                    data['valuation_intelligence']['assets'][asset_id] = _score_asset(item, [], {}, None)
                    with patch('src.core.intelligence_memory.pipeline.VERSION', version):
                        pipeline.ingest_market_event(data, event_id=version,
                            trigger=CheckpointTrigger.NFL_TRADE, primary_asset_ids=(asset_id,),
                            before_values={}, after_values={asset_id: raw_quote / 12}, observed_at=stamp)
            if raw is not None:
                day = '2026-08-31' if 'same-instant' in scenario else '2026-08-24'
                fixture.add_point('earlier', raw, day, asset_id=asset_id, semantics=semantics)
            case.enterContext(patch('routes.market.current_account', return_value=account))
            case.enterContext(patch('services.market_roster_relevance.current_account', return_value=account))
            case.enterContext(patch.object(data_platform, 'warehouse', SnapshotWarehouse()))
            fixture.app.include_router(create_transactions_router(
                ensure_fresh=AsyncMock(), refresh_transactions=AsyncMock(),
                require_data=lambda: fixture.data, state=fixture.state, page=dtos_app.page))
            store = fixture.memory
            observed = store.market_trend_evidence(asset_ids=(asset_id,), league_id=league,
                                                   as_of='9999-12-31T23:59:59+00:00')[asset_id]['observations']
            trend = fixture.trend(asset_id)
            assert trend['current_value'] == 865, trend
            assert trend['magnitude'] == expected, trend
            if raw is not None:
                assert len(observed) == 1, observed
                assert observed[0]['value'] == raw / 12
                assert not store.market_trend_evidence(asset_ids=(asset_id,), league_id=league,
                    as_of='2026-08-20T12:00:00Z')[asset_id]['observations']
            if 'cross-release' in scenario:
                assert [row['value'] for row in observed] == [780, 865], observed
                assert observed[0]['comparison_semantics'] == observed[1]['comparison_semantics']
                assert observed[0]['model_version'].split(':')[1] == observed[1]['model_version'].split(':')[1]
                assert [row['model_version'].split(':')[0] for row in observed] == ['1.22.93', '1.22.96']
                assert ('METHODOLOGY_VERSION_CHANGED' in trend['comparison_reasons']) == (PHASE == 'before')
            if expected is not None:
                assert trend['comparison_start_at'] != trend['comparison_end_at']
                assert trend['comparison_providers'] == ['FantasyCalc']
            before = store.observation_generation()
            widths = []
            for width in (320, 390):
                page = browser.new_page(viewport={'width': width, 'height': 844}, has_touch=True)
                page.route('**/*', lambda route: WatchlistTests.bridge(route, fixture.client))
                assert page.goto('http://fixture/market').status == 200
                page.get_by_role('link', name='View my roster price history').tap()
                card = page.locator(f'[data-roster-market-asset="{asset_id}"]')
                roster = card.inner_text()
                assert '865 Market points' in roster, roster
                assert page.evaluate('document.documentElement.scrollWidth') <= width
                if scenario in {'day-traders-cross-release', 'granite-cross-release', 'day-traders-no-history', 'day-traders-compatible', 'granite-true-zero'}:
                    card.screenshot(path=str(OUTPUT/'screens'/f'{scenario}-roster-{width}.png'))
                summary = card.locator('p').nth(1).inner_text()
                assert page.goto(f'http://fixture/players/{pid}?front_office={active}').status == 200
                page.get_by_text('Market and player sources', exact=True).tap()
                sources = page.get_by_text('Market and player sources', exact=True).locator('..')
                assert 'provider units): -713' in sources.inner_text()
                sources.get_by_role('link', name='Observed Market history').tap()
                panel = page.get_by_text('Observed trends and comparison details', exact=True)
                panel.tap()
                text = panel.locator('..').inner_text()
                assert summary in text, (summary, text)
                assert '-713' not in text, text
                assert page.evaluate('document.documentElement.scrollWidth') <= width
                if scenario in {'day-traders-cross-release', 'granite-cross-release', 'day-traders-no-history', 'day-traders-compatible', 'granite-true-zero'}:
                    panel.locator('..').screenshot(path=str(OUTPUT/'screens'/f'{scenario}-dossier-link-{width}.png'))
                if expected is not None:
                    assert f'{expected:+.2f} Market points' in summary
                    assert 'Price unchanged' in summary if expected == 0 else 'Price unchanged' not in summary
                else:
                    assert 'Price unchanged' not in summary
                widths.append(width)
                page.close()
            assert store.observation_generation() == before
            account.membership.league_id = 'different-disposable-league'
            assert 'data-roster-market-asset=' not in fixture.client.get('/market?movement=roster').text
            results.append(dict(case=scenario, league_format='Superflex' if superflex else '1-QB', asset_id=asset_id,
                quote_basis='FantasyCalc 12-team 2-QB dynasty PPR reference',
                retained=[{k: o[k] for k in ('asset_id','observed_at','value','known_at','comparison_semantics','providers','model_version','market_context_id','normalization_version')} for o in observed],
                selected_current=trend['provenance']['current_evidence'],
                result={k:trend[k] for k in ('current_value','magnitude','comparison_start_at','comparison_end_at','comparison_scope','current_qualification','comparison_reasons')},
                matched_roster_and_player_details_widths=widths, displayed_summary=summary, retained_store_unchanged=True))
            print(f'PASS {scenario} {asset_id} Chromium {widths}', flush=True)
        finally:
            case.doCleanups()
    browser.close()
(OUTPUT/'matched-replay.json').write_text(json.dumps(results,indent=2)+'\n')
