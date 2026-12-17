"""Matched Week 15, playoff and roster history regressions for Phase 1."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from routes.api import create_api_router
from services.front_office_brief import first_action, prepared_first_action
from services.offseason_plan import pending_draft_arrival
from services.pick_watchlist import watchlist
from src.core.accounts.store import AccountStore
from src.core.data_platform.pick_quotes import canonical_pick_market
from src.core.intelligence import league_clock
from src.core.intelligence.lineup_review import lineup_format, review_lineup
from src.core.intelligence.pick_context import publish_pick_context
from src.core.intelligence.season_calendar import completed_regular_week, season_calendar
from src.core.team_identity import account_franchise_name
from src.ui.standings import render_standings
from tests.test_pick_watch_and_roster_market import pick_fixture
from tests.test_standings_positioning import prepare


class DraftCapacityTests(TestCase):
    def setUp(self):
        self.data = {
            "league": {"total_rosters": 2},
            "players": {"rookie": {}},
            "teams": [{"roster_id": 1, "players": []}, {"roster_id": 2, "players": []}],
            "roster_observed_ms": 1_771_000_000_001,
        }
        self.draft = {"status": "complete", "progress": True,
                      "picks": [{"roster_id": 1, "player_id": "rookie"}], "latest_pick_ms": 1_771_000_000_000}

    def test_absent_historical_selection_never_carries_forward(self):
        self.assertIsNone(pending_draft_arrival(self.data, 1, self.draft, {}))
        self.data["transactions"] = [{"status": "complete", "type": "trade",
                                      "drops": {"rookie": 1}, "adds": {"rookie": 2},
                                      "status_updated": 1_771_000_000_010}]
        self.assertIsNone(pending_draft_arrival(self.data, 1, self.draft, {}))
        self.data.pop("roster_observed_ms")
        self.assertIsNone(pending_draft_arrival(self.data, 1, self.draft, {}))

    def test_only_verified_later_selection_can_be_pending(self):
        self.draft["latest_pick_ms"] += 2
        self.assertEqual(pending_draft_arrival(self.data, 1, self.draft, {}), 1)
        for role in ("IR", "Taxi", "Bench"):
            self.assertEqual(pending_draft_arrival(self.data, 1, self.draft, {"player:rookie": {"role": role}}), 0)
        self.data["teams"][1]["players"] = [{"id": "rookie", "roster_slot": "Taxi"}]
        self.assertEqual(pending_draft_arrival(self.data, 1, self.draft, {}), 0)
        self.data["teams"][0]["players"] = [{"id": "rookie"}]
        self.assertIsNone(pending_draft_arrival(self.data, 1, self.draft, {}))

    def test_completed_release_or_uncertain_movement_withholds_the_warning(self):
        self.draft["latest_pick_ms"] += 2
        for clock in (None, self.draft["latest_pick_ms"] + 1):
            self.data["transactions"] = [{"type": "waiver", "status": "complete", "drops": {"rookie": 1},
                                          "adds": {"other": 1}, "status_updated": clock}]
            self.assertIsNone(pending_draft_arrival(self.data, 1, self.draft, {}))
        self.data["transactions"][0]["status"] = "failed"
        self.assertEqual(pending_draft_arrival(self.data, 1, self.draft, {}), 1)


class LeagueClockTests(TestCase):
    def setUp(self):
        self.enterContext(patch.object(league_clock, "_observation", None))
        self.league = {"league_id": "saved", "season": "2026", "sport": "nfl", "status": "in_season",
                       "settings": {"leg": 12, "last_scored_leg": 11, "best_ball": 0}}
        self.saved = {"league": self.league, "week": 12, "teams": [{"roster_id": 1}]}
        self.week_15 = {"season": "2026", "season_type": "regular", "week": 15}

    def test_cold_publication_then_late_and_cross_league_responses(self):
        self.assertIsNone(league_clock.saved_week(self.saved))
        league_clock.publish_nfl_clock(self.week_15)
        league_clock.publish_nfl_clock({**self.week_15, "week": 11})
        old = league_clock.saved_week(self.saved)
        self.assertEqual((old.viewed, old.current), (12, 15))
        self.assertIn("Update your league to see Week 15", old.message)
        self.assertIsNone(prepared_first_action(self.saved, 1, {}, None, [
            {"family": "offer", "title": "Outdated action", "reason": "Old", "href": "/", "action": "Review"}
        ]))
        second = deepcopy(self.saved)
        second["league"].update(league_id="separate", status="post_season")
        second["league"]["settings"].update(leg=14, last_scored_leg=14)
        second["week"] = 15
        self.assertIsNone(league_clock.saved_week(second))
        self.assertEqual(league_clock.saved_week(self.saved), old)
        second["league"].update(season="2025", status="complete")
        second["week"] = 11
        self.assertIsNone(league_clock.saved_week(second))

    def test_distinguishes_completed_preseason_and_next_year_from_a_saved_week(self):
        for season_type in ("pre", "off"):
            league_clock.publish_nfl_clock({**self.week_15, "season_type": season_type})
            self.assertIsNone(league_clock.saved_week(self.saved))
        league_clock.publish_nfl_clock({**self.week_15, "season": "2027", "week": 1})
        self.assertIsNone(league_clock.saved_week(self.saved))
        retained = deepcopy(self.saved)
        retained.update(week=15, nfl_state=self.week_15)
        self.assertEqual(league_clock.saved_week(retained).viewed, 12)
        retained["league"]["status"] = "pre_draft"
        self.assertIsNone(league_clock.saved_week(retained))

    def test_mismatched_refresh_form_cannot_refresh_the_new_league(self):
        app = FastAPI()
        sync = AsyncMock()
        app.include_router(create_api_router(ensure_fresh=AsyncMock(), require_data=lambda: self.saved,
                                            sync_sleeper=sync, state={}, league_id="fixture",
                                            league_resolver=lambda: self.league["league_id"]))
        client = TestClient(app)
        self.league["league_id"] = "new"
        rejected = client.post("/sync?refresh_for=saved", follow_redirects=False)
        self.assertEqual(rejected.status_code, 409)
        sync.assert_not_awaited()
        self.assertEqual(client.post("/sync?refresh_for=new", follow_redirects=False).status_code, 303)
        sync.assert_awaited_once_with(force_players=False)


class PlayoffPickTests(TestCase):
    def test_pick_and_standings_share_frozen_cutoff_while_playoff_week_advances(self):
        for first, size in ((3, 4), (3, 6), (3, 8)):
            with self.subTest(first=first, bracket=size):
                data = pick_fixture()
                base = watchlist(data, 1)
                weeks = {week: info["rows"] for week, info in data["season_matchups"]["weeks"].items()
                         if info.get("availability") == "available"}
                data["league"]["status"] = "post_season"
                data["league"]["settings"].update(leg=5, last_scored_leg=4, playoff_week_start=first,
                                                  playoff_teams=size)
                data["week"] = 5
                playoff_rows = deepcopy(weeks["2"])
                playoff_rows[0]["points"] = -10
                weeks.update({"3": playoff_rows, "4": playoff_rows})
                prepare(data, weeks)
                publish_pick_context(data)
                answer = watchlist(data, 1)
                self.assertEqual(len(answer), len(base))
                self.assertEqual(answer[(2027, 1, 1)]["current_owner_id"], 4)
                for key in base:
                    self.assertEqual(answer[key]["previous_tier"], base[key]["previous_tier"])
                    before = canonical_pick_market(base[key], data["market_data"])["normalized_market_price"]
                    after = canonical_pick_market(answer[key], data["market_data"])["normalized_market_price"]
                    self.assertEqual(after, before)
                html = render_standings(data, league_hub=True)
                self.assertIn("Through completed Week 2 of the regular season", html)
                self.assertIn("completed Week 1 to Week 2", html)
                self.assertNotIn("Through completed Week 4", html)

    def test_no_playoffs_and_missing_cutoff(self):
        data = pick_fixture(superflex=False)
        league = data["league"]
        league["settings"].update(playoff_teams=0, playoff_week_start=0, last_scored_leg=15, leg=16)
        self.assertEqual(completed_regular_week(league), 15)
        calendar = season_calendar(league)
        self.assertEqual(calendar["playoff_rounds"], [])
        self.assertEqual(calendar["regular_season_weeks"][-1], 18)
        league["status"] = "post_season"
        league["settings"].pop("playoff_teams")
        self.assertIsNone(completed_regular_week(league))


class FormatTests(TestCase):
    def test_same_roster_and_bye_produce_format_specific_actions(self):
        player = {"id": "bye", "name": "Confirmed Player"}
        team = {"roster_id": 1, "players": [player]}
        byes = [{"week": 13, "state": "covered", "bye_starters": [(0, "bye")], "moves": [(0, "cover", None)]}]
        for setting, expected, title in (
                (0, "manual", "Set your Week 13 lineup"),
                (1, "automatic", "Review Week 13 depth"),
                (None, "unknown", "Review Week 13 depth"),
                (True, "unknown", "Review Week 13 depth")):
            league = {"name": "Best ball in name only", "settings": {"best_ball": setting}}
            self.assertEqual(lineup_format(league), expected)
            self.assertEqual(first_action(team, 12, {}, byes, [], format_=expected)["title"], title)

    def test_automatic_and_unknown_formats_keep_comparison_without_lock_instructions(self):
        lineup = {"optimal": {"available": True, "projected_points": 27}, "projection": 0}
        for setting, language in ((1, "selects your scoring lineup automatically"), (None, "could not be confirmed")):
            data = {"week": 12, "league": {"sport": "nfl", "status": "in_season",
                                           "settings": {"best_ball": setting}}}
            review = review_lineup(data, lineup, {}, {}, week=12, observed_at=None)
            self.assertEqual(review["gain"], 27)
            self.assertFalse(review["actionable"])
            self.assertIn(language, review["reason"])
            self.assertNotIn("Review the lineup in Sleeper", review["reason"])


class FranchiseIdentityTests(TestCase):
    def test_cold_names_require_matching_memberships_and_keep_newer_observations(self):
        with TemporaryDirectory() as db:
            store = AccountStore(Path(db) / "accounts.sqlite")
            a, b = "a", "b"
            for account in (a, b):
                store.create_account(account, "account-" + account, "Owner " + account, "fixture", [])
            league = {"league_id": "known", "season": "2026"}
            second = {"league_id": "other", "season": "2026"}
            for account, owner in ((a, "manager-a"), (b, "manager-b")):
                store.upsert_membership(account, league, owner, 1, None, "active")
                store.upsert_membership(account, second, owner, 1, None, "active")
            teams = [{"roster_id": 1, "owner_id": "manager-a", "verified_franchise_name": "New club", "co_owners": []}]
            store.remember_franchise_names({"league": league, "teams": teams}, "2026-12-17T01:00:00Z")
            teams[0]["verified_franchise_name"] = "Old club"
            store.remember_franchise_names({"league": league, "teams": teams}, "2026-12-16T01:00:00Z")
            member = next(row for row in store.memberships(a) if row.league_id == "known")
            manager = SimpleNamespace(account_id=a, sleeper_username="manager-a", display_name="Manager A")
            cold = SimpleNamespace(resident=lambda _: None)
            self.assertEqual(account_franchise_name(manager, member, cold), "New club")
            self.assertIsNone(account_franchise_name(SimpleNamespace(account_id=b), member, cold))
            self.assertTrue(all(row.franchise_name is None for row in store.memberships(b)))
            self.assertIsNone(next(row for row in store.memberships(a) if row.league_id == "other").franchise_name)
            teams[0]["verified_franchise_name"] = None
            self.assertIsNone(account_franchise_name(manager, member, cold, prepared={"league": league, "teams": teams}))
            self.assertEqual(account_franchise_name(manager, member, cold), "New club")
            teams[0]["owner_id"] = "new-owner"
            self.assertIsNone(account_franchise_name(manager, member, cold, prepared={"league": league, "teams": teams}))


class LeagueAccuracyBrowserTests(TestCase):
    def test_saved_home_refresh_and_week_labels_at_established_widths(self):
        import os
        from urllib.parse import urlsplit
        from playwright.sync_api import sync_playwright
        import dtos_app
        from routes.home import create_home_router
        from tests.test_trade_workspace_batch1 import AuthenticatedTradeBoundaryTests
        from tools.validation.browser_runtime import launch_chromium

        fixture = AuthenticatedTradeBoundaryTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        data = fixture.data
        data.clear()
        data.update(pick_fixture(superflex=False))
        team = data["teams"][0]
        team.update(team_name="A long but verified franchise name visible on small screens", owner_id="fixture-user",
                    co_owners=[], verified_franchise_name="A long but verified franchise name visible on small screens")
        data["league"]["settings"]["best_ball"] = 1
        data["nfl_state"] = dict(season="2026", week=3, season_type="regular")
        state = {"data": data, "last_sync": "2026-10-01T11:00:00Z"}
        self.enterContext(patch.object(league_clock, "_observation", None))
        self.enterContext(patch.object(dtos_app, "account_store", fixture.store))
        league_clock.publish_nfl_clock(dict(season="2026", week=5, season_type="regular"))

        # The saved publication is scoped explicitly here, just as it is by
        # the real runtime middleware after cold or warm league entry.
        def render(title, body):
            with patch.object(dtos_app, "current_league_context",
                              return_value=SimpleNamespace(league_id="league-1", state=state)):
                return dtos_app.page(title, body)

        app = fixture.client.app
        app.include_router(create_home_router(ensure_fresh=AsyncMock(), require_data=lambda: data, page=render))
        sync = AsyncMock()
        app.include_router(create_api_router(ensure_fresh=AsyncMock(), require_data=lambda: data,
                              sync_sleeper=sync, state=state, league_id="league-1"))

        def bridge(route):
            request = route.request
            url = urlsplit(request.url)
            if url.netloc != "fixture":
                return route.fulfill(status=404)
            if url.path.startswith("/static/"):
                local = Path(url.path.lstrip("/"))
                if local.is_file():
                    return route.fulfill(path=str(local))
            response = fixture.client.request(request.method, url.path + ("?" + url.query if url.query else ""),
                                              content=request.post_data_buffer, follow_redirects=False,
                                              headers={"content-type": request.headers.get("content-type", "")})
            route.fulfill(status=response.status_code, body=response.content, headers=dict(response.headers))

        with sync_playwright() as playwright:
            browser = launch_chromium(playwright, headless=True)
            try:
                for width in (320, 375, 390, 430, 1280):
                    with self.subTest(width=width):
                        page = browser.new_page(viewport={"width": width, "height": 740}, has_touch=width < 600)
                        page.route("**/*", bridge)
                        self.assertEqual(page.goto("http://fixture/").status, 200)
                        action = page.locator(".home-first")
                        self.assertIn("You’re viewing Week 3. Update your league to see Week 5.", action.inner_text())
                        self.assertIn("Saved Week 3", page.locator("#home-week-title").inner_text())
                        self.assertEqual(page.locator("#home-opportunities").count(), 0)
                        self.assertNotIn("League data is available", page.locator("main").inner_text())
                        self.assertEqual(page.locator(".home-shortcuts").evaluate("el => getComputedStyle(el).display"), "grid")
                        button = action.get_by_role("button", name="Update league")
                        button.focus()
                        self.assertEqual(button.get_attribute("type"), "submit")
                        self.assertIn("/sync?refresh_for=league-1", action.locator("form").get_attribute("action"))
                        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), width)
                        if output := os.getenv("DTOS_PHASE1_EVIDENCE"):
                            page.screenshot(path=str(Path(output) / f"saved-home-{width}.png"), full_page=True)
                        page.close()
            finally:
                browser.close()
        for state_name, flag, expected in (
                ("syncing", True, "An update is in progress"),
                ("preparation_state", "waiting_for_capacity", "Your update is waiting to start"),
                ("last_error", "network error", "The latest update couldn’t finish")):
            state[state_name] = flag
            self.assertIn(expected, fixture.client.get("/").text)
            del state[state_name]
        data["week"] = 5
        data["league"]["settings"].update(leg=5, last_scored_leg=4)
        self.assertNotIn("data-saved-week", fixture.client.get("/").text)
        sync.assert_not_awaited()
