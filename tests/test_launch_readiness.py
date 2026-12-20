"""Customer checks for long selections and narrow screens using a disposable league."""

import unittest

from tests import test_roster_space_planner as space


class LaunchReadinessTests(unittest.TestCase):
    def test_complete_choices_before_submit_and_both_departures_after_back(self):
        from playwright.sync_api import sync_playwright
        from tools.validation.browser_runtime import launch_chromium

        case = space.PrivateRosterSpaceTests()
        self.addCleanup(case.doCleanups)
        case.setUp()
        data = case.data
        data['league']['roster_positions'] = data['league']['roster_positions'][:22]
        data['league'].update(season=2026, status='in_season')
        team = data['teams'][0]
        team['players'].pop()
        team['players'][0]['name'] = 'First Outgoing Quarterback'
        first = dict(year=2027, round=1, original_roster_id=2,
                     original_team='Visitors with a long franchise name', current_owner_id=1)
        team['picks_owned'] = data['pick_ledger'] = [first, dict(first, year=2029)]
        browser = launch_chromium(self.enterContext(sync_playwright()), headless=True)
        self.addCleanup(browser.close)
        page, requests, _, _, errors = case.helper.page(browser, case.fixture, 320, 432)
        page.goto(case.helper.origin + space.planner.PATH)
        self.assertIn('Active players 22 of 22', page.locator('.roster-space').inner_text())
        page.get_by_text('Model a trade for space').click()
        form = page.locator('form.space-form').last
        send = form.locator('select[name=give]')
        send.first.select_option('2029-R1-2')
        self.assertIn('2029', form.locator('output').first.inner_text(timeout=2000))
        send.first.select_option('a')
        send.last.select_option('b')
        form.locator('select[name=get]').select_option('c')
        for selection in form.locator('select[name=give],select[name=get]').all():
            # Native WebKit can widen the page for a closed, single-line select.
            self.assertEqual(selection.evaluate('el => getComputedStyle(el).whiteSpace'), 'normal')
            summary = form.locator('#' + selection.get_attribute('aria-describedby'))
            self.assertTrue(summary.is_visible())
            self.assertEqual(summary.inner_text(), selection.locator(':checked').inner_text())
            self.assertTrue(summary.evaluate('el => el.scrollWidth <= el.clientWidth'))
        submit = form.locator('button')
        submit.press('Enter')
        preview = page.locator('#roster-preview')
        for expected in ('21 of 22', 'First Outgoing Quarterback', 'Long Fixture Quarterback Surname'):
            self.assertIn(expected, preview.inner_text())
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), 320)
        page.reload()
        page.go_back()
        page.go_forward()
        self.assertIn('21 of 22', preview.inner_text())
        self.assertFalse(errors)
        self.assertFalse([r for r in requests if r[0] == 'POST'])

    def test_missing_scoring_context_has_customer_explanation(self):
        from src.ui.player_dossier_text import evidence_text

        explanation = evidence_text('Canonical production has not been prepared for this context.')
        self.assertNotIn('Canonical', explanation)
        self.assertIn('scoring', explanation)
