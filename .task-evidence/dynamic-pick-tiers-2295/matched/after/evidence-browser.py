"""Publish exact pick context once and read the same quotes throughout DTOS."""
from copy import deepcopy
from datetime import datetime, timezone
import unittest

from services.trade_calculator import calculate_trade_market
from services.trade_intelligence import build_trade_workspace
from src.core.data_platform.pick_quotes import canonical_pick_market, pick_price_text
from src.core.intelligence.pick_context import publish_pick_context
from src.core.valuation.normalization import prepare_market_normalization
from src.core.valuation.universe import ValuationUniverse
from tests import test_pick_page_prepared_evidence as picks_page


def source(size=10, *, league_id='A', superflex=True):
    names = {4: 'Chase Bank', 8: 'Week3 is a bigger joke', 10: 'Markgus13'}
    teams = [{'roster_id': rid, 'team_name': names.get(rid, f'Fixture {rid}'), 'players': [],
              'wins': 6, 'losses': 6, 'ties': 0, 'points_for': 2000 - rid * 50}
             for rid in range(1, size + 1)]
    # Chase Bank's original pick is held by a different franchise.
    pick_names = {t['roster_id']: t['team_name'] for t in teams}
    picks = [dict(season=year, round=rd, original_roster_id=rid,
                  current_owner_id=8 if rid == 4 else rid, original_team=pick_names[rid],
                  current_owner=pick_names[8 if rid == 4 else rid])
             for year in (2027, 2028, 2029) for rd in (1, 2, 4) for rid in pick_names]
    positions = ['QB', 'SUPER_FLEX'] if superflex else ['QB', 'FLEX']
    data = {'league': {'league_id': league_id, 'season': '2026',
                       'settings': {'num_teams': size, 'last_scored_leg': 12}},
            'week': 13, 'teams': teams, 'pick_ledger': picks, 'roster_positions': positions,
            'players': {}, 'traded_picks': [
                {'season': '2027', 'round': 1, 'roster_id': 4, 'owner_id': 8},
                {'season': '2027', 'round': 1, 'roster_id': 10, 'owner_id': 10}]}
    stamp = datetime.now(timezone.utc).isoformat()
    rows = [
        ('FantasyCalc', 'fc:12:2qb:ppr', 2027, 1, 'generic_round', None, None, 2942),
        ('FantasyCalc', 'fc:12:2qb:ppr', 2027, 1, 'projected_range', 'EARLY', None, 5163),
        ('FantasyCalc', 'fc:12:2qb:ppr', 2027, 1, 'projected_range', 'MID', None, 3399),
        ('FantasyCalc', 'fc:12:2qb:ppr', 2027, 1, 'projected_range', 'LATE', None, 2656),
        ('FantasyCalc', 'fc:12:2qb:ppr', 2028, 1, 'generic_round', None, None, 2290),
        ('FantasyCalc', 'fc:12:2qb:ppr', 2028, 1, 'projected_range', 'EARLY', None, 4500),
        ('DynastyProcess', 'dp:2qb', 2027, 1, 'exact_slot', None, '1.02', 6100),
        ('DynastyProcess', 'dp:2qb', 2027, 2, 'projected_range', 'EARLY', None, 700),
    ]
    market = {'providers': {p: {str(i): {'value': i * 450} for i in range(1, 20)}
                            for p in ('FantasyCalc', 'DynastyProcess')},
              'pick_quotes': {p: [] for p in ('FantasyCalc', 'DynastyProcess')}}
    for provider, fmt, year, rd, kind, band, slot, value in rows:
        market['pick_quotes'][provider].append(dict(provider=provider, market_format=fmt,
            year=year, round=rd, pick_type=kind, range=band, exact_slot=slot, value=value,
            confidence=85, availability='current', retrieved_at=stamp))
    import json
    with open('/source-fc.json') as stream:
        source_prices = json.load(stream)
    market['providers']['FantasyCalc'] = {
        str(row['player']['sleeperId']): {'value': row['value']} for row in source_prices
        if row['player']['position'] != 'PICK' and row['player']['sleeperId'] is not None and row.get('value') is not None}
    prepare_market_normalization(market)
    data['market_data'] = market
    return data


def pick(data, rid, year=2027, round_number=1):
    return next(p for p in data['pick_ledger'] if (p['original_roster_id'], p['season'], p['round'])
                == (rid, year, round_number))


