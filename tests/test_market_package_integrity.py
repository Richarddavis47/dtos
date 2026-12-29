"""Neutral sums, directional package checks and live price disclosures."""
from itertools import permutations
from random import Random
from types import SimpleNamespace
import unittest

from src.core.trade_intelligence.market_balance import market_balance, package_market
from tests import test_trade_calculator_browser as calculator
from tests import test_trade_package_adjustment as prepared


def assets(*amounts):
    return tuple(SimpleNamespace(asset_id=str(i), trade_value=n) for i, n in enumerate(amounts))


class RawMarketTests(unittest.TestCase):
    def test_permutation_and_reversal_preserve_unadjusted_totals(self):
        for package in (assets(900, 50, 50), assets(500, 500), assets(0.1, 0.2, 0)):
            for reordered in permutations(package):
                left = market_balance(reordered, assets(1000))
                right = market_balance(assets(1000), package)
                self.assertEqual(left['sent'], right['received'])
                self.assertEqual(left['difference'], -right['difference'])
                self.assertFalse(left['package_adjustments'])
        self.assertEqual(package_market(assets(.1, .2))['total'], .3)

    def test_monotonicity_and_closed_exchanges(self):
        rng = Random(73641)
        for _ in range(250):
            values = [rng.randint(0, 1000) for _ in range(rng.randint(1, 12))]
            a, b, c = assets(*values), assets(*values, 1), assets(1000)
            self.assertEqual(market_balance(a, b)['difference'], 1)
            self.assertEqual(market_balance(a, a)['difference'], 0)
            self.assertEqual(sum(market_balance(x, y)['difference']
                                 for x, y in ((a, b), (b, c), (c, a))), 0)
            self.assertEqual(package_market(assets(values[0] + 1, *values[1:]))['total'], sum(values) + 1)

    def test_unavailable_and_invalid_inputs_do_not_establish_balance(self):
        for bad in (-1, False, float('inf'), float('nan'), '5'):
            with self.assertRaises(ValueError):
                package_market(assets(bad))
        self.assertEqual(package_market(assets(0, None))['known_subtotal'], 0)
        self.assertIsNone(market_balance(assets(0, None), assets(1))['difference'])
        self.assertIsNone(market_balance(assets(0), assets(0))['ratio'])
        self.assertEqual(market_balance(assets(*([1] * 1000)), assets(1000))['difference'], 0)

    def test_equal_total_does_not_override_counterparty_loss(self):
        fixture = prepared.TradePackageAdjustmentTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        result = fixture.evaluate()
        self.assertEqual(result['market_evidence']['difference'], 0)
        self.assertTrue(result['package_adjustment']['partner']['blocks_recommendation'])
        self.assertFalse(result['generated_trade_eligible'])
        with self.assertRaises(ValueError):
            fixture.evaluate(assets_sent=('nix', 'nix'))


class CalculatorContextTests(unittest.TestCase):
    def setUp(self):
        self.case = calculator.CalculatorBrowserTests()
        self.case.setUp()
        self.ours, self.theirs = [t['assets'] for t in self.case.data['teams']]

    def add_pick(self, page):
        self.case.build(page)
        if page.locator('[data-side=sent]').is_visible():
            page.click('[data-side=sent]')
        page.locator('#trade-sent-board button[data-asset-id="pick:2028:1:3"]').click()

    def test_equal_sums_and_unequal_leaders_have_distinct_meaning(self):
        with self.case.fixture.page(320, workspace=self.case.data) as (page, requests):
            self.add_pick(page)
            context = page.locator('#trade-balance .tw-market-context')
            self.assertIn('You get the highest-priced asset', context.inner_text())
            context.locator('summary').press('Enter')
            self.assertIn('A (400) + 200 from the rest', context.inner_text())
            self.assertIn('differ by 200 Market points', context.inner_text())
            self.assertEqual(page.locator('#trade-balance .tw-valuation-gauge').get_attribute('data-balance'), 'even')
            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), 321)
            page.get_by_role('button', name='Remove A from calculator', exact=True).click()
            self.assertEqual(context.count(), 0)
            self.assertEqual(requests, [])

    def test_equal_highest_outgoing_highest_and_incomplete(self):
        for value, expected in ((600, 'same top price'), (625, 'They get the highest-priced asset'), (None, None)):
            self.ours[0]['trade_value'] = value
            with self.subTest(value=value), self.case.fixture.page(390, workspace=self.case.data) as (page, requests):
                self.add_pick(page)
                context = page.locator('#trade-balance .tw-market-context')
                if expected:
                    self.assertIn(expected, context.inner_text())
                else:
                    self.assertEqual(context.count(), 0)
                self.assertEqual(requests, [])

    def test_full_owned_coverage_does_not_imply_an_incoming_custom_price(self):
        values = {a['asset_id']: 0 for a in self.ours}
        self.case.data['personalization'] = dict(mode='custom', revision=3, available=True, values=values,
            personal_partial_available=True, personal_value_count=len(values), method_label='Absolute Slot')
        with self.case.fixture.page(375, workspace=self.case.data) as (page, requests):
            self.add_pick(page)
            self.assertIn('All 5 assets on your team', page.locator('.tw-active-valuation-notice').inner_text())
            self.assertIn('without a verified personal value', page.locator('.tw-personal-comparison').inner_text())
            self.assertTrue(page.locator('.tw-market-context').is_hidden())
            page.select_option('#trade-valuation-mode', 'neutral')
            self.assertTrue(page.locator('.tw-active-valuation-notice').is_hidden())
            self.assertTrue(page.locator('.tw-market-context').is_visible())
            self.assertEqual(requests, [])
