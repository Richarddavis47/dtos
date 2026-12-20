"""Guidance follows completed assessments without changing their disposition."""
from copy import deepcopy
import unittest

from tests import test_trade_scout_state_browser as browser
from services.trade_search_guidance import assessed_cost, search_guidance, summary_text
from services.trade_search_policy import SearchFunnel


def assessment(reason='MARKET_COST_WITHOUT_MATERIAL_BENEFIT'):
    return {'legal': True, 'legality': {'execution_status': 'NO IDENTIFIED OWNERSHIP OR CAPACITY BLOCKER'},
            'recommendation': 'NOT WORTH IT', 'market_evidence': {'availability': 'full'},
            'recommendation_trace': {'rule_reasons': [reason]},
            'dimensions': {'strategic_fit': {
                side: {'projection_coverage_complete': True, 'production_evidence': {
                    'mean_weekly_delta': 3.03829, 'material_weekly_threshold': 3.93934}}
                for side in ('active', 'partner')}}}


def add(funnel, ev, **kwargs):
    proposal = {'assets_sent': [str(funnel.counts['evaluated'])], 'assets_received': ['x']}
    return funnel.assessed({'proposal': proposal, 'evaluation': ev}, **kwargs)


class SearchGuidanceTests(unittest.TestCase):
    def test_mixed_costs_are_exclusive_and_hold_is_scoped(self):
        f = SearchFunnel(3)
        ev = assessment()
        ev['recommendation_trace']['rule_reasons'].append('SEVERE_MARKET_LOSS')
        original = deepcopy(ev)
        self.assertFalse(add(f, ev))
        self.assertEqual(ev, original)
        crowded = assessment()
        crowded['legality']['execution_status'] = 'REQUIRES ROSTER RESOLUTION'
        for side in crowded['dimensions']['strategic_fit'].values():
            side['roster_capacity'] = {'additional_spots_to_resolve': 1}
        self.assertFalse(add(f, crowded))
        self.assertFalse(add(f, crowded))
        guide = search_guidance(f, [])
        self.assertEqual([(r['kind'], r['count']) for r in guide['limits']], [('space', 2), ('fit', 1)])
        self.assertEqual(guide['space_sides'], {'active': 2, 'partner': 2})
        self.assertEqual(guide['hold']['count'], 1)
        self.assertTrue(guide['at_limit'])
        self.assertIn('2 of 3', summary_text(guide))
        self.assertFalse(guide['recommendation'])

    def test_incomplete_or_filtered_assessments_do_not_establish_a_hold(self):
        for change in ('custom', 'market', 'partner', 'filter', 'ownership'):
            with self.subTest(change=change):
                f = SearchFunnel(5)
                ev = assessment()
                if change == 'custom':
                    ev['personal_value_evidence'] = {'availability': 'partial'}
                elif change == 'market':
                    ev['market_evidence']['availability'] = 'partial'
                elif change == 'partner':
                    ev['dimensions']['strategic_fit']['partner']['projection_coverage_complete'] = False
                elif change == 'ownership':
                    ev['legal'] = False
                    ev['legality']['execution_status'] = 'NOT EXECUTABLE'
                add(f, ev, filtered=change == 'filter')
                self.assertIsNone(search_guidance(f, [])['hold'])

    def test_absent_and_insufficient_inputs_are_distinct(self):
        f = SearchFunnel(5)
        self.assertEqual(search_guidance(f, [])['status'], 'no_packages')
        self.assertEqual(search_guidance(f, [], projection_available=False)['status'], 'incomplete')
        ev = assessment()
        ev.update(recommendation=None, market_evidence={'availability': 'partial'})
        add(f, ev)
        guide = search_guidance(f, [])
        self.assertEqual(guide['status'], 'incomplete')
        self.assertIsNone(guide['hold'])

    def test_partner_limitation_and_optional_results_stay_separate(self):
        f = SearchFunnel(5)
        ev = assessment('WIN_NOW_PRODUCTION_FIT')
        ev.update(recommendation='WORTH PURSUING', lineup_impact={'partner': {'delta': -20.05}})
        ev['dimensions']['counterparty_plausibility'] = {'assessment': 'LOW'}
        self.assertFalse(add(f, ev))
        self.assertIn('other team loses', f.near()[0]['assessed_cost'])
        optional = deepcopy(ev)
        optional.update(recommendation='FAIR / OPTIONAL')
        optional['dimensions'].update(confidence={'assessment': 'HIGH'}, counterparty_plausibility={'assessment': 'STRONG'})
        self.assertTrue(add(f, optional))
        summary = search_guidance(f, [{'evaluation': optional}])
        self.assertEqual({r['kind'] for r in summary['limits']}, {'optional', 'partner'})
        self.assertIsNone(summary['hold'])
        self.assertIsNone(search_guidance(f, [{'evaluation': optional, 'variants': [
            {'evaluation': {'generated_trade_eligible': True}}]}]))

    def test_threshold_is_recorded_and_never_guessed(self):
        ev = assessment()
        text = assessed_cost(ev, 'STRATEGICALLY POOR')
        self.assertIn('3.04', text)
        self.assertIn('3.94', text)
        ev['dimensions']['strategic_fit']['active']['projection_coverage_complete'] = False
        self.assertNotIn('3.94', assessed_cost(ev, 'STRATEGICALLY POOR'))

    def test_expanding_a_pick_choice_and_returning_never_runs_another_search(self):
        fixture = browser.ScoutWorkspaceStateBrowserTests()
        workspace = fixture.workspace()

        def option(year, rd, price):
            pid = f'{year}-R{rd}-2'
            item = dict(asset_id=pid, label=f'{year} Round {rd} (Original Team)', kind='pick',
                        year=year, season=year, round=rd, original_roster_id=2, market_value=price)
            workspace['teams'][1]['assets'].append(item)
            row = fixture.offer(['player:a'], ['player:x', pid])
            row['proposal_presentation'] = {'receive': [item]}
            row['evaluation']['generated_trade_eligible'] = True
            return row

        primary = option(2029, 1, 337)
        primary['variants'] = [option(2027, 2, 325)]
        # A Shop response can include the very same exact return as both
        # a ranked row and a nested variant. Keep its rank and show it once.
        repeated = deepcopy(primary['variants'][0])
        repeated['proposal']['assets_received'].reverse()
        shop = dict(workflow='shop', count=2, results=[primary, repeated],
                      markets=[dict(counterparty_roster_id=2, returns=[primary, repeated])])
        recommended = dict(workflow='recommended', count=1, results=[primary])
        for route, result in [('/trades/recommended', recommended), ('/trades/shop?asset_id=player:a', shop)]:
            with fixture.page(320, api=lambda r, p: r.fulfill(json=result), workspace=workspace) as (page, requests):
                fixture.ready(page, route)
                page.locator('#trade-find').click()
                offered = page.locator('#trade-result')
                label = offered.locator('.tw-pick-options')
                label.wait_for()
                self.assertIn('2027 Round 2', label.inner_text())
                self.assertEqual(offered.locator('.tw-related-offers').locator('..').locator('summary').first.inner_text(), '1 related package option')
                offered.get_by_text('1 related package option', exact=True).press('Enter')
                detail = offered.locator('.tw-pick-choice')
                self.assertIn('2029 Round 1 (Original Team)', detail.inner_text())
                self.assertIn('337 → 325', detail.inner_text())
                offered.locator('.tw-related-offers').get_by_text('Review trade', exact=True).click()
                offered.get_by_text('Back to offers', exact=True).click()
                detail.wait_for()
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), 320)
                self.assertEqual([r[0] for r in requests], ['generate'])

    def test_visible_hold_and_no_new_request_when_checking_counts(self):
        fixture = browser.ScoutWorkspaceStateBrowserTests()
        f = SearchFunnel(5)
        add(f, assessment())
        crowded = assessment()
        crowded['legality']['execution_status'] = 'REQUIRES ROSTER RESOLUTION'
        crowded['dimensions']['strategic_fit']['active']['roster_capacity'] = {'additional_spots_to_resolve': 1}
        add(f, crowded)
        missing = assessment()
        missing.update(recommendation=None, market_evidence={'availability': 'partial'})
        add(f, missing)
        guide = search_guidance(f, [])
        result = dict(search_evidence=f.result(0), workflow='shop', results=[], markets=[], count=0,
                      search_guidance=guide, quiet_state=summary_text(guide))
        with fixture.page(390, api=lambda r, p: r.fulfill(json=result)) as (page, requests):
            fixture.ready(page, '/trades/shop?asset_id=player:a')
            page.locator('#trade-find').click()
            summary = page.locator('.tw-search-guidance')
            summary.wait_for()
            self.assertIn('Holding is better', summary.inner_text())
            self.assertGreaterEqual(summary.locator('strong').bounding_box()['y'],
                                    summary.locator('a').evaluate('e => e.getBoundingClientRect().bottom'))
            self.assertIn('1 assessment needed', page.locator('#trade-result').inner_text())
            summary.locator('summary').press('Enter')
            self.assertIn('counts once', summary.inner_text())
            self.assertEqual(len(requests), 1)