class DynamicPickTierTests(unittest.TestCase):
    def test_latest_current_standings_split_all_rounds_and_leave_far_classes_generic(self):
        for size, distribution in [(10, (3, 4, 3)), (14, (4, 6, 4))]:
            data = source(size)
            publish_pick_context(data)
            for rd in (1, 2, 4):
                bands = [pick(data, rid, round_number=rd)['projected_range'] for rid in range(1, size+1)]
                self.assertEqual(tuple(bands.count(b) for b in ('EARLY', 'MID', 'LATE')), distribution)
            far = [canonical_pick_market(pick(data, rid, 2028), data['market_data']) for rid in range(1, size+1)]
            self.assertEqual(len({q['normalized_market_price'] for q in far}), 1)
            self.assertTrue(all(q['quote']['pick_type']=='generic_round' for q in far))
            self.assertIn('too far out', pick(data, 10, 2028)['pick_tier_label'])

    def test_transfer_rename_and_publication_change_price_and_calculator_not_old_evaluation(self):
        data = source()
        teams = data['teams']
        for p in data['pick_ledger']:
            owner = p['current_owner_id']
            teams[owner-1].setdefault('picks_owned', []).append(p)
        proposal = {'active_roster_id':8,'partner_roster_id':10,
                    'assets_sent':['2027-R1-4'],'assets_received':['2027-R1-10']}
        before = calculate_trade_market(data, proposal)
        self.assertEqual(before['market']['difference'], 0)
        publish_pick_context(data)
        workspace = build_trade_workspace(data, 8, market_only=True)
        fresh = calculate_trade_market(data, proposal, workspace=workspace)
        self.assertGreater(fresh['market']['difference'], 0)
        original = pick(data,4)
        self.assertEqual((original['current_owner_id'],original['projected_range']), (8,'MID'))
        self.assertEqual(pick(data,10)['projected_range'],'EARLY')
        saved = deepcopy(fresh)
        old_generation = original['range_generation']
        teams[3].update(points_for=2050,team_name='Chase Bank renamed')
        publish_pick_context(data)
        self.assertEqual(pick(data,4)['projected_range'],'LATE')
        self.assertEqual(pick(data,4)['current_owner_id'],8)
        self.assertNotEqual(pick(data,4)['range_generation'],old_generation)
        self.assertGreater(calculate_trade_market(data,proposal)['market']['difference'],fresh['market']['difference'])
        self.assertEqual(saved,fresh)

    def test_cross_boundary_tie_unresolved_and_points_for_breaks_only_supported_ties(self):
        data = source()
        data['teams'][2]['points_for'] = data['teams'][3]['points_for']
        data['teams'][4]['points_for'] = data['teams'][5]['points_for']
        publish_pick_context(data)
        self.assertIn('tie crosses',pick(data,4)['pick_tier_label'])
        self.assertEqual(pick(data,5)['projected_range'],'MID')
        data['teams'][2]['points_for'] += 1
        publish_pick_context(data)
        self.assertEqual(pick(data,4)['projected_range'],'MID')
        data['teams'][0]['ties'] = None
        publish_pick_context(data)
        self.assertIn('complete source records', pick(data,4)['pick_tier_label'])
        self.assertEqual(pick(data,4)['projected_range'],'UNKNOWN')

    def test_scope_rollover_and_authoritative_slot_precedence(self):
        data = source()
        slots = {str(i): i for i in range(1,11)}
        slots['2'], slots['4'] = 4, 2
        data['drafts'] = [dict(league_id='A',draft_id='native',season='2027',type='linear',
                               status='pre_draft',settings={'player_type':1,'rounds':4,'teams':10},slot_to_roster_id=slots)]
        publish_pick_context(data)
        self.assertNotIn('exact_slot',pick(data,4))
        data['drafts'][0]['status'] = 'drafting'
        publish_pick_context(data)
        self.assertEqual(pick(data,4)['exact_slot'],'1.02')
        self.assertEqual(pick(data,4,round_number=4)['exact_slot'],'4.02')
        self.assertIn('exact-slot price',pick_price_text(canonical_pick_market(pick(data,4),data['market_data'])))
        data['league']['season'] = '2027'
        publish_pick_context(data)
        self.assertEqual(pick(data,4,2028)['projected_range'],'MID')
        other = source(league_id='B',superflex=False)
        other['drafts'] = deepcopy(data['drafts'])
        publish_pick_context(other)
        self.assertNotIn('exact_slot',pick(other,4))
        self.assertIsNone(canonical_pick_market(pick(other,10,round_number=2),other['market_data'])['normalized_market_price'])

    def test_prepared_price_provenance_is_consistent_across_draft_and_market(self):
        data = source()
        publish_pick_context(data)
        listing = picks_page.PickPagePreparedEvidenceTests().render(data)
        universe = ValuationUniverse.streaming(data,{})
        for rid, tier in [(4,'Mid'),(10,'Early')]:
            asset = universe._pick(pick(data,rid))
            self.assertIn(tier+' estimate',listing)
            self.assertIn(tier+' estimate',asset['pick_context']['tier_label'])
            self.assertIn('tier price',asset['pick_context']['price_label'])
            self.assertIn(f'Market price: {asset["layers"]["market_value"]["value"]}',listing)
        tier = next(q for q in data['market_data']['pick_quotes']['FantasyCalc'] if q.get('range')=='MID')
        tier.pop('normalization_reference')
        self.assertIn('generic round price', pick_price_text(canonical_pick_market(pick(data,4),data['market_data'])))


