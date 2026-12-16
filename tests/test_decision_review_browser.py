"""Decision History and completed Trade journeys through disposable HTTP."""

import os
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from routes import historical_assets
from routes.front_offices import create_front_offices_router
from routes.navigation import create_navigation_router
from tests import test_personal_trade_browser as browser_harness
from tests.test_decision_history_continuity import HistoricalContinuityFixture
from tools.validation.browser_runtime import launch_chromium


class DecisionReviewBrowserTests(TestCase):
    def test_history_filters_keyboard_touch_expansion_and_trade_return(self):
        import dtos_app

        create_assets = historical_assets.create_historical_assets_router

        def with_navigation(**kwargs):
            return create_assets(**(kwargs | {"page": dtos_app.page}))

        with patch.object(historical_assets, "create_historical_assets_router", with_navigation):
            fixture = HistoricalContinuityFixture()
        self.addCleanup(fixture.close)
        fixture.stack.enter_context(patch.object(browser_harness, "DESIGN_SYSTEM_CSS", dtos_app.CSS))
        fixture.stack.enter_context(patch.object(dtos_app, "account_store", fixture.editor.store))
        fixture.stack.enter_context(patch("src.core.history_context.canonical_history_store", fixture.history))

        async def external_preparation():
            raise AssertionError("Decision History must not initiate preparation")

        fixture.editor.app.include_router(create_navigation_router())
        fixture.editor.app.include_router(create_front_offices_router(
            ensure_fresh=external_preparation, require_data=lambda: fixture.data,
            page=dtos_app.page))
        url = "http://testserver/front-offices/decisions?history_league=league-1&roster=1&seasons=2026,2025&kind=trade"
        self.assertEqual(fixture.client.get("/front-offices/decisions?history_league=unrelated").status_code, 404)
        self.assertEqual(fixture.client.get("/front-offices/decisions?roster=25").status_code, 409)
        self.assertEqual(fixture.client.get("/static/css/franchise-planning.css").status_code, 200)
        helper = browser_harness.PersonalTradeBrowserTests()
        output = os.environ.get("DTOS_DECISION_REVIEW_EVIDENCE")
        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                for width, height in ((320, 760), (390, 844), (430, 860), (1280, 900)):
                    with self.subTest(width=width):
                        page, _, errors = helper.page(browser, fixture, width, height)
                        page.goto(url)
                        self.assertIn("Decision History", page.locator("body").inner_text())
                        self.assertEqual(page.locator(".decision-card").count(), 6)
                        page.get_by_text("See history coverage").press("Enter")
                        self.assertTrue(page.get_by_text("2025 · ", exact=False).first.is_visible())
                        self._capture(page, output, "decisions", width)
                        link = page.get_by_role("link", name="Review how this trade turned out").first
                        link.focus()
                        self.assertGreaterEqual(link.bounding_box()["height"], 44)
                        link.press("Enter")
                        trade = page.locator("#trade-outcome")
                        trade.get_by_role("heading", name="How this trade turned out").wait_for()
                        back = page.locator("#dtos-back")
                        self.assertIn("seasons=2026%2C2025", back.get_attribute("href"))
                        self.assertIn("roster=1", back.get_attribute("href"))
                        self.assertIn("history_league=league-1", back.get_attribute("href"))
                        self.assertIn("Fictional Harbor", trade.inner_text())
                        self.assertIn("Fictional Summit", trade.inner_text())
                        summary = trade.locator("summary").first
                        summary.scroll_into_view_if_needed()
                        touch = page.context.new_cdp_session(page)
                        touch.send("Emulation.setTouchEmulationEnabled", {"enabled": True})
                        box = summary.bounding_box()
                        touch.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [
                            {"x": box["x"] + box["width"] / 2, "y": box["y"] + box["height"] / 2}]})
                        touch.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
                        self.assertTrue(summary.evaluate("(e) => e.parentElement.open"))
                        self._capture(page, output, "trade-outcome", width)
                        trade.get_by_role("link", name="What if you kept them?", exact=False).click()
                        self.assertIn("next completed regular-season week", trade.inner_text())
                        self.assertIn("outcome=1", back.get_attribute("href"))
                        back.click()
                        page.wait_for_function("location.hash === '#trade-outcome' && !new URL(location).searchParams.has('keep')")
                        page.wait_for_function("document.querySelector('#trade-outcome details').open")
                        back.click()
                        page.wait_for_url("**/front-offices/decisions?*")
                        self.assertEqual(page.locator(".decision-card").count(), 6)
                        self.assertTrue(page.get_by_text("2025 · ", exact=False).first.is_visible())
                        self.assertEqual(page.get_by_role("combobox", name="Decision type", exact=True).input_value(), "trade")
                        page.get_by_role("combobox", name="Decision type", exact=True).select_option("lineup")
                        page.get_by_role("button", name="Show decisions").click()
                        self.assertIn("Choose a single season", page.locator(".decision-history").inner_text())
                        page.get_by_role("combobox", name="Season", exact=True).select_option("2025")
                        page.get_by_role("button", name="Show decisions").click()
                        self.assertIn("season=2025", page.get_by_role("link", name="See franchise history").get_attribute("href"))
                        self.assertIn("No completed weeks with team scores", page.locator(".decision-history").inner_text())
                        self.assertFalse(errors, errors)
                        page.close()
            finally:
                browser.close()

    @staticmethod
    def _capture(page, output, name, width):
        if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
            raise AssertionError(f"{width}px horizontal overflow on {name}")
        if output:
            root = Path(output)
            root.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(root / f"{name}-{width}.png"), full_page=True)
