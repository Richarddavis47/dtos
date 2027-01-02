"""Actual authenticated routes/APIs and current page chrome; canonical fixture sources only.

Run this normal-capacity journey before accumulated full-suite fixture state.
The browser, driver, and application still share the enforced 2 GiB container;
actual admission and every workflow assertion remain active. Dedicated pressure,
cancellation, and timeout controls run separately in the same mandatory suite.

Responsive Chromium, not physical Safari. Discovery/evaluation/balance engines
execute without mocking recommendations. External provider access is forbidden.
"""

import gc
from contextlib import ExitStack, contextmanager
import json
import os
import unittest
from pathlib import Path
from time import perf_counter
from urllib.parse import urlsplit
from unittest.mock import AsyncMock, patch

from playwright.sync_api import sync_playwright
from routes.trades import create_trades_router
from tests import test_trade_workspace_batch1 as boundary
from tests import test_trade_discovery_repair as discovery
from tools.validation.browser_runtime import launch_chromium


@contextmanager
def independent_journey():
    """Dispose every source/account/browser owned by one viewport."""
    import dtos_app
    from src.platform.memory_reclamation import release_unused_allocator_pages

    try:
        with ExitStack() as scope:
            source = discovery.DiscoveryRepairTests()
            source.setUp()
            scope.callback(source.doCleanups)
            auth = boundary.AuthenticatedTradeBoundaryTests()
            auth.setUp()
            scope.callback(auth.doCleanups)
            scope.callback(auth.client.close)
            auth.data = source.data
            auth.client.app.router.routes.clear()
            auth.client.app.include_router(create_trades_router(
                ensure_fresh=AsyncMock(), require_data=lambda: auth.data,
                page=dtos_app.page))
            scope.enter_context(patch.object(dtos_app, "account_store", auth.store))
            scope.enter_context(patch("src.core.projection_intelligence.projection_service", source.fixture.reader))
            engine = scope.enter_context(sync_playwright())
            browser = launch_chromium(engine, headless=True)
            scope.callback(browser.close)
            yield auth, browser
    finally:
        gc.collect()
        release_unused_allocator_pages()


