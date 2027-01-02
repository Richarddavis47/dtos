"""Authenticated My Team navigation with prepared depth evidence at phone widths."""
from contextlib import closing
from pathlib import Path
import os
import unittest
from urllib.parse import urlsplit

from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from tests.test_my_team_league_depth import authenticated_depth
from tools.validation.browser_runtime import launch_chromium


class MyTeamLeagueDepthBrowserTests(unittest.TestCase):
    def check_league(self, fixture, browser, name, depth, widths):
        import dtos_app

        with closing(TestClient(dtos_app.app)) as static:
            page = browser.new_page(has_touch=True)
            requests = []
            failures = []

            def transport(route):
                url = urlsplit(route.request.url)
                if url.hostname != 'dtos.test':
                    route.fulfill(status=200, body='')
                    return
                path = url.path + (f'?{url.query}' if url.query else '')
                requests.append((route.request.method, url.path))
                response = (static if url.path.startswith('/static/') else fixture.client).get(path)
                route.fulfill(status=response.status_code, headers=dict(response.headers), body=response.content)

            page.route('**/*', transport)
            page.on('pageerror', lambda error: failures.append(str(error)))
            page.set_default_timeout(9000)
            try:
                for width, height in widths:
                    with self.subTest(format=name, width=width):
                        page.set_viewport_size(dict(width=width, height=height))
                        response = page.goto('https://dtos.test/teams/1')
                        self.assertEqual(response.status, 200)
                        page.locator('#full-roster .thq-player').first.wait_for(state='visible')
                        # A WR on BUF used to be found by joining the two fields into WRBUF.
                        field = page.locator('.club-search input')
                        all_rows = page.locator('#full-roster .thq-player')
                        total = all_rows.count()
                        expected = page.locator('#full-roster .ds-position[data-position="RB"]').count()
                        self.assertGreater(expected, 0)
                        field.fill(' rb ')
                        self.assertEqual(page.locator('#full-roster .thq-player:visible').count(), expected)
                        self.assertEqual(page.locator('#full-roster .thq-player:visible [data-position="RB"]').count(), expected)
                        field.fill('')
                        self.assertEqual(page.locator('#full-roster .thq-player:visible').count(), total)
                        tabs = page.get_by_role('navigation', name='My Team sections')
                        tabs.get_by_role('link', name='Lineup').tap()
                        label = 'Sleeper Starting Slots' if name == 'Dynasty Best Ball' else 'Submitted Starting Lineup'
                        self.assertIn(label, page.locator('#my-team-submitted').inner_text())
                        panel = page.locator('#positional-depth')
                        details = panel.get_by_text('How much cover does this league have?')
                        if depth == 'missing':
                            self.assertEqual(details.count(), 0)
                            self.assertIn('comparable projections for every team', panel.text_content())
                        else:
                            # DOM open is necessary because the other tab contains this disclosure.
                            details.locator('xpath=..').evaluate('e => e.open = true')
                            self.assertIn('0 backups across 0 of 2 teams' if depth == 'empty' else 'backups across', panel.text_content())
                            if name == 'Granite Gridiron':
                                self.assertIn('K · 2 starting', panel.text_content())
                                self.assertIn('DEF · 2 starting', panel.text_content())
                        picks = tabs.get_by_role('link', name='Picks')
                        picks.press('Enter')
                        self.assertTrue(page.locator('#draft-capital').is_visible())
                        page.reload()
                        self.assertEqual(tabs.locator('[aria-current]').inner_text(), 'Picks')
                        tabs.get_by_role('link', name='Roster').tap()
                        optional = os.environ.get('DTOS_DEPTH_SCREENSHOTS')
                        if optional:
                            page.screenshot(path=Path(optional, f'{name.lower().replace(" ", "-")}-{width}.png'))
                        page.get_by_role('link', name='Plan roster space').first.tap()
                        page.locator('.roster-space').wait_for()
                        page.go_back()
                        page.locator('#full-roster .thq-player').first.wait_for(state='visible')
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                self.assertEqual(failures, [])
                self.assertFalse(any(method != 'GET' or path in ('/api/trades/evaluate', '/api/trades/generate')
                                     for method, path in requests), requests)
            finally:
                page.context.close()

    def test_my_team_and_roster_planner_across_supported_formats(self):
        widths = [(320, 432), (375, 667), (390, 844), (430, 932), (1280, 900)]
        for name, depth in [('Day Traders', 'empty'), ('Arkham Asylum', 'missing'),
                            ('Granite Gridiron', 'complete'), ('Dynasty Best Ball', 'complete')]:
            fixture, profile = authenticated_depth(self, empty_reserve=depth == 'empty', format_name=name)
            if depth == 'missing':
                profile['teams']['2']['weekly'].pop(8)
            with sync_playwright() as playwright:
                browser = launch_chromium(playwright, headless=True)
                try:
                    self.check_league(fixture, browser, name, depth, widths)
                finally:
                    browser.close()
