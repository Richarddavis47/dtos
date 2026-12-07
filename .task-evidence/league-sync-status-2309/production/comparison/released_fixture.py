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
from src.core.accounts import AccountService, AccountStore
from src.core.league_runtime import LeagueRuntimeManager
from src.core.projection_intelligence.service import ProjectionService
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
        app.include_router(create_settings_router(**shared))
        app.mount("/static", StaticFiles(directory=Path('/app/static')))
        self.enterContext(patch.object(dtos_app, "account_store", self.store))
        self.enterContext(patch("services.sleeper.sleeper_get", side_effect=AssertionError("Unexpected provider call")))
        self.client = self.enterContext(TestClient(app))
        self.client.cookies.set("dtos_session", token)
        self.fresh = shared["ensure_fresh"]
        self.state = self.manager.resident(DAY_TRADERS).state

