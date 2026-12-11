"""Disposable authenticated source → store → HTTP → rendered partial Custom UI."""
from copy import deepcopy
import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from src.core.history_context.store import canonical_history_store
from src.core.relevant_players.service import apply_relevant_player_filter, prepare_ranking_player_names
from tests import test_personal_rankings_partial as controls
from tests import test_personal_trade_browser as existing
from tools.validation.browser_runtime import launch_chromium


class PartialCustomBrowserTests(unittest.TestCase):
    def test_partial_editor_and_supported_mixed_neutral_trade_at_all_widths(self):
        helper = existing.PersonalTradeBrowserTests()
        output = Path(os.environ['DTOS_PERSONAL_PARTIAL_EVIDENCE']) if os.getenv('DTOS_PERSONAL_PARTIAL_EVIDENCE') else None
        if output:
            output.mkdir(parents=True, exist_ok=True)
        measurements = []
        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                for width, height in helper.viewports:
                    with self.subTest(width=width):
                        fixture = controls.PartialTradeHTTPTests('test_supported_package_and_all_workflows_remain_usable_without_repricing')
                        fixture.setUp()
                        page = None
                        try:
                            saved = deepcopy(fixture.f.document())
                            fixture.missing()
                            trade = fixture.f.fixture
                            touch_browser = SimpleNamespace(new_page=lambda **kw: browser.new_page(has_touch=width < 500, **kw))
                            page, records, errors = helper.page(touch_browser, trade, width, height)
                            page.goto('http://testserver/account/my-dtos')
                            page.locator('[data-asset-id="player:a"] .personal-values').wait_for()
                            self.assertIn('Personal 250', page.locator('[data-asset-id="player:a"] .personal-values').inner_text())
                            self.assertIn('Personal price pending', page.locator('[data-asset-id="player:c"] .personal-values').inner_text())
                            dependence = 'Missing Market prices elsewhere in your saved order'
                            blocked_row = page.locator('[data-asset-id="player:c"]')
                            blocked_row.locator('summary').click()
                            self.assertTrue(blocked_row.get_by_text(dependence, exact=False).is_visible())
                            self.assertIn('6 saved assets', page.locator('#personal-warnings').inner_text())
                            disclosure = page.locator('#personal-compatibility-summary')
                            disclosure.focus()
                            page.keyboard.press('Tab')
                            page.keyboard.press('Shift+Tab')
                            self.assertTrue(disclosure.evaluate('e=>e===document.activeElement'))
                            self.assertNotEqual(disclosure.evaluate('e=>getComputedStyle(e).outlineStyle'), 'none')
                            disclosure.press('Enter')
                            self.assertTrue(page.locator('#personal-compatibility').evaluate('e=>e.open'))
                            self.assertIn('See missing prices', disclosure.inner_text())
                            issues = page.locator('#personal-compatibility-issues > li')
                            self.assertEqual(issues.count(), 1)
                            self.assertEqual(issues.locator('strong').inner_text(), 'b')
                            preview = page.get_by_role('button', name='Preview other method')
                            if output:
                                page.screenshot(path=str(output / f'missing-inputs-{width}.png'), full_page=True)
                            preview.click()
                            dialog = page.locator('#personal-method-dialog')
                            dialog.wait_for(state='visible')
                            comparison = dialog.locator('#personal-method-comparison').inner_text()
                            self.assertIn('Current: Absolute Slot · 6 personal values', comparison)
                            expected_priced = sum(row['custom_ranked'] and row['identity_available']
                                                  for row in fixture.f.editor.state()['rows'])
                            self.assertIn(f'Proposed: Relative Priced-Order · {expected_priced} personal values', comparison)
                            if output:
                                page.screenshot(path=str(output / f'method-preview-{width}.png'))
                            dialog.get_by_role('button', name='Keep current method').click()
                            self.assertTrue(preview.evaluate('e=>e===document.activeElement'))
                            self.assertEqual(fixture.f.document(), saved)
                            page.locator('#personal-search').fill('player:a')
                            issues.get_by_role('link', name='Go to saved rank', exact=False).click()
                            self.assertEqual(page.evaluate('document.activeElement.dataset.assetId'), 'player:b')
                            self.assertEqual(page.locator('#personal-search').input_value(), '')
                            if width < 500:
                                disclosure.scroll_into_view_if_needed()
                                box = disclosure.bounding_box()
                                page.touchscreen.tap(box['x'] + box['width']/2, box['y'] + box['height']/2)
                                self.assertFalse(page.locator('#personal-compatibility').evaluate('e=>e.open'))
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth-innerWidth'), 0)
                            if output:
                                output.mkdir(parents=True, exist_ok=True)
                                page.screenshot(path=str(output / f'partial-editor-{width}.png'), full_page=True)
                            self.assertFalse(records)
                            helper.choose_package(page)
                            self.assertFalse(page.locator('#trade-valuation-mode option[value="custom"]').is_disabled())
                            page.locator('#trade-run').click()
                            page.get_by_text('Custom DTOS · your personal assessment', exact=True).wait_for()
                            custom = records[-1]['response']['evaluation']
                            self.assertEqual(custom['personal_value_evidence']['ranking_availability'], 'partial')
                            page.locator('#trade-valuation-mode').select_option('neutral')
                            page.locator('#trade-run').click()
                            page.wait_for_function("document.querySelector('#trade-result')?.textContent.includes('WORTH PURSUING')")
                            neutral = records[-1]['response']['evaluation']
                            for field in ('market_evidence', 'lineup_impact', 'multi_horizon_impact'):
                                self.assertEqual(custom[field], neutral[field])
                            page.locator('#trade-valuation-mode').select_option('custom')
                            page.locator('#trade-edit').click()
                            if not page.locator('#trade-received-board').is_visible():
                                page.locator('[data-side="received"]').click()
                            page.locator('#trade-received-board button[data-asset-id="2028-R1-4"]').click()
                            page.locator('#trade-received-board button[data-asset-id="c"]').click()
                            self.assertIn('without a verified personal value', page.locator('.tw-personal-comparison').inner_text())
                            self.assertIn(dependence, page.locator('.tw-personal-comparison').inner_text())
                            recovery = page.locator('.tw-personal-comparison').get_by_role('link', name='See missing prices')
                            self.assertEqual(recovery.get_attribute('href'), '/account/my-dtos#personal-compatibility')
                            if output:
                                recovery.scroll_into_view_if_needed()
                                page.screenshot(path=str(output / f'blocked-trade-{width}.png'))
                            page.locator('#trade-run').click()
                            page.wait_for_function("document.querySelector('#trade-result.tw-error')?.textContent.includes('personal value')")
                            self.assertEqual(records[-1]['response']['detail']['code'], 'personal_evidence_unavailable')
                            self.assertIn(dependence, records[-1]['response']['detail']['message'])
                            self.assertNotIn('evaluation', records[-1]['response'])
                            draft = helper.draft(page)
                            page.locator('#trade-result').get_by_role('link', name='See missing prices').click()
                            page.wait_for_url('**/account/my-dtos#personal-compatibility')
                            page.locator('#personal-compatibility-issues > li').wait_for(state='visible')
                            page.go_back()
                            page.locator('.tw-personal-comparison').get_by_role('link', name='See missing prices').wait_for()
                            restored = helper.draft(page)
                            for key in ('currentProposal', 'protectedAssets', 'valuationMode'):
                                self.assertEqual(restored[key], draft[key])
                            self.assertEqual(fixture.f.document(), saved)
                            self.assertFalse(errors, errors)
                            row = page.evaluate("()=>({viewport:[innerWidth,innerHeight],overflow:document.documentElement.scrollWidth-innerWidth,components:[...document.querySelectorAll('.tw-personal-comparison,.tw-valuation-mode')].map(e=>({width:e.clientWidth,overflow:e.scrollWidth-e.clientWidth}))})")
                            self.assertLessEqual(row['overflow'], 0)
                            self.assertTrue(all(x['overflow'] <= 1 for x in row['components']))
                            row.update(keyboard_focus=True, touch=width < 500, saved_document_unchanged=True,
                                       supported_custom_and_neutral_equivalent=True, dependent_package_withheld=True,
                                       uncontrolled_external_calls=0)
                            measurements.append(row)
                            if output:
                                page.screenshot(path=str(output / f'partial-mixed-package-{width}.png'), full_page=True)
                                (output / f'partial-ui-{width}.json').write_text(json.dumps(row, indent=2))
                            if width == 390:
                                # Prepare the same owned board for a legal two-QB-slot
                                # format and check the recovery flow with its new publication.
                                trade.capital.data['league']['roster_positions'][1] = 'SUPER_FLEX'
                                trade.capital.publish()
                                trade.editor.market.data = deepcopy(trade.editor.data)
                                page.reload()
                                page.locator('.tw-personal-comparison').get_by_role('link', name='See missing prices').click()
                                page.locator('#personal-compatibility-issues > li').wait_for(state='visible')
                                page.get_by_role('button', name='Preview other method').click()
                                dialog.wait_for(state='visible')
                                dialog.get_by_role('button', name='Keep current method').click()
                                self.assertEqual(fixture.f.document(), saved)
                                self.assertFalse(errors, errors)
                        finally:
                            if page:
                                page.close()
                            fixture.doCleanups()
            finally:
                browser.close()
        if output:
            (output / 'browser-summary.json').write_text(json.dumps(measurements, indent=2))

    def test_missing_market_player_keeps_exact_name_and_trade_back(self):
        helper = existing.PersonalTradeBrowserTests()
        output = os.getenv('DTOS_SAVED_IDENTITY_EVIDENCE')
        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            for width, height, flex in ((320, 432, True), (390, 844, False)):
                with self.subTest(width=width, superflex=flex):
                    fixture = controls.PartialTradeHTTPTests('test_supported_package_and_all_workflows_remain_usable_without_repricing')
                    fixture.setUp()
                    page = None
                    try:
                        trade = fixture.f.fixture
                        data = trade.editor.data
                        if flex:
                            data['league']['roster_positions'][1] = 'SUPER_FLEX'
                            trade.capital.publish()
                        fixture.missing()
                        self.assertEqual(trade.editor.post('preferences', asset_id='player:e', preferences={'protect': True}).status_code, 200)
                        saved = fixture.f.document()
                        data['sleeper_ranking_names'] = prepare_ranking_player_names({
                            'b': {'player_id': 'b', 'full_name': 'Known Sleeper Player', 'position': 'QB'}})
                        data['sleeper_ranking_names'] = json.loads(json.dumps(data['sleeper_ranking_names']))
                        apply_relevant_player_filter(data, {'member_ids': [p for p in data['players'] if p != 'b']})
                        trade.editor.market.data = deepcopy(data)
                        trade.editor.market.rows = [row for row in trade.editor.market.rows if row['asset_id'] != 'player:b']
                        with patch.object(canonical_history_store, 'identity_for_provider_id', return_value=None):
                            page, records, errors = helper.page(browser, trade, width, height)
                            helper.choose_package(page)
                            pricing = page.locator('.tw-custom-pricing')
                            pricing.locator('summary').click()
                            link = pricing.get_by_role('link', name='See missing prices')
                            draft = helper.draft(page)
                            link.click()
                            issues = page.locator('#personal-compatibility-issues')
                            issue = issues.locator('li')
                            issue.wait_for()
                            if output:
                                issue.screenshot(path=str(Path(output) / f'known-name-{width}.png'))
                            self.assertEqual(issue.locator('strong').inner_text(), 'Known Sleeper Player')
                            self.assertIn('A compatible current Market price', issue.inner_text())
                            rank = saved['order'].index('player:b') + 1
                            issue.get_by_role('link', name=f'Go to saved rank #{rank}, Known Sleeper Player').click()
                            row = page.locator('[data-asset-id="player:b"]')
                            self.assertTrue(row.evaluate('e=>e===document.activeElement'))
                            self.assertIn(f'{rank}. Known Sleeper Player', row.inner_text())
                            self.assertIn('Absolute Slot', page.locator('#personal-compatibility-method').inner_text())
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth-innerWidth'), 0)
                            page.go_back()
                            page.locator('#trade-valuation-mode').wait_for()
                            restored = helper.draft(page)
                            for key in ('currentProposal', 'protectedAssets', 'valuationMode'):
                                self.assertEqual(restored[key], draft[key])
                            self.assertEqual(fixture.f.document(), saved)
                            self.assertFalse(records, records)
                            self.assertFalse(errors, errors)
                    finally:
                        if page:
                            page.close()
                        fixture.doCleanups()
            browser.close()
