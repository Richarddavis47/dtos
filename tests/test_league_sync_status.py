"""Status replay through ordinary authenticated product routes and admission."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
from starlette.staticfiles import StaticFiles

from routes.accounts import create_accounts_router
from routes.home import create_home_router
from routes.market import create_market_router
from routes.navigation import create_navigation_router
from routes.settings import create_settings_router
from routes.trades import create_trades_router
from services.league_sync_status import settings_status
from src.core.accounts import AccountService, AccountStore
from src.core.league_runtime import LeagueRuntimeManager
from src.core.projection_intelligence.service import ProjectionService
from src.core.sync_status import SYNC_ATTEMPT_BASELINE, league_update, safe_sync_state
from src.platform.account_context import AccountContextMiddleware
from src.platform.league_context import LeagueContextMiddleware, current_league_context
from tests.test_market_render_cache import _Cache, _Market
from tests.test_trade_intelligence import fixture_data
from tools.validation.browser_runtime import launch_chromium

STAMP = "2026-12-03T16:25:00Z"
SECOND_STAMP = "2026-12-04T15:30:00Z"
DAY_TRADERS = "100"
SECOND_LEAGUE = "200"
NOT_PREPARED = "300"


class StatusCache(_Cache):
    def preparation_status(self, data, state, store, league_id):
        return {"state": "preparing" if league_id == DAY_TRADERS else "ready",
                "updated_at": None if league_id == DAY_TRADERS else STAMP}


class LeagueSyncStatusTests(unittest.TestCase):
    def setUp(self):
        import dtos_app
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.store = AccountStore(folder / "accounts.sqlite3")
        service = AccountService(self.store)
        self.identity, _ = service.create_account("manager", "Manager", "fixture-only secure password")
        self.manager = LeagueRuntimeManager(max_warm=2, hydrator=AsyncMock(side_effect=AssertionError("No hydration on status reads")))
        for league, name, superflex in (
            (DAY_TRADERS, "Day Traders fixture", True), (SECOND_LEAGUE, "One-QB fixture", False),
            (NOT_PREPARED, "Unprepared fixture", False),
        ):
            self.store.upsert_membership(self.identity, {"league_id": league, "name": name, "season": "2026"},
                                         "fixture-user", 1, name + " team", "active")
            if league == NOT_PREPARED:
                continue
            data = fixture_data()
            slots = ["QB", "RB", "WR", "TE", "FLEX"] + (["SUPER_FLEX"] if superflex else [])
            data["league"].update(league_id=league, name=name, season="2026", roster_positions=slots)
            data.update(scoring_settings={"rec": 1 if superflex else 0.5}, league_settings={}, roster_positions=slots, week=2)
            data["teams"][0]["team_name"] = name + " team"
            market = _Market("publication-" + league)
            market.assets = [{
                "asset_id": "player:4984", "display_name": name + " Market asset", "asset_type": "player",
                "position": "QB", "nfl_team": "BUF", "rank": 1, "values": {"market_value": 865},
            }]
            state = {"data": data, "last_sync": STAMP if superflex else SECOND_STAMP, "last_error": None,
                     "preparation_state": "waiting_for_capacity" if superflex else "ready"}
            runtime = self.manager.attach_default(league, state, warm=True)
            runtime.canonical_context = SimpleNamespace(runtime=runtime, league_id=league, state=state, data=data,
                market=StatusCache(market), projection=ProjectionService(folder / f"{league}.sqlite", league_id=league),
                fois_state="ready")
        self.store.activate(self.identity, DAY_TRADERS)
        token, self.csrf = service.new_session(self.identity)
        app = FastAPI()
        app.add_middleware(LeagueContextMiddleware, manager=self.manager, default_league_id=DAY_TRADERS, import_enabled=False)
        app.add_middleware(AccountContextMiddleware, service=service, required=True)
        shared = dict(ensure_fresh=AsyncMock(), require_data=lambda: current_league_context().data, page=dtos_app.page)
        app.include_router(create_accounts_router(service=service, runtime_manager=self.manager))
        app.include_router(create_navigation_router())
        app.include_router(create_home_router(**shared))
        app.include_router(create_trades_router(**shared))
        app.include_router(create_market_router(require_data=shared["require_data"], page=dtos_app.page,
            state={}, league_id=DAY_TRADERS, context_resolver=current_league_context))
        app.include_router(create_settings_router(**shared,
            observe_status=lambda: settings_status(self.manager, DAY_TRADERS, None)))
        app.mount("/static", StaticFiles(directory=Path(__file__).resolve().parents[1] / "static"))
        self.enterContext(patch.object(dtos_app, "account_store", self.store))
        self.enterContext(patch("services.sleeper.sleeper_get", side_effect=AssertionError("Unexpected provider call")))
        self.client = self.enterContext(TestClient(app))
        self.client.cookies.set("dtos_session", token)
        self.fresh = shared["ensure_fresh"]
        self.state = self.manager.resident(DAY_TRADERS).state

    def test_cached_queued_update_keeps_trade_admission_available(self):
        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn("Using your last league update.", home.text)
        self.assertIn("Trade search checks availability when you start.", home.text)
        self.assertNotIn("<b>Sync error:", home.text)
        workspace = self.client.get("/api/trades/workspace").json()
        result = self.client.post("/api/trades/generate", headers={"X-CSRF-Token": self.csrf}, json={
            "workflow": "trade_for", "asset_id": "2-QB-0", "active_roster_id": 1,
            "partner_roster_id": 2, "workspace_context": workspace["workspace_context"],
        })
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(self.state["preparation_state"], "waiting_for_capacity")

    def test_refresh_states_retained_time_and_read_only_cold_settings(self):
        for prepared, syncing, status in (
            ("ready", False, "available"), ("last_valid", False, "saved"),
            ("waiting_for_capacity", False, "queued"), ("waiting_for_capacity", True, "refreshing"),
            ("failed", False, "failed"),
        ):
            with self.subTest(status=status):
                self.state.update(preparation_state=prepared, syncing=syncing, last_error="private error" if prepared != "ready" else None)
                if prepared == "last_valid":
                    self.state["last_error"] = None
                for path in ("/", "/trades", "/market", "/settings?view=sync"):
                    response = self.client.get(path)
                    self.assertEqual(response.status_code, 200)
                    self.assertIn(f'data-league-update="{status}"', response.text)
                    self.assertIn(f'datetime="{STAMP}"', response.text)
                    self.assertNotIn("private error", response.text)
        self.assertIsNone(league_update(self.state, SECOND_LEAGUE).updated_at)
        self.state.update(syncing=True, last_sync=SECOND_STAMP)
        self.state[SYNC_ATTEMPT_BASELINE] = (True, STAMP)
        self.assertEqual(league_update(self.state, DAY_TRADERS).updated_at, STAMP)
        self.assertNotIn(SYNC_ATTEMPT_BASELINE, safe_sync_state(self.state))
        for path in ("/", "/trades", "/market", "/settings?view=sync"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertIn(f'datetime="{STAMP}"', response.text)
            self.assertNotIn(SECOND_STAMP, response.text)
        self.state[SYNC_ATTEMPT_BASELINE] = (False, None)
        self.assertFalse(league_update(self.state, DAY_TRADERS).has_data)
        self.store.activate(self.identity, NOT_PREPARED)
        self.fresh.reset_mock()
        response = self.client.get("/settings?view=sync")
        self.assertEqual(response.status_code, 200)
        self.assertIn('data-league-update="unavailable"', response.text)
        self.assertIn("Unprepared fixture", response.text)
        self.assertNotIn(STAMP, response.text)
        self.assertIsNone(self.manager.resident(NOT_PREPARED))
        self.fresh.assert_not_awaited()

    def test_phone_status_back_and_league_switch(self):
        folder = os.environ.get("DTOS_SYNC_STATUS_EVIDENCE")
        with sync_playwright() as playwright:
            browser = launch_chromium(playwright, headless=True)
            try:
                for width in (320, 390):
                    self.store.activate(self.identity, DAY_TRADERS)
                    page = browser.new_page(viewport={"width": width, "height": 844})
                    writes = []

                    def transport(route):
                        req = route.request
                        url = urlsplit(req.url)
                        if url.netloc != "testserver":
                            return route.fulfill(status=404)
                        if req.method != "GET":
                            writes.append(url.path)
                        response = self.client.request(req.method, req.url, content=req.post_data,
                            headers={key: value for key, value in req.headers.items() if key != "cookie"})
                        route.fulfill(status=response.status_code, body=response.content,
                                      content_type=response.headers.get("content-type", "text/html"))

                    page.route("**/*", transport)
                    page.goto("http://testserver/")
                    for league, name, status in (
                        (DAY_TRADERS, "Day Traders fixture", "queued"),
                        (SECOND_LEAGUE, "One-QB fixture", "available"),
                    ):
                        if league == SECOND_LEAGUE:
                            page.locator(".account-context > summary").click()
                            page.get_by_role("button", name=name, exact=True).click()
                            page.get_by_role("group", name=f"League update for {name}").wait_for()
                        for label, path in (("home", "/"), ("trade", "/trades"), ("market", "/market")):
                            page.goto(f"http://testserver{path}")
                            if label == "trade":
                                details = page.get_by_text("League data and freshness", exact=True)
                                self.assertFalse(details.evaluate("element => element.parentElement.open"))
                                details.click()
                            summary = page.get_by_role("group", name=f"League update for {name}")
                            self.assertEqual(summary.get_attribute("data-league-update"), status)
                            self.assertEqual(summary.locator("time").get_attribute("datetime"),
                                             STAMP if league == DAY_TRADERS else SECOND_STAMP)
                            self.assertIn("Trade search checks availability when you start.", summary.inner_text())
                            summary.scroll_into_view_if_needed()
                            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                            if folder:
                                page.screenshot(path=f"{folder}/{label}-{league}-{width}.png")
                            if label == "home":
                                summary.get_by_role("link", name="Review Sync Status").click()
                                observed = page.locator("#sync-status")
                                self.assertTrue(observed.evaluate("element => element.open"))
                                self.assertIn(name, observed.inner_text())
                                self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                                self.assertIn("being prepared" if league == DAY_TRADERS else "Market prices are available", observed.inner_text())
                                if folder:
                                    page.screenshot(path=f"{folder}/settings-{league}-{width}.png")
                                page.get_by_role("link", name="Go back to Home").click()
                                page.wait_for_url("http://testserver/")
                                summary.wait_for()
                        page.goto("http://testserver/")
                    self.assertEqual(writes, [f"/account/leagues/{SECOND_LEAGUE}/activate"])
                    page.close()
            finally:
                browser.close()
