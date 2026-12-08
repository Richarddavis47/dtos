"""Matched source-to-screen replay over public trade identities and controlled Market quotes."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit, quote
import json
import os
import sys
import unittest
from unittest.mock import AsyncMock, patch

sys.path.insert(0, '/app')
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
import dtos_app
from routes.historical_assets import create_historical_assets_router
from routes.home import create_home_router
from routes.navigation import create_navigation_router
from src.core.valuation.normalization import prepare_market_normalization
from src.core.valuation.universe import ValuationUniverse
from src.core.valuation_intelligence.engine import _score_asset
from tests.test_home_trade_news import fixture as quote_fixture
from tests.test_market_history_coverage import MarketHistoryFixture
from tests.test_trade_time_market_evidence import TradeTimeMarketEvidenceTests
from tests.test_trade_workspace_batch1 import AuthenticatedTradeBoundaryTests
from tools.validation.browser_runtime import launch_chromium

out=Path('/output')
phase=os.environ['DTOS_REPLAY_PHASE']
read=json.loads(Path('/control/public-sources-original.json').read_text())
raw={**read['sleeper']['matched_completed_trades'][0], 'type':'trade'}
trade_id=raw['transaction_id']
league=read['sleeper']['league_id']
memory=TradeTimeMarketEvidenceTests()
memory.setUp()
f=AuthenticatedTradeBoundaryTests()
f.setUp()
framework=TestClient(dtos_app.app)
measures={'phase':phase,'trade':trade_id,'history':{},'market':{},'viewports':[]}
try:
    data=memory.f.data
    facts=deepcopy(memory.f.fixture.sources[0])
    facts['transactions']['13']=[raw]
    data.update(week=13,transactions=[raw],season_transactions={'13':[raw]})
    next(x for x in data['teams'] if x['roster_id']==6)['team_name']='Markgus13'
    next(x for x in data['teams'] if x['roster_id']==10)['team_name']='Connecticut Clams'
    memory.f.publish(facts)
    dossier=memory.f.graph().trade_dossier(trade_id)
    memory.when=datetime.fromisoformat(dossier['occurred_at'].replace('Z','+00:00'))
    memory.capture('player:13345',seconds=-54*86400)
    for p in raw['draft_picks']:
        memory.capture(f"pick:{p['season']}:{p['round']}:{p['roster_id']}",kind='future_pick')
    memory.capture('player:13345',seconds=1,value=919)
    now=memory.when+timedelta(hours=2)
    retrieved=now-timedelta(minutes=11)
    market=quote_fixture(retrieved)['market_data']
    provider=market['providers']['FantasyCalc']
    provider['13345']=provider.pop('13346')
    market['generated_at']=now.isoformat()
    prepare_market_normalization(market)
    data['market_data']=market
    f.store.upsert_membership(f.account_id,data['league'],'fixture-user',1,'Chase Bank','active')
    f.store.activate(f.account_id,league)
    app=f.client.app
    app.router.routes.clear()
    app.include_router(create_navigation_router())
    app.include_router(create_home_router(ensure_fresh=AsyncMock(),require_data=lambda:data,page=dtos_app.page))
    app.include_router(create_historical_assets_router(league_id=league,require_data=lambda:data,page=dtos_app.page))

    def page_for(browser, client, width, height):
        page=browser.new_page(viewport=dict(width=width,height=height))
        def transport(route):
            url=urlsplit(route.request.url)
            if url.netloc!='fixture':
                route.fulfill(status=404,body='')
                return
            if url.path.startswith('/static/'):
                file=Path(url.path.lstrip('/'))
                if file.is_file():
                    route.fulfill(path=str(file))
                    return
            response=client.get(url.path+('?' + url.query if url.query else ''))
            route.fulfill(status=response.status_code,body=response.content,
                          content_type=response.headers.get('content-type','text/html'))
        page.route('**/*',transport)
        return page

    with patch.object(dtos_app,'account_store',f.store), patch('routes.home.datetime') as clock, sync_playwright() as pw:
        clock.now.return_value=now
        browser=launch_chromium(pw,headless=True)
        for width,height in ((320,568),(390,844)):
            page=page_for(browser,f.client,width,height)
            page.goto('http://fixture/',wait_until='networkidle')
            card=page.locator(f'[data-news-trade="{trade_id}"]')
            card.get_by_text('Why this edge',exact=True).click()
            card.locator('.news-evidence>summary').click()
            evidence=card.locator('.news-evidence').inner_text()
            assert 'Markgus13' in card.inner_text() and 'Connecticut Clams' in card.inner_text()
            assert 'Current Market edge unavailable' in card.inner_text()
            assert retrieved.isoformat() in evidence
            if phase=='after':
                assert 'Provider update time unknown' in evidence and 'DTOS retrieved Dec 3, 2026' in evidence
            assert page.evaluate('document.documentElement.scrollWidth')<=width
            card.screenshot(path=str(out/f'home-{width}.png'))
            card.locator('.news-evidence>summary').click()
            card.get_by_role('link',name='Original trade →').click()
            prices=page.get_by_text('Prices, dates and limitations',exact=True)
            prices.click()
            detail=prices.locator('..').inner_text()
            page.locator('.trade-timeline').get_by_text('5 / 5',exact=False).wait_for()
            assert '54 days before the trade' in detail and '919.0' not in detail
            page.locator('.trade-timeline').get_by_text('whole-package freshness was not verified',exact=False).wait_for()
            assert page.evaluate('document.documentElement.scrollWidth')<=width
            prices.locator('..').screenshot(path=str(out/f'historical-trade-{width}.png'))
            page.locator('#dtos-back').click()
            card.wait_for()
            measures['viewports'].append(dict(width=width,height=height,back=True,overflow=False))
            page.close()

        class ExactIdentityMarket(MarketHistoryFixture):
            def priced_data(self, raw):
                prepared,_=super().priced_data(raw)
                prepared['normalized_players'][self.player_id]={
                    **prepared['normalized_players'].pop('1'), 'name':self.player_name,
                    'position': 'RB' if self.player_id == '9509' else 'QB',
                    'nfl_team': 'ATL' if self.player_id == '9509' else 'BUF',
                }
                for rows in prepared['market_data']['providers'].values():
                    if '1' in rows:
                        rows[self.player_id]=rows.pop('1')
                prepared['teams'][0]['players'][0]['id']=self.player_id
                prepare_market_normalization(prepared['market_data'])
                model=ValuationUniverse(prepared, {'data':prepared})
                asset=model.by_id['player:'+self.player_id]
                prepared['valuation_intelligence']={'assets':{asset['asset_id']:_score_asset(asset,[],{},None)}}
                return prepared,asset

        for player,name,league_id,superflex,raw_value in (
            ('4984','Josh Allen',league,True,10380),
            ('9509','Bijan Robinson','1314695233040052224',False,9840),
        ):
            check=unittest.TestCase()
            try:
                ExactIdentityMarket.player_id=player
                ExactIdentityMarket.player_name=name
                fixture=ExactIdentityMarket(check,points=(),current_raw=raw_value,league=league_id,
                                            superflex=superflex,page=dtos_app.page)
                asset_id='player:'+player
                if player=='9509':
                    fixture.add_point('bijan-earlier',9600,'2026-08-24',asset_id=asset_id)
                result=fixture.trend(asset_id)
                assert result['current_value']==raw_value/12
                assert result['magnitude']==(20 if player=='9509' else None)
                for width,height in ((320,568),(390,844)):
                    page=page_for(browser,fixture.client,width,height)
                    page.goto('http://fixture/market?selected='+quote(asset_id),wait_until='networkidle')
                    page.get_by_text('Valuation and source evidence',exact=True).click()
                    selected=page.locator('#selected-asset')
                    selected.get_by_text(name,exact=True).last.wait_for()
                    if phase=='after':
                        assert 'DTOS retrieved Aug 31, 2026' in selected.inner_text()
                    selected.screenshot(path=str(out/f'market-{player}-{width}.png'))
                    page.get_by_text('Observed trends and comparison details',exact=True).click()
                    trend=page.get_by_text('Observed trends and comparison details',exact=True).locator('..')
                    if player=='9509':
                        assert '+20.00 Market points' in trend.inner_text()
                        assert 'Comparison source: FantasyCalc' in trend.inner_text()
                    else:
                        assert 'An earlier comparable Market price is missing.' in trend.inner_text()
                    assert page.evaluate('document.documentElement.scrollWidth')<=width
                    trend.screenshot(path=str(out/f'market-trend-{player}-{width}.png'))
                    page.close()
                measures['market'][player]={k:result[k] for k in
                    ('current_value','magnitude','checkpoint_count','comparison_scope','comparison_start_at',
                     'comparison_end_at','comparison_providers','comparison_reasons')}
                measures['market'][player].update(league=league_id,superflex=superflex,fixture=True)
            finally:
                check.doCleanups()
        browser.close()
    hist=memory.f.graph().trade_dossier(trade_id)['trade_time_intelligence']
    measures['history']=dict(eligible=hist['valued_assets'],total=hist['total_assets'],
        state=hist['fairness_state'],reason=hist['reason'],
        quotes=[{**{k:x.get(k) for k in ('asset_id','observed_at','quote_age_seconds','value')},
                 'providers': sorted({p['provider'] for p in x['provider_evidence']})} for x in hist['assets']])
    out.joinpath('replay.json').write_text(json.dumps(measures,indent=2)+'\n')
finally:
    framework.close()
    f.doCleanups()
    memory.doCleanups()