class DynamicPickTierBrowserTests(unittest.TestCase):
    def test_rendered_pick_details_market_and_trade_use_the_same_current_price(self):
        import os
        from pathlib import Path
        from types import SimpleNamespace
        from urllib.parse import urlsplit
        from unittest.mock import AsyncMock, patch
        from fastapi.testclient import TestClient
        from playwright.sync_api import sync_playwright
        from routes.historical_assets import create_historical_assets_router
        from routes.market import create_market_router
        from routes.trades import create_trades_router
        from src.core.asset_market import AssetMarketCache
        from src.core.historical_memory.store import HistoricalStore
        from tests import test_trade_workspace_batch1 as auth
        from tools.validation.browser_runtime import launch_chromium
        import dtos_app

        fixture = auth.AuthenticatedTradeBoundaryTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.enterContext(patch.object(dtos_app, 'account_store', fixture.store))
        self.enterContext(patch('services.sleeper.sync_sleeper', side_effect=AssertionError('no refresh on read')))
        data = fixture.data
        data.clear()
        data.update(source(league_id='league-1'))
        # Reproduce the two native roster IDs independently of their rank.
        remap = {1:2, 2:5, 3:8, 4:1, 5:3, 6:6, 7:9, 8:7, 9:4, 10:10}
        for team in data['teams']:
            rid = remap[team['roster_id']]
            team['roster_id'] = rid
            team['team_name'] = {1:'Chase Bank',4:'Week3 is a bigger joke',10:'Markgus13'}.get(rid,f'Fixture {rid}')
        names = {team['roster_id']:team['team_name'] for team in data['teams']}
        for row in data['pick_ledger']:
            rid = remap[row['original_roster_id']]
            owner = 4 if (rid,row['season'],row['round'])==(1,2027,1) else rid
            row.update(original_roster_id=rid,current_owner_id=owner,original_team=names[rid],current_owner=names[owner])
        data['traded_picks'] = [dict(season='2027',round=1,roster_id=1,owner_id=4,previous_owner_id=1)]
        data['league']['roster_positions'] = data['roster_positions']
        data['league']['scoring_settings'] = data['scoring_settings'] = {'rec':1}
        for team in data['teams']:
            team['picks_owned'] = [p for p in data['pick_ledger'] if p['current_owner_id']==team['roster_id']]
        baseline = os.environ.get('DTOS_TIER_BASELINE') == '1'
        if not baseline:
            publish_pick_context(data)
        state = {'data':data, 'last_sync':datetime.now(timezone.utc).isoformat()}
        store = HistoricalStore(Path(fixture.folder.name)/'history.sqlite3')
        cache = AssetMarketCache()
        self.addCleanup(cache.clear)
        market = cache.get(data,state,store,'league-1')
        app = fixture.client.app
        app.router.routes.clear()
        app.include_router(create_trades_router(ensure_fresh=AsyncMock(),require_data=lambda:data,page=dtos_app.page))
        self.enterContext(patch('routes.market.historical_store',store))
        self.enterContext(patch('routes.historical_assets.historical_store',store))
        app.include_router(create_market_router(require_data=lambda:data,state=state,league_id='league-1',
            page=dtos_app.page,context_resolver=lambda:SimpleNamespace(state=state,league_id='league-1',market=cache,projection=None)))
        app.include_router(create_historical_assets_router(league_id='league-1',require_data=lambda:data,page=dtos_app.page))
        prices={rid:canonical_pick_market(pick(data,rid),data['market_data'])['normalized_market_price'] for rid in (1,10)}
        self.assertEqual(market.directory(asset_type='pick',year=2027,round_number=1)['total'],10)
        self.assertTrue(all(v is not None for v in prices.values()))
        self.assertEqual(prices[1]==prices[10],baseline)
        static = TestClient(dtos_app.app)
        reqs = []
        def transport(route):
            parsed=urlsplit(route.request.url)
            path=parsed.path+('?' + parsed.query if parsed.query else '')
            self.assertEqual(parsed.hostname,'dtos.test')
            reqs.append(parsed.path)
            headers={name:value for name,value in route.request.headers.items() if name in ('content-type','x-csrf-token')}
            response=fixture.client.request(route.request.method,path,headers=headers,content=route.request.post_data)
            if response.status_code==404 and path.startswith('/static/'):
                response=static.get(path)
            route.fulfill(status=response.status_code,content_type=response.headers.get('content-type'),body=response.content)
        evidence = os.environ.get('DTOS_PICK_TIER_EVIDENCE')
        with sync_playwright() as pw:
            browser=launch_chromium(pw,headless=True)
            try:
                for width,height in ((320,568),(390,844),(1280,900)):
                    page=browser.new_page(viewport={'width':width,'height':height})
                    page.route('**/*',transport)
                    def capture(name):
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth-innerWidth'),0)
                        if evidence:
                            page.screenshot(path=str(Path(evidence)/f'{name}-{width}.png'),full_page=True)
                    for rid, owner, tier in ((1,4,'Mid'),(10,10,'Early')):
                        page.goto(f'https://dtos.test/picks/PICK-2027-R1-ORIG{rid}')
                        text=page.locator('body').inner_text()
                        self.assertIn(names[rid],text)
                        if not baseline:
                            self.assertIn(tier+' estimate',text)
                            self.assertIn(f'{prices[rid]} Market points',text)
                        capture(f'pick-details-{rid}')
                        page.goto('https://dtos.test/market?position=PICK&q=2027+round+1')
                        row=page.locator(f'[data-asset-id="pick:2027:1:{rid}"]')
                        self.assertIn(str(prices[rid]),row.inner_text())
                        if not baseline:
                            self.assertIn(tier+' estimate',row.inner_text())
                        capture(f'market-{rid}')
                        page.goto('https://dtos.test/trades/create?front_office=1')
                        page.locator('#trade-partner').select_option(str(owner))
                        if width < 761:
                            page.locator('[data-side="received"]').click()
                        receive = page.locator(f'#trade-received-board [data-asset-id="2027-R1-{rid}"]')
                        self.assertIn(str(prices[rid]),receive.inner_text())
                        if not baseline:
                            self.assertIn(tier+' estimate',receive.inner_text())
                        self.assertNotIn('/api/trades/generate',reqs)
                        # The workspace includes the exact Market quote and tier used by the builder, even before discovery.
                        payload=fixture.client.get('/api/trades/workspace?front_office=1').json()
                        trade=next(a for t in payload['teams'] for a in t['assets'] if a['asset_id']==f'2027-R1-{rid}')
                        self.assertEqual(trade['trade_value'],prices[rid])
                        self.assertEqual(trade['projected_range'],'UNKNOWN' if baseline else tier.upper())
                        capture(f'trade-{rid}')
                    page.close()
                if not baseline:
                    from src.core.valuation_intelligence.engine import build_valuation_intelligence
                    before_generation=market.identity()['market_generation']
                    data=deepcopy(data)
                    mover=next(team for team in data['teams'] if team['roster_id']==1)
                    mover['points_for']=2500
                    publish_pick_context(data)
                    state['data']=data
                    data['valuation_intelligence']=build_valuation_intelligence(data,state)
                    updated=cache.get(data,state,store,'league-1')
                    self.assertNotEqual(before_generation,updated.identity()['market_generation'])
                    changed_price=canonical_pick_market(pick(data,1),data['market_data'])['normalized_market_price']
                    self.assertLess(changed_price,prices[1])
                    page=browser.new_page(viewport={'width':390,'height':844})
                    page.route('**/*',transport)
                    page.goto('https://dtos.test/market?position=PICK&q=2027+round+1')
                    item=page.locator('[data-asset-id="pick:2027:1:1"]').inner_text()
                    self.assertIn('Late estimate',item)
                    self.assertIn(str(changed_price),item)
                    self.assertIn('Week3 is a bigger joke',item)
                    if evidence:
                        page.screenshot(path=str(Path(evidence)/'market-1-after-standings-move-390.png'),full_page=True)
                    page.close()
            finally:
                browser.close()
