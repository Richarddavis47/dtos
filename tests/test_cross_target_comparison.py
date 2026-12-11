"""Evaluate exact offers in Trade For and compare the recorded results."""
from copy import deepcopy
import os
from pathlib import Path
import unittest

from playwright.sync_api import sync_playwright
from tests import test_offer_comparison_browser as comparisons
from tools.validation.browser_runtime import launch_chromium


class CrossTargetComparisonTests(unittest.TestCase):
    def journey(self, *, hold=False):
        fixtures = comparisons.OfferComparisonBrowserTests()
        self.addCleanup(fixtures.doCleanups)
        source, helper, fixture = fixtures.fixture()
        if hold:
            for row in source.rows:
                if row['player_id'] == 'a':
                    row['stats'] = {'pass_yd': 40}
            source.publish(fixture)

        engine = self.enterContext(sync_playwright())
        browser = launch_chromium(engine, headless=True)
        self.addCleanup(browser.close)
        page, requests, _, _, errors = helper.page(browser, fixture, 320, 432)
        def mutations():
            return [r for r in requests if r[0] == 'POST' and r[1].startswith('/api/trades/')]

        helper.ready(page, '/trades/trade-for?front_office=1&asset_id=d&choose_target=1')
        self.assertEqual(mutations(), [])
        page.select_option('#trade-strategy', 'WIN NOW')
        page.select_option('#trade-valuation-mode', 'custom' if hold else 'neutral')

        def pin(with_pick=False):
            page.locator('[data-side=sent]').click()
            if with_pick:
                page.locator('#trade-sent-board button[data-asset-id="2028-R1-3"]').click()
            page.locator('#trade-sent-board button[data-asset-id=a]').click()
            with page.expect_response(lambda r: r.url.endswith('/api/trades/evaluate') and r.request.method == 'POST') as response:
                page.locator('#trade-run').click()
            body = response.value.json()
            self.assertIn('evaluation', body, body)
            action = page.get_by_role('button', name='Pin for another target', exact=True)
            draft = deepcopy(helper.draft(page))
            action.click()
            self.assertEqual(helper.draft(page)['currentProposal'], draft['currentProposal'])
            return body['evaluation']

        first = pin()
        first_pin = deepcopy(helper.draft(page)['comparisonOffers'][0])
        panel = page.locator('#trade-comparison')
        tray = page.locator('#trade-comparison-tray')
        tray.get_by_text('Choose another Trade For target').click()
        target_name = next(player['name'] for team in fixture.editor.data['teams']
                           for player in team['players'] if player['id'] == 'c')
        tray.get_by_role('searchbox').fill(target_name)
        tray.get_by_role('link').filter(has_text=target_name).click()
        page.wait_for_url('**/trades/trade-for?front_office=1&asset_id=c&choose_target=1')
        page.wait_for_function("!document.querySelector('#trade-context').textContent.includes('Loading')")
        self.assertEqual(len(mutations()), 1)
        self.assertEqual(helper.draft(page)['requiredIncomingAsset'], 'c')
        self.assertEqual(helper.draft(page)['comparisonOffers'][0]['proposal'], first_pin['proposal'])
        second = pin(with_pick=True)
        self.assertEqual([r[1] for r in mutations()], ['/api/trades/evaluate'] * 2)
        draft = deepcopy(helper.draft(page))
        self.assertEqual(draft['comparisonOffers'][1]['proposal']['assets_sent'], ['2028-R1-3', 'a'])
        first_delta, second_delta = [r['decision_context']['lineup_comparisons']['current_week']['delta'] for r in (first, second)]
        self.assertGreater(second_delta, first_delta)
        self.assertGreater(second['market_evidence']['sent']['total'], first['market_evidence']['sent']['total'])
        for width, height in [(320, 432), (390, 844)]:
            page.set_viewport_size(dict(width=width, height=height))
            fixtures.open_readonly(page, requests)
            self.assertEqual(panel.get_attribute('data-comparison-state'), 'retained')
            self.assertIn('NOT REVALIDATED', panel.inner_text())
            self.assertIn('Keep your roster', panel.inner_text())
            self.assertIn('Draft picks spent: 2028', panel.inner_text())
            self.assertNotIn('2028-R1-3', panel.inner_text())
            self.assertEqual(panel.locator('.tw-target-gains strong').all_text_contents(),
                             ['0.00', f'{first_delta:+.2f}', f'{second_delta:+.2f}'])
            if folder := os.environ.get('DTOS_CROSS_TARGET_EVIDENCE'):
                panel.screenshot(path=str(Path(folder) / f'{"hold" if hold else "compare"}-{width}.png'))
            self.assertIn('Custom DTOS' if hold else 'Neutral Market', panel.inner_text())
            self.assertEqual('projects more starting-lineup points than either' in panel.inner_text(), hold)
            self.assertEqual(page.evaluate('document.documentElement.scrollWidth'), width)
            remove = panel.get_by_role('button', name='Remove offer 2')
            self.assertTrue(remove.evaluate('''e => {
                e.scrollIntoView({block: 'center'});
                const r = e.getBoundingClientRect();
                const nav = document.querySelector('.manager-nav').getBoundingClientRect();
                return r.height >= 44 && r.top >= 0 && r.bottom <= nav.top &&
                    e.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2));
            }'''))
            disclosure = panel.get_by_text('Exact offer and original assessment')
            disclosure.last.press('Enter')
            self.assertTrue(disclosure.last.evaluate('e=>e.parentElement.open'))
            self.assertEqual(len(mutations()), 2)
            if folder := os.environ.get('DTOS_CROSS_TARGET_EVIDENCE'):
                panel.screenshot(path=str(Path(folder) / f'{"hold" if hold else "compare"}-{width}-expanded.png'))
            panel.get_by_role('button', name='Return to my offer or draft').click()
        self.assertEqual(helper.draft(page)['comparisonOffers'], draft['comparisonOffers'])
        self.assertEqual(helper.draft(page)['currentProposal'], draft['currentProposal'])
        if not hold:
            row = next(row for row in source.rows if row['player_id'] == 'a')
            row['stats'] = {'pass_yd': 22}
            source.publish(fixture)
            page.reload()
            page.wait_for_function("!document.querySelector('#trade-context').textContent.includes('Loading')")
            fixtures.open_readonly(page, requests)
            self.assertEqual(panel.get_attribute('data-comparison-state'), 'stale')
            self.assertIn('projection generation', panel.inner_text())
            self.assertEqual(panel.locator('.tw-target-gains').count(), 0)
            if folder := os.environ.get('DTOS_CROSS_TARGET_EVIDENCE'):
                panel.screenshot(path=str(Path(folder) / 'stale.png'))
        self.assertEqual(len(mutations()), 2)
        self.assertFalse(errors, errors)

    def test_cross_target_win_now_larger_gain_costs_an_exact_pick(self):
        self.journey()

    def test_cross_target_holding_projects_more_than_either_trade(self):
        self.journey(hold=True)