class SimpleTradeJourneyBrowserTests(unittest.TestCase):
    def test_actual_build_shop_trade_for_recommended_journeys(self):
        from src.platform.memory_reclamation import release_unused_allocator_pages

        records = []
        for width, height in ((320, 483), (320, 568), (375, 483), (375, 667),
                              (390, 483), (390, 844), (1280, 900)):
            gc.collect()
            release_unused_allocator_pages()
            with self.subTest(width=width, height=height):
                records.append(self.viewport_journey(width, height))
        if os.environ.get("DTOS_TRADE_JOURNEY_EVIDENCE"):
            Path(os.environ["DTOS_TRADE_JOURNEY_EVIDENCE"]).write_text(
                json.dumps(records, indent=2))

    def viewport_journey(self, width, height):
        from src.platform.memory_reclamation import release_unused_allocator_pages
        from src.platform.trade_execution import assess_memory, observe_memory

        records = []
        with independent_journey() as (auth, browser):
            capacity = assess_memory(observe_memory())
            print('DTOS_NORMAL_TRADE_VIEWPORT ' + json.dumps(
                {'width': width, 'height': height, 'admission': capacity}), flush=True)
            self.assertTrue(capacity['admitted'],
                f'Normal-execution viewport lacks measured capacity: {capacity}')
            page = browser.new_page(
                viewport={"width": width, "height": height}
            )
            page.set_default_timeout(10000)
            page.add_init_script(
                'window.__tradeAuditScrolls={page:0,regions:0}; document.addEventListener("scroll",e=>{window.__tradeAuditScrolls[e.target===document?"page":"regions"]++},true)'
            )
            requests = []
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))

            def transport(route):
                r = route.request
                u = urlsplit(r.url)
                if u.netloc != "dtos.test":
                    return route.abort()
                if u.path.startswith('/api/trades/'):
                    # The in-process HTTP/browser bridge owns prior response
                    # cycles. Release those before measuring real admission;
                    # never mock telemetry or suppress a capacity rejection.
                    gc.collect()
                    release_unused_allocator_pages()
                if u.path.startswith("/api/trades/") and r.method == "POST":
                    requests.append((u.path, r.post_data_json))
                response = auth.client.request(
                    r.method,
                    u.path + ("?" + u.query if u.query else ""),
                    content=r.post_data,
                    headers={
                        k: v
                        for k, v in r.headers.items()
                        if k in ("content-type", "x-csrf-token")
                    },
                )
                route.fulfill(
                    status=response.status_code,
                    content_type=response.headers.get(
                        "content-type", "text/html"
                    ),
                    body=response.content,
                )

            page.route("**/*", transport)

            def click(selector):
                locator = page.locator(selector)
                locator.scroll_into_view_if_needed()
                hit = locator.evaluate(
                    "e=>{const r=e.getBoundingClientRect();return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}"
                )
                self.assertTrue(hit, selector)
                locator.click()

            def done():
                page.wait_for_function(
                    '!document.querySelector("#trade-run").disabled'
                )

            start = perf_counter()
            page.goto("https://dtos.test/trades")
            primary = page.get_by_role("navigation", name="Primary Trade purpose")
            self.assertEqual(primary.locator("a").count(), 2)
            secondary = page.get_by_role("navigation", name="Target an asset or continue planning")
            self.assertEqual(secondary.get_by_role("link").count(), 4)
            self.assertEqual(
                secondary.get_by_role("link").evaluate_all("links=>links.map(a=>a.pathname)"),
                ["/trades/trade-for", "/trades/shop", "/front-offices/shortlist", "/front-offices/scenarios"],
            )
            recommended = page.locator('a[href^="/trades/recommended"]')
            self.assertEqual(recommended.count(), 1)
            self.assertTrue(recommended.is_visible())
            self.assertEqual(requests, [])
            build_link = page.get_by_role(
                "link", name="Build a Trade", exact=False
            ).first
            build_link.focus()
            build_link.press("Enter")
            page.select_option("#trade-partner", "2")
            readiness = perf_counter() - start
            click('#trade-sent-board button[data-asset-id="1qb"]')
            self.assertIn(
                "You send:", page.locator("#trade-balance").inner_text()
            )
            if width < 760:
                click("[data-side=received]")
            start = perf_counter()
            click('#trade-received-board button[data-asset-id="2w"]')
            edit = perf_counter() - start
            self.assertTrue(
                page.locator("#calculator-verdict").is_visible()
            )
            self.assertIn(
                "you receive more",
                page.locator("#calculator-verdict").inner_text(),
            )
            self.assertEqual(requests, [])
            market_before_pick = page.locator("#trade-balance").inner_text()
            if width < 760:
                click("[data-side=sent]")
            pick = '#trade-sent-board button[data-asset-id="2028-R1-21"]'
            click(pick)
            selected_pick = page.locator("#calculator-sent").inner_text()
            self.assertIn("2028", selected_pick)
            self.assertIn("Round 1", selected_pick)
            self.assertEqual(page.locator('#calculator-sent .tw-calculator-identity').last.get_by_text(
                'Via origin unverified', exact=False
            ).count(), 1)
            self.assertNotEqual(
                page.locator("#trade-balance").inner_text(),
                market_before_pick,
            )
            click(pick)
            self.assertEqual(
                page.locator("#trade-balance").inner_text(),
                market_before_pick,
            )
            self.assertEqual(requests, [])
            self.assertIn(
                "Not an acceptance probability",
                page.locator(".tw-market-bar").get_attribute("aria-label"),
            )
            self.assertEqual(
                page.get_by_role(
                    "button", name="Evaluate Trade", exact=True
                ).count(),
                1,
            )
            if os.environ.get("DTOS_TRADE_JOURNEY_EVIDENCE"):
                page.screenshot(
                    path=str(
                        Path(
                            os.environ["DTOS_TRADE_JOURNEY_EVIDENCE"]
                        ).parent
                        / f"build-after-{width}-{height}.png"
                    ),
                    full_page=True,
                )
            market = page.locator("#trade-balance").inner_text()
            page.select_option("#trade-strategy", "REBUILD")
            self.assertEqual(
                page.locator("#trade-balance").inner_text(), market
            )
            page.select_option("#trade-strategy", "RETOOL")
            start = perf_counter()
            click("#trade-run")
            page.locator("#trade-result .dtos-explanation").wait_for()
            done()
            evaluate = perf_counter() - start
            verdict = page.locator(
                "#trade-result .dtos-explanation > p"
            ).first.bounding_box()
            nav = page.locator(".manager-nav").bounding_box()
            self.assertGreaterEqual(verdict["y"], 0)
            self.assertLessEqual(
                verdict["y"] + verdict["height"],
                nav["y"] if width < 760 else height,
            )
            self.assertEqual(
                page.locator("#trade-balancing").evaluate(
                    "e=>e.previousElementSibling.id"
                ),
                "trade-result",
            )
            start = perf_counter()
            click("#trade-balance-offer")
            page.get_by_role(
                "button", name="Review trade", exact=True
            ).first.wait_for()
            done()
            balance = perf_counter() - start
            original = page.evaluate(
                'async () => JSON.parse(sessionStorage.getItem((await fetch("/api/trades/workspace").then(r=>r.json()).then(w=>"dtos-trade-workspace:" + w.workspace_context.binding)))).currentProposal'
            )
            start = perf_counter()
            page.get_by_role(
                "button", name="Review trade", exact=True
            ).first.click()
            preview_time = perf_counter() - start
            self.assertEqual(
                page.evaluate(
                    'async () => JSON.parse(sessionStorage.getItem((await fetch("/api/trades/workspace").then(r=>r.json()).then(w=>"dtos-trade-workspace:" + w.workspace_context.binding)))).currentProposal'
                ),
                original,
            )
            click('#trade-result button:text-is("Back to offers")')
            page.get_by_role(
                "button", name="Review trade", exact=True
            ).first.click()
            start = perf_counter()
            click('#trade-result button:text-is("Use this offer in my draft")')
            adoption_time = perf_counter() - start
            adopted = page.evaluate(
                'async () => JSON.parse(sessionStorage.getItem((await fetch("/api/trades/workspace").then(r=>r.json()).then(w=>"dtos-trade-workspace:" + w.workspace_context.binding)))).currentProposal'
            )
            self.assertNotEqual(adopted, original)
            build_scrolls = page.evaluate("window.__tradeAuditScrolls")
            page.reload()
            page.locator("#calculator-verdict").wait_for()
            self.assertEqual(
                page.evaluate(
                    'async () => JSON.parse(sessionStorage.getItem((await fetch("/api/trades/workspace").then(r=>r.json()).then(w=>"dtos-trade-workspace:" + w.workspace_context.binding)))).currentProposal'
                ),
                adopted,
            )
            # Target shortcuts prepare an editable search without running it.
            n = len(requests)
            start = perf_counter()
            page.goto("https://dtos.test/trades/shop?asset_id=1q")
            page.locator("#trade-target:not([hidden])").wait_for()
            self.assertEqual(len(requests), n)
            click("#trade-find")
            page.locator(".tw-offer").first.wait_for()
            shop_time = perf_counter() - start
            self.assertEqual(len(requests), n + 1)
            self.assertEqual(requests[-1][1]["partner_roster_id"], 0)
            self.assertEqual(
                requests[-1][1]["shop_preference"], "best_overall"
            )
            self.assertEqual(requests[-1][1]["asset_id"], "1q")
            page.locator("#shop-refinements > summary").click()
            start = perf_counter()
            page.select_option("#shop-preference", "draft_capital")
            self.assertEqual(len(requests), n + 1)
            click("#trade-find")
            page.wait_for_function(
                '!document.querySelector("#shop-preference").disabled'
            )
            refine_time = perf_counter() - start
            self.assertEqual(
                requests[-1][1]["shop_preference"], "draft_capital"
            )
            self.assertEqual(requests[-1][1]["asset_id"], "1q")
            n = len(requests)
            page.goto("https://dtos.test/trades/shop?asset_id=2028-R1-21")
            page.wait_for_function(
                '!document.querySelector("#trade-find").disabled'
            )
            self.assertEqual(len(requests), n)
            click("#trade-find")
            page.wait_for_function('!document.querySelector("#trade-find").disabled')
            self.assertEqual(len(requests), n + 1)
            self.assertEqual(requests[-1][1]["asset_id"], "2028-R1-21")
            self.assertEqual(requests[-1][1]["partner_roster_id"], 0)
            self.assertIn(
                "2028", page.locator("#trade-sent-chips").inner_text()
            )
            n = len(requests)
            start = perf_counter()
            page.goto("https://dtos.test/trades/trade-for?asset_id=2w")
            page.locator("#trade-target:not([hidden])").wait_for()
            self.assertEqual(len(requests), n)
            click("#trade-find")
            page.locator(".tw-offer").first.wait_for()
            trade_for_time = perf_counter() - start
            self.assertEqual(len(requests), n + 1)
            self.assertEqual(requests[-1][1]["partner_roster_id"], 2)
            self.assertEqual(requests[-1][1]["assets_received"], ["2w"])
            if (width, height) == (390, 844):
                # Actual engine exploration, not a patched label:
                # preserve structured evidence across the process's
                # real authenticated route transport and reload.
                costly = page.locator('.tw-offer').filter(has_text='Exploratory only').first
                costly.get_by_role('button', name='Review trade', exact=False).click()
                context_before = page.evaluate('async () => JSON.parse(sessionStorage.getItem((await fetch("/api/trades/workspace").then(r=>r.json()).then(w=>"dtos-trade-workspace:" + w.workspace_context.binding)))).previewProposal.preview_context')
                self.assertEqual(context_before['evaluation']['recommendation'], 'NOT WORTH IT')
                page.reload()
                page.get_by_role('button', name='Use this offer in my draft', exact=True).wait_for()
                result = page.locator('#trade-result')
                self.assertIn('Exploratory only', result.inner_text())
                detail = result.get_by_text('Full trade reasoning', exact=True)
                self.assertTrue(result.get_by_role('heading', name='What would change this?').is_visible())
                cost = context_before['evaluation']['major_drawback'].replace(
                    'Useful legal-replacement production falls', 'Useful projected points from eligible backups fall')
                self.assertIsNone(detail.locator('..').get_attribute('open'))
                detail.press('Enter')
                self.assertIn(cost, result.inner_text())
                click('#trade-result button:text-is("Use this offer in my draft")')
                self.assertIn('NOT WORTH IT', result.inner_text())
                self.assertIsNone(detail.locator('..').get_attribute('open'))
                detail.press('Enter')
                self.assertIn(cost, result.inner_text())
                self.assertIn('not revalidated', page.locator('#trade-result').inner_text().lower())
            page.goto("https://dtos.test/trades/recommended")
            start = perf_counter()
            click("#trade-find")
            page.locator(".tw-offer").first.wait_for()
            page.wait_for_function(
                '!document.querySelector("#trade-find").disabled'
            )
            recommended_time = perf_counter() - start
            self.assertIn(
                "Trade options ready",
                page.locator("#recommendation-status").inner_text(),
            )
            self.assertIn('Qualified recommendations', page.locator('#trade-result').inner_text())
            first = page.locator(
                "#trade-result .tw-offer > p"
            ).all_text_contents()
            start = perf_counter()
            click("#recommendation-refresh")
            page.wait_for_function(
                '!document.querySelector("#trade-find").disabled'
            )
            next_time = perf_counter() - start
            self.assertTrue(
                requests[-1][1]["excluded_recommendation_families"]
            )
            self.assertNotEqual(
                first,
                page.locator(
                    "#trade-result .tw-offer > p"
                ).all_text_contents(),
            )
            page.set_viewport_size({"width": width, "height": height + 100})
            self.assertLessEqual(
                page.evaluate("document.documentElement.scrollWidth"),
                width + 1,
            )
            self.assertEqual(errors, [])
            records.append(
                {
                    "width": width,
                    "height": height,
                    "initial_memory_admission": capacity,
                    "readiness_seconds": readiness,
                    "edit_seconds": edit,
                    "evaluation_seconds": evaluate,
                    "balance_seconds": balance,
                    "preview_seconds": preview_time,
                    "adoption_seconds": adoption_time,
                    "shop_route_to_first_offer_seconds": shop_time,
                    "shop_refinement_seconds": refine_time,
                    "trade_for_route_to_first_offer_seconds": trade_for_time,
                    "recommended_seconds": recommended_time,
                    "next_five_seconds": next_time,
                    "build_logical_actions": 13 if width < 760 else 12,
                    "action_count_scope": "Core opening through adopt/reload; excludes diagnostic strategy and pick edits.",
                    "automated_build_scroll_events": build_scrolls,
                    "scroll_count_scope": "Includes diagnostic edits and automatic focus/scroll events; not human touch gestures.",
                    "pointer_checks": True,
                }
            )
            evidence = os.environ.get("DTOS_TRADE_JOURNEY_EVIDENCE")
            if evidence:
                page.screenshot(
                    path=str(
                        Path(evidence).parent
                        / f"journey-after-{width}-{height}.png"
                    ),
                    full_page=True,
                )
            page.close()
            gc.collect()
            release_unused_allocator_pages()
        return records[0]
