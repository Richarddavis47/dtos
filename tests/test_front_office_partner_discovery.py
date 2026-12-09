"""Controlled roster coverage and account-bound partner handoffs."""
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
import os
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, patch
from urllib.parse import urlsplit

from fastapi.responses import HTMLResponse
from playwright.sync_api import sync_playwright

from components.front_office_intelligence import front_office_center
from routes.front_offices import create_front_offices_router
from services.front_office_intelligence import build_front_office_center
from src.core.front_office_intelligence.engine import _compatibility
from tests import test_dynamic_needs as needs_controls
from tests import test_trade_workspace_batch1 as boundary
from tests.test_trade_intelligence import fixture_data
from tools.validation.browser_runtime import launch_chromium


def day_traders_shape():
    data = fixture_data()
    data['league']['name'] = 'Day Traders fixture'
    data['league']['roster_positions'] = ['QB', 'RB', 'RB', 'WR', 'WR', 'TE', 'FLEX', 'SUPER_FLEX']
    for rid in range(4, 11):
        row = deepcopy(data['teams'][0])
        row.update(roster_id=rid, owner=f'Owner {rid}', team_name=f'Team {rid}')
        for player in row['players']:
            original = player['id']
            current = f'{rid}-{original.split("-", 1)[1]}'
            player.update(id=current, name=f'Player {current}')
            data['players'][current] = dict(data['players'][original], full_name=player['name'])
        row['picks_owned'] = []
        data['teams'].append(row)
    return data


