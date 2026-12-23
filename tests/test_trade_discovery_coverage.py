"""Exact ownership, roster feasibility, complementary production and Custom gaps."""
from dataclasses import replace
from types import SimpleNamespace
import unittest

from services.recommended_trade_search import construct
from services.trade_exchange_candidates import complement_id
from src.core.intelligence import generate_proposals
from tests.test_trade_exchange_candidates import player, selection
from tests import test_personal_rankings_partial as partial


class ComplementTests(unittest.TestCase):
    def test_only_use_supported_spare_weeks_and_actual_prices(self):
        pick = selection(price=300)
        candidates = {str(i): player(str(i), 'WR', price)
                      for i, price in enumerate((100, 105, 135, 101, None))}
        rows = [{'asset_id': key, 'weeks': [{'week': 2, 'donor_optimal_starter': key == '0'}]}
                for key in candidates]
        donor = {'weekly': {'2': {'available': True}}}
        self.assertEqual(complement_id(400, pick, rows, candidates, donor), '3')
        self.assertEqual(complement_id(400, pick, rows[:3], candidates, donor), '1')
        self.assertIsNone(complement_id(400, pick, rows, candidates, {'weekly': {}}))
        self.assertIsNone(complement_id(400, pick, rows[2:3], candidates, donor))
        self.assertIsNone(complement_id(300, pick, rows, candidates, donor))

    def test_outside_shortlist_player_and_specific_pick_both_directions(self):
        pick = selection(price=300)
        reserve = player('reserve', 'WR', 100)
        star = player('starter', 'QB', 400, 2)
        crowd = [player(str(i), 'WR', 400 - i) for i in range(26)]
        money = replace(pick, asset_id='2029-R2-5', original_roster_id=5)
        pools = {1: [money, pick, reserve, *crowd], 2: [star]}
        admission = SimpleNamespace(capacity_supported=True,
            active={1: {reserve.asset_id}, 2: {star.asset_id}}, allows=lambda *args: True,
            signature=lambda *args: (1, 1), allows_signatures=lambda *args: True)

        def packages(buyer, protected=(), excluded=()):
            partner = 3 - buyer
            workspace = dict(active_roster_id=buyer, candidate_admission=admission, pools=pools)
            send, receive = (pick, star) if buyer == 1 else (star, pick)
            thesis = dict(partner_id=partner, send={'asset_id': send.asset_id},
                receive={'asset_id': receive.asset_id}, complement_id='reserve',
                analysis_strategy='WIN NOW' if buyer == 1 else 'REBUILD')
            rows = construct(workspace, thesis, set(protected), set(excluded), search_phase=1)
            identities = [(tuple(sorted(a.asset_id for a in row.assets_sent)),
                           tuple(sorted(a.asset_id for a in row.assets_received))) for row in rows]
            self.assertLessEqual(len(identities), 6)
            self.assertEqual(len(set(identities)), len(identities))
            return identities

        desired = ((pick.asset_id, 'reserve'), ('starter',))
        self.assertIn(desired, packages(1))
        self.assertEqual(packages(1), packages(1))
        self.assertIn(desired[::-1], packages(2))
        self.assertNotIn(desired, packages(1, protected=['reserve']))
        self.assertNotIn(desired[::-1], packages(2, excluded=['reserve']))
        admission.allows = lambda *args: False
        self.assertNotIn(desired, packages(1))

    def test_capacity_filter_precedes_shape_limit_in_both_orientations(self):
        # One active player leaves and one arrives. The nearest quoted
        # replacement is on a reserve list and cannot open an active spot.
        from services.trade_candidate_admission import CandidateAdmission
        admission = CandidateAdmission.__new__(CandidateAdmission)
        admission.capacity_supported = True
        admission.active = {1: {'useful'}, 2: {'target'}}
        admission.capacity = 1
        admission.capacity_checks = admission.capacity_rejections = 0
        outgoing = (player('reserve', 'TE', 300), player('useful', 'TE', 299))
        incoming = (player('target', 'QB', 300, 2),)
        for mirrored in (False, True):
            args = ((2, 1, incoming, outgoing) if mirrored else (1, 2, outgoing, incoming))
            required = {'required_sent_asset_id' if mirrored else 'required_received_asset_id': 'target'}
            def first(gate):
                offers = generate_proposals(*args, construction_only=True, candidate_admission=gate, **required)
                return (offers[0].assets_received if mirrored else offers[0].assets_sent)[0].asset_id
            self.assertEqual(first(None), 'reserve')
            self.assertEqual(first(admission), 'useful')
        self.assertGreater(admission.capacity_rejections, 0)

    def test_history_priority_keeps_exact_diagnostic_identities(self):
        target = player('target', 'WR', 125, 2)
        diagnostic = {}
        generate_proposals(1, 2, (player('runner', 'RB', 125),), (target,),
                           construction_only=True, required_received_asset_id='target',
                           search_diagnostics=diagnostic, construction_preference=lambda *_: ())
        first = diagnostic['package_boundaries'][0]['nearest_constructions'][0]
        self.assertEqual(first['assets_sent'], ['runner'])
        self.assertEqual(first['assets_received'], ['target'])


