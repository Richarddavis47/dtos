"""Prepared producer -> authenticated HTTP -> actual primary recommendation cards."""
import json
import os
from pathlib import Path
import unittest
from playwright.sync_api import sync_playwright
from tests import test_00_trade_workflow_experience as workflow
from tools.validation.browser_runtime import launch_chromium


class ConditionalSummaryBrowserTests(unittest.TestCase):
    def test_visible_two_sided_conditions_at_four_sizes(self):
        reports = []
        for width, height in ((320, 432), (375, 667), (390, 844), (1280, 900)):
            with self.subTest(width=width):
                reports.append(self._conditional_review_journey(width, height))
        if os.environ.get('DTOS_CONDITIONAL_EVIDENCE'):
            (Path(os.environ['DTOS_CONDITIONAL_EVIDENCE'])/'browser.json').write_text(json.dumps(reports,indent=2))

    def _conditional_review_journey(self, width, height):
        # Reclaim the preceding viewport's fixture and browser before this one.
        helper = workflow.TradeWorkflowExperienceTests()
        try:
            f = helper.fixture()
            with sync_playwright() as pw:
                browser = launch_chromium(pw, headless=True)
                try:
                    page, records, _, errors, _ = helper.page(browser, f, width, height)
                    helper.ready(page)
                    page.select_option('#trade-strategy', 'RETOOL')
                    page.locator('#trade-find').press('Enter')
                    helper.complete(page)
                    self.assertEqual(records[-1]['status'], 200)
                    card = page.locator('.tw-offer').first
                    self.assertGreater(page.locator('.tw-offer').count(), 0)
                    text = card.inner_text()
                    for phrase in ['Your team:', 'Their team:', 'Main cost or risk:', 'needs confirmation']:
                        self.assertIn(phrase, text)
                    self.assertTrue(card.locator('h3').first.is_visible())
                    requests_before = list(records)
                    draft_expression = "Object.fromEntries(Object.entries(sessionStorage).filter(([k])=>k.startsWith('dtos-trade-workspace:')).map(([k,v])=>[k,JSON.parse(v).currentProposal]))"
                    draft_before = page.evaluate(draft_expression)
                    card.get_by_role('button', name='Review trade', exact=True).press('Enter')
                    review = page.locator('.tw-offer-review')
                    self.assertIn('Market fairness and receiving a pick', review.inner_text())
                    disclosure = review.locator('.tw-offer-sources')
                    summary = disclosure.locator('summary').first
                    summary.evaluate('(e)=>e.scrollIntoView({block:"center"})')
                    if width < 500:
                        box = summary.bounding_box()
                        touch = page.context.new_cdp_session(page)
                        touch.send('Emulation.setTouchEmulationEnabled', {'enabled': True})
                        touch.send('Input.dispatchTouchEvent', {'type':'touchStart','touchPoints':[{'x':box['x']+box['width']/2,'y':box['y']+box['height']/2}]})
                        touch.send('Input.dispatchTouchEvent', {'type':'touchEnd','touchPoints':[]})
                    else:
                        summary.press('Enter')
                    self.assertTrue(disclosure.evaluate('e=>e.open'))
                    impact = disclosure.locator('.tw-team-impact-details')
                    impact.locator(':scope > summary').focus()
                    impact.locator(':scope > summary').press('Enter')
                    self.assertTrue(impact.evaluate('e=>e.open'))
                    for phrase in ['Your team:', 'Their team:', 'Market fairness and receiving a pick', 'per week']:
                        self.assertIn(phrase, review.inner_text())
                    self.assertEqual(records, requests_before)
                    self.assertEqual(page.evaluate(draft_expression), draft_before)
                    self.assertFalse(errors, errors)
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth-innerWidth'),0)
                    root = os.environ.get('DTOS_CONDITIONAL_EVIDENCE')
                    if root:
                        Path(root).mkdir(parents=True,exist_ok=True)
                        review.scroll_into_view_if_needed()
                        page.screenshot(path=str(Path(root)/f'conditional-{width}.png'))
                    return dict(width=width,height=height,no_overflow=True,keyboard=True,post_status=records[-1]['status'],primary_summary=text)
                finally:
                    browser.close()
        finally:
            helper.doCleanups()