class FrontOfficePartnerDiscoveryTests(unittest.TestCase):
    def test_nine_fallbacks_are_unconfirmed_without_a_trade_search(self):
        data = day_traders_shape()
        with patch('src.core.trade_intelligence.trade_intelligence.opportunities',
                   side_effect=AssertionError('Front Office opening must not search')):
            view = build_front_office_center(data, 1)
        self.assertEqual(len(view['compatibilities']), 9)
        self.assertTrue(all(pair.score == 40 and pair.discovery_score is None for pair in view['compatibilities']))
        html = front_office_center(view)
        self.assertEqual(html.count('Roster fit unconfirmed'), 9)
        self.assertIn('cannot distinguish partners by roster fit', html)
        self.assertNotIn('40/100', html)

    def test_one_qb_recipient_specific_depth_and_a_supported_tie(self):
        fixture = needs_controls.CanonicalDiagnosticTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        shapes = [
            [('QB', 22), ('QB', 16), ('RB', 22), ('RB', 20), ('RB', 19), ('WR', 8), ('WR', 7)],
            [('QB', 22), ('QB', 16), ('RB', 8), ('RB', 7), ('WR', 22), ('WR', 20), ('WR', 19)],
        ]
        fixture.publish([[(f'{rid}-{i}', pos, points) for i, (pos, points) in enumerate(shape)]
                         for rid, shape in enumerate([*shapes, shapes[1]], 1)],
                        ['QB', 'RB', 'WR', 'BN', 'BN', 'BN', 'BN'], league='separate-one-qb')
        with patch('src.core.projection_intelligence.projection_service', fixture.service):
            view = build_front_office_center(fixture.data, 1)
        first_pair, second_pair = view['compatibilities']
        for pair in (first_pair, second_pair):
            self.assertEqual(pair.first_matches, ('WR',))
            self.assertEqual(pair.second_matches, ('RB',))
            self.assertEqual(pair.discovery_score, 70)
        html = front_office_center(view)
        self.assertEqual(html.count('70/100 · tied'), 2)
        self.assertIn('Team 1 has modeled RB depth that could help', html)
        self.assertIn('Team 2 has modeled WR depth that could help', html)

        first, second, _ = view['reports']
        diagnostics = deepcopy(second.decision.diagnostics)
        for asset in diagnostics['positions']['WR']['surplus_assets']:
            asset['recipient_opportunities'] = [{'roster_id': 3, 'lineup_gain': 4}]
        diagnostics['positions']['WR']['disjoint_reserve_ids'] = []
        diagnostics['coverage'] = 'partial / unavailable'
        one_sided = _compatibility(fixture.data, first, replace(second, decision=replace(second.decision, diagnostics=diagnostics)))
        self.assertEqual(one_sided.first_matches, ())
        self.assertEqual(one_sided.second_matches, ('RB',))
        self.assertIsNone(one_sided.discovery_score)
        html = front_office_center({**view, 'compatibilities': (one_sided,)})
        self.assertIn('One-sided lead', html)
        self.assertIn('Projected WR need. Matching depth is unconfirmed.', html)

    def test_independent_two_way_lead_with_unprojected_qb_reserve(self):
        fixture = needs_controls.CanonicalDiagnosticTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        shapes = [
            [('QB', 22), ('QB', None), ('RB', 22), ('RB', 20), ('RB', 19), ('WR', 8), ('WR', 7)],
            [('QB', 22), ('QB', 16), ('RB', 8), ('RB', 7), ('WR', 22), ('WR', 20), ('WR', 19)],
            [('QB', 22), ('QB', 16), ('RB', 8), ('RB', 7), ('WR', 22), ('WR', 20), ('WR', 19)],
        ]
        rooms = [[(f'{rid}-{i}', pos, points) for i, (pos, points) in enumerate(shape)]
                 for rid, shape in enumerate(shapes, 1)]
        fixture.publish(rooms, ['QB', 'RB', 'WR', 'BN', 'BN', 'BN', 'BN'],
                        statuses={pid: {'status': 'Active'} for room in rooms for pid, _, _ in room},
                        league='weekly-leads-one-qb', observed_at=datetime.now(timezone.utc).isoformat())
        with patch('src.core.projection_intelligence.projection_service', fixture.service):
            view = build_front_office_center(fixture.data, 1)
        own = view['active'].decision.diagnostics
        self.assertEqual(len(own['optimal_ids']), 3)
        self.assertEqual(own['missing_projection_ids'], ['1-1'])
        self.assertFalse(own['positions']['RB']['surplus_assets'])
        pair = view['compatibilities'][0]
        self.assertEqual(pair.first_leads, ('WR',))
        self.assertEqual(pair.second_leads, ('RB',))
        self.assertIsNone(pair.discovery_score)
        rendered = front_office_center(view)
        self.assertIn('Two-way roster lead', rendered)
        self.assertIn('Team 1 has projected backups there. Check what they can spare.', rendered)
        self.assertIn('Team 2 has projected backups there. Check what they can spare.', rendered)
        out = Path(os.environ['DTOS_PARTNER_EVIDENCE']) if os.getenv('DTOS_PARTNER_EVIDENCE') else None
        if out:
            out.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as engine:
            browser = launch_chromium(engine, headless=True)
            try:
                for width in (320, 390):
                    page = browser.new_page(viewport={'width': width, 'height': 780}, has_touch=True)
                    page.set_content('<meta name="viewport" content="width=device-width, initial-scale=1">' + rendered)
                    card = page.locator('[data-partner-id="2"]')
                    card.get_by_text('Two-way roster lead', exact=True).wait_for()
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                    if out:
                        card.screenshot(path=str(out / f'partner-two-way-{width}.png'))
                    page.close()
            finally:
                browser.close()

    def test_24_of_31_superflex_fixture_does_not_infer_weak_depth(self):
        from services.front_office_brief import select_insights, weekly_evidence_gap
        fixture = needs_controls.CanonicalDiagnosticTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        positions = ['QB'] * 4 + ['RB'] * 9 + ['WR'] * 13 + ['TE'] * 5
        rooms = [[(f'{rid}-{i}', pos, None if i in {3, 11, 12, 23, 24, 25, 30} else 25 - i / 2)
                  for i, pos in enumerate(positions)] for rid in range(1, 11)]
        league = 'day-traders-weekly-shape-fictional'
        fixture.publish(rooms, ['QB', 'RB', 'RB', 'WR', 'WR', 'WR', 'TE', 'FLEX', 'FLEX', 'FLEX', 'SUPER_FLEX'],
                        statuses={pid: {'status': 'Active'} for room in rooms for pid, _, _ in room}, league=league)
        with patch('src.core.projection_intelligence.projection_service', fixture.service):
            view = build_front_office_center(fixture.data, 1)
        own = view['active'].decision.diagnostics
        self.assertEqual(len(own['optimal_ids']), 11)
        self.assertEqual(own['evidence']['projection_coverage']['supported'], 24)
        self.assertEqual(len(own['missing_projection_ids']), 7)
        self.assertIn('Sleeper projections are missing for some eligible QB, RB, TE, WR players.',
                      front_office_center(view))
        self.assertIn('all starting slots have a projected option', weekly_evidence_gap(own, 1))
        findings = select_insights({'roster_id': 1, 'strategy': 'WIN NOW', 'week': 1,
            'diagnostics': {'teams': {'1': own}}, 'league_name': league}, (), ())
        self.assertFalse(any(item['family'] == 'need' for item in findings))
        self.assertIn('cannot distinguish partners by roster fit', front_office_center(view))

    def test_account_and_league_scope_recheck_the_real_search(self):
        fixture = boundary.AuthenticatedTradeBoundaryTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        app = fixture.client.app
        app.include_router(create_front_offices_router(ensure_fresh=AsyncMock(),
            require_data=lambda: fixture.data, page=lambda title, body: HTMLResponse(body)))
        binding = fixture.client.get('/api/trades/workspace').json()['workspace_context']['binding']
        link = '/trades/recommended?front_office=1&partner=2&partner_league=league-1&partner_context=' + binding
        self.assertIn('data-recommendation-partner="2"', fixture.client.get(link).text)
        self.assertEqual(fixture.client.get(link.replace('league-1','league-2')).status_code, 404)
        self.assertEqual(fixture.client.get(link.replace(binding,'different-account-and-session')).status_code, 404)
        with patch('services.home_trade_opportunities.publish') as home_cache:
            response = fixture._post({'workflow':'recommended', 'partner_roster_id':0,
                'recommendation_partner':2, 'assets_sent':[], 'assets_received':[]}, path='generate')
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual(result['recommendation_partner'], 2)
        for key in ('results', 'near_misses', 'exploratory_results'):
            self.assertTrue(all(row['proposal']['partner_roster_id'] == 2 for row in result[key]))
        self.assertTrue(all(thesis['partner_id'] == 2 for thesis in result['discovery']['theses']))
        self.assertEqual(result['discovery']['potential_counterparties'], 1)
        home_cache.assert_not_called()
        rejected = fixture._post({'workflow':'recommended', 'partner_roster_id':0,
            'recommendation_partner':1}, path='generate')
        self.assertEqual(rejected.status_code, 422)
        from src.core.accounts import AccountService
        service = AccountService(fixture.store)
        other, _ = service.create_account('second-manager', 'Second', 'second fixture password')
        fixture.store.link_sleeper(other, sleeper_user_id='second-user', username='second-manager', display_name='Second')
        fixture.store.upsert_membership(other, {'league_id':'league-1', 'season':'2026'},
            'second-user', 3, 'Team 3', 'active')
        fixture.store.activate(other, 'league-1')
        token, _csrf = service.new_session(other)
        fixture.client.cookies.set('dtos_session',token)
        self.assertEqual(fixture.client.get(link).status_code, 404)
        self.assertIn('Team 3', fixture.client.get('/front-offices').text)

    def test_phone_handoff_waits_for_explicit_search_and_preserves_goal(self):
        fixture = boundary.AuthenticatedTradeBoundaryTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.client.app.include_router(create_front_offices_router(
            ensure_fresh=AsyncMock(), require_data=lambda: fixture.data,
            page=lambda title, body: HTMLResponse('<meta name="viewport" content="width=device-width, initial-scale=1">' + body)))
        with fixture.store.connect() as db:
            db.execute("INSERT INTO account_franchise_goals(account_id,league_id,roster_id,strategy,revision,updated_at) VALUES(?,?,?,?,?,?)",
                       (fixture.account_id,'league-1',1,'WIN NOW',1,'2026-12-03T00:00:00Z'))
        out = Path(os.environ['DTOS_PARTNER_EVIDENCE']) if os.getenv('DTOS_PARTNER_EVIDENCE') else None
        if out:
            out.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as engine:
            browser = launch_chromium(engine, headless=True)
            try:
                for width in (320, 390):
                    with self.subTest(width=width):
                        page = browser.new_page(viewport={'width':width,'height':780}, has_touch=True)
                        searches = []
                        def dispatch(route):
                            request = route.request
                            url = urlsplit(request.url)
                            if url.netloc != 'dtos.test':
                                return route.abort()
                            if url.path == '/api/trades/generate':
                                searches.append(request.post_data_json)
                                return route.fulfill(json={'workflow':'recommended','recommendation_partner':2,
                                    'results':[], 'quiet_state':'Scoped test search completed.'})
                            response = fixture.client.request(request.method, url.path + '?' + url.query,
                                content=request.post_data, headers={k:v for k,v in request.headers.items() if k in ('content-type','x-csrf-token')})
                            body = response.content
                            if url.path.startswith('/trades/') and b'<meta name="viewport"' not in body:
                                body = b'<meta name="viewport" content="width=device-width, initial-scale=1">' + body
                            route.fulfill(status=response.status_code, content_type=response.headers.get('content-type'), body=body)
                        page.route('**/*', dispatch)
                        page.goto('https://dtos.test/front-offices')
                        card = page.locator('[data-partner-id="2"]')
                        self.assertIn('Roster fit unconfirmed', card.inner_text())
                        self.assertIn('Team strategy for this search · Win Now', page.locator('body').inner_text())
                        if out:
                            card.screenshot(path=str(out/f'partner-after-{width}.png'))
                        card.get_by_role('link', name='Set up trade search').click()
                        page.wait_for_function("document.querySelector('#trade-strategy')?.value === 'WIN NOW'")
                        self.assertIn('Search only Team 2', page.locator('body').inner_text())
                        self.assertEqual(searches, [])
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),width)
                        if out:
                            page.screenshot(path=str(out/f'partner-trade-handoff-{width}.png'))
                        page.get_by_role('button', name='Generate Trades').click()
                        page.get_by_text('Scoped test search completed.', exact=False).first.wait_for()
                        self.assertEqual(len(searches), 1)
                        self.assertEqual(searches[0]['recommendation_partner'],2)
                        self.assertEqual(searches[0]['strategy'],'WIN NOW')
                        self.assertEqual(searches[0]['workspace_context']['league_id'],'league-1')
                        self.assertIn('Partner: Team 2', page.locator('#trade-result').inner_text())
                        page.close()
            finally:
                browser.close()