class PersonalGapTests(unittest.TestCase):
    def setUp(self):
        self.gap = partial.PartialTradeHTTPTests()
        self.gap.setUp()
        self.addCleanup(self.gap.doCleanups)
        self.gap.missing()
        self.fixture = self.gap.f.fixture

    def test_target_gap_does_not_claim_missing_neutral_or_start_evaluation(self):
        original = self.gap.f.document()
        for key in ('c', '2028-R2-4'):
            calc = self.fixture.trade('custom', endpoint='calculate', assets_received=[key]).json()
            self.assertIsNotNone(calc['market']['received']['total'])
            self.assertEqual(calc['personal']['verdict'], 'UNAVAILABLE')
            response = self.fixture.trade('custom', endpoint='generate', workflow='trade_for',
                                          asset_id=key, partner_roster_id=0)
            self.assertEqual(response.status_code, 200, response.text)
            result = response.json()
            self.assertIn('Absolute Slot', result['quiet_state'])
            self.assertNotIn('Canonical Market price is unavailable', result['quiet_state'])
            self.assertEqual(result['search_evidence']['full_evaluations'], 0)
        self.assertEqual(original, self.gap.f.document())

    def test_one_side_explains_custom_gap_on_authenticated_calculator(self):
        from tests.test_personal_trade_browser import PersonalTradeBrowserTests
        from tools.validation.browser_runtime import launch_chromium
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                helper = PersonalTradeBrowserTests()
                page, posts, errors = helper.page(browser, self.fixture, 320, 432)
                page.goto('http://testserver/trades/calculator')
                page.locator('#trade-valuation-mode').wait_for()
                page.locator('#trade-partner').select_option('2')
                if not page.locator('#trade-received-board').is_visible():
                    page.locator('[data-side="received"]').click()
                page.locator('#trade-received-board button[data-asset-id="c"]').click()
                box = page.locator('#trade-balance')
                self.assertIn('Absolute Slot', box.inner_text())
                self.assertIn('Market 500', box.inner_text())
                self.assertTrue(box.get_by_role('link', name='See missing prices').is_visible())
                page.locator('#trade-valuation-mode').select_option('neutral')
                self.assertNotIn('Absolute Slot', box.inner_text())
                self.assertIn('Market 500', box.inner_text())
                page.locator('#trade-valuation-mode').select_option('custom')
                page.reload()
                page.locator('#trade-valuation-mode').wait_for()
                self.assertIn('Absolute Slot', box.inner_text())
                self.assertFalse(posts)
                self.assertFalse(errors)
            finally:
                browser.close()
