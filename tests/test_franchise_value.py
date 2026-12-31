"""Exact endpoint arithmetic and isolated publication tests. No live accounts."""

from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import os

from services import (
    value_archive as store,
    franchise_value as fv,
    value_movement as move,
)
from src.core.history_context.metadata import MinimalMetadataStore
from tests import test_front_office_completion as lineups
from tests.test_pick_watch_and_roster_market import pick_fixture

START = datetime(2026, 9, 1, tzinfo=timezone.utc)


def at(i=0):
    return (START + timedelta(days=i)).isoformat()


def fixture(n=10, best=False):
    positions = (
        ["QB", "RB", "WR", "TE", "FLEX"]
        + (["K", "DEF"] if n == 12 else ["SUPER_FLEX"])
        + ["BN"]
    )
    league = dict(
        league_id="league-1",
        name="Superflex example" if n == 10 else "Single QB example",
        season="2026",
        scoring_settings={"rec": 1},
        roster_positions=positions,
        status="in_season",
        settings=dict(
            draft_rounds=0,
            num_teams=n,
            best_ball=int(best),
            last_scored_leg=0,
            trade_review_days=0,
            trade_deadline=13,
            disable_trades=0,
        ),
    )
    teams = [
        dict(
            roster_id=i,
            team_name="Club " + str(i),
            owner_id=str(400 + i),
            players=[
                dict(
                    id=f"{i}a", name="Starting QB", position="QB", roster_slot="Starter"
                ),
                dict(
                    id=f"{i}b",
                    name="A very long receiver surname",
                    position="WR",
                    roster_slot="Taxi",
                ),
                dict(id=f"{i}c", name="Reserve", position="LB", roster_slot="IR"),
            ],
        )
        for i in range(1, n + 1)
    ]
    return dict(
        league=league, week=1, teams=teams, pick_ledger=[], players={}, market_data={}
    )


def capture(data, i=0, prices=None):
    prices = prices or {}

    def facts(market, ids):
        return {
            pid: SimpleNamespace(
                value=prices.get(pid, {"a": 100, "b": 50, "c": 0}.get(pid[-1], 30)),
                evidence_coverage=("FantasyCalc",),
                source_times=[dict(retrieved_at=at(i))],
            )
            for pid in ids
        }

    with patch.object(fv, "cached_market_facts", facts):
        return fv.snapshot(data, at(i))


def transfer(kind, ins, outs):
    return dict(
        kind=kind,
        at=at(1),
        moves=[("player:" + k, 1) for k in ins] + [("player:" + k, -1) for k in outs],
    )


class ValueEvidence(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.db = MinimalMetadataStore(self.folder / "history.db")

    def test_holdings_ties_zeroes_roles_and_missing_price(self):
        for n, best in ((10, False), (12, False), (10, True)):
            data = fixture(n, best)
            s = capture(data)
            t = s["teams"]["1"]
            self.assertEqual([150, 3, 3, True], t["groups"]["Total"])
            self.assertEqual(150, sum(fv.measure(s, 1, k) for k in ["QB", "WR", "LB"]))
            self.assertEqual(
                150, sum(fv.measure(s, 1, k) for k in ["Players", "Picks"])
            )
            self.assertEqual(50, fv.measure(s, 1, "Role · Taxi"))
            self.assertEqual(0, fv.measure(s, 1, "Role · IR"))
            self.assertEqual({1}, {r["rank"] for r in fv.cohort(s).values()})
            self.assertAlmostEqual(100 / n, fv.cohort(s)["1"]["share"])
            gap = capture(data, 1, {"1a": None})
            self.assertEqual([50, 2, 3, False], gap["teams"]["1"]["groups"]["Total"])
            self.assertFalse(fv.cohort(gap))
            self.assertIsNone(move.reconcile(s, gap, 1)["total"])
            self.assertIsNone(move.reconcile(gap, capture(data, 2), 1)["total"])

    def test_custom_boards_are_private_and_cannot_reprice_history(self):
        from components.franchise_value import personal_view
        from services.personal_rankings import METHOD, RELATIVE_METHOD

        s = capture(fixture())
        original = deepcopy(s)
        first, second = "player:1a", "player:2a"
        market = {
            "rows": [
                dict(asset_id=first, market_value=100),
                dict(asset_id=second, market_value=25),
            ]
        }
        for method, order, expected, label in [
            (METHOD, [first, second], 100, "Absolute Slot"),
            (RELATIVE_METHOD, [second, first], 25, "Relative Priced-Order"),
        ]:
            custom = dict(
                schema=2,
                order=order,
                baseline=dict(ids=[first, second]),
                valuation_method=method,
            )
            saved = deepcopy(custom)
            with patch(
                "services.personal_rankings.build_universe", return_value=market
            ):
                result = personal_view(fixture(), s["teams"]["1"], custom, lambda: None)
            self.assertIn(label, result)
            self.assertIn(f"Priced subtotal · {expected} · 1 of 3", result)
            self.assertEqual(saved, custom)
            self.assertEqual(original, s)

    def test_signed_holdings_and_rank_change(self):
        data = fixture()
        a = capture(data)
        for price in (0, 40, 100, 140):
            b = capture(data, 1, {"1a": price})
            result = move.reconcile(a, b, 1)
            self.assertEqual(result["total"], price - 100)
            self.assertEqual(result["residual"], 0)
            self.assertEqual(fv.cohort(b)["1"]["rank"], 10 if price < 100 else 1)
            if price == 100:
                self.assertEqual(result["movers"], [])
            else:
                self.assertAlmostEqual(result["movers"][0]["percent"], price - 100)
        self.assertIsNone(fv.percentage(1, 0))

    def test_multiple_legs_both_directions_and_turnover(self):
        data = fixture()
        a = capture(data)
        team = data["teams"][0]
        team["players"] = team["players"][2:] + [dict(id="x", position="DEF")]
        for closing, net in ((150, 0), (175, 25)):
            b = capture(data, 2, {"x": closing})
            events = [transfer("trade", ["x"], ["1a", "1b"])]
            r = move.reconcile(a, b, 1, events)
            self.assertEqual(r["components"]["Trades · in"], closing)
            self.assertEqual(r["components"]["Trades · out"], -150)
            self.assertEqual((r["total"], r["residual"]), (net, 0))
        team["players"] = [dict(id="1c"), dict(id="y")]
        events.append(transfer("trade", ["y"], ["x"]))
        r = move.reconcile(a, capture(data, 3, {"y": 165}), 1, events)
        self.assertEqual(
            (r["total"], r["turnover"], r["residual"]), (15, ["player:x"], 0)
        )

    def test_waiver_release_and_return(self):
        data = fixture()
        a = capture(data)
        e = [transfer("waiver", ["x"], ["1a"]), transfer("free_agent", ["1a"], ["x"])]
        r = move.reconcile(a, capture(data, 2, {"1a": 70}), 1, e)
        self.assertEqual(r["movers"], [])
        self.assertEqual(r["components"]["Reacquired or uncertain ownership"], -30)
        self.assertEqual(r["residual"], 0)
        data["teams"][0]["players"][0]["id"] = "x"
        r = move.reconcile(a, capture(data, 2), 1, e[:1])
        self.assertEqual(r["components"]["Waivers · in"], 30)
        self.assertEqual(r["components"]["Waivers · out"], -100)

    def test_draft_conversion(self):
        data = fixture()
        row = dict(
            player_id="new",
            roster_id=1,
            original_roster_id=2,
            round=1,
            draft_id="s",
            pick_no=2,
            picked_at=at(1),
        )
        data.update(
            drafts=[
                dict(
                    league_id="league-1",
                    season="2026",
                    draft_id="s",
                    settings={"player_type": 1},
                )
            ],
            draft_picks=[row],
        )
        data["pick_ledger"] = [
            dict(year=2026, round=1, original_roster_id=2, current_owner_id=1)
        ]
        a = capture(data)
        t = a["teams"]["1"]
        t["assets"]["pick:2026:1:2"]["value"] = 50
        t["groups"] = fv.totals(t)
        data.update(pick_ledger=[])
        data["teams"][0]["players"].append(dict(id="new", position="QB"))
        events, unknown = move.recorded_moves(
            data, "1", START, START + timedelta(days=2)
        )
        r = move.reconcile(a, capture(data, 2), 1, events, unknown)
        self.assertEqual(r["components"]["Draft conversions · in"], 30)
        self.assertEqual(r["components"]["Draft conversions · out"], -50)
        self.assertEqual((r["total"], r["residual"]), (-20, 0))

    def test_exact_traded_pick_and_flat_generic_quote(self):
        from src.core.intelligence.pick_context import publish_pick_context

        data = pick_fixture()
        a = fv.snapshot(data, datetime.now(timezone.utc))
        key = "pick:2027:1:1"
        self.assertNotIn(key, a["teams"]["1"]["assets"])
        pick = a["teams"]["4"]["assets"][key]
        self.assertEqual(pick["value"], 266)
        self.assertIn("generic round", pick["basis"])
        b = deepcopy(a)
        b["at"] = (fv.instant(a["at"]) + timedelta(days=1)).isoformat()
        b["teams"]["4"]["assets"][key].update(tier="Early estimate", band="Early")
        movers = move.reconcile(a, b, 4)["movers"]
        self.assertEqual([(m["key"], m["delta"]) for m in movers], [(key, 0)])
        data["drafts"] = [
            dict(
                league_id="league-1",
                draft_id="d",
                season="2027",
                type="linear",
                status="drafting",
                settings={"player_type": 1, "rounds": 4, "teams": 10},
                slot_to_roster_id={str(i): i for i in range(1, 11)},
            )
        ]
        publish_pick_context(data)
        slot = fv.snapshot(data, datetime.now(timezone.utc))["teams"]["4"]["assets"][
            key
        ]
        self.assertIn("1.01", slot["tier"])

    def test_incompatible_scales_incomplete_ledger_and_missing_roster(self):
        data = fixture()
        s = capture(data)
        self.assertFalse(fv.comparable(s, dict(s, at=at(2), basis="old-scale"), 1))
        data["league"]["settings"]["draft_rounds"] = 3
        self.assertIsNone(fv.measure(capture(data), 1))
        data["teams"][0]["players"] = None
        self.assertIsNone(fv.measure(capture(data), 1, "Players"))
        from components.franchise_value import overview

        incomplete = dict(capture(data), full=False, preview=True)
        summary = overview([incomplete], None, "1")
        self.assertIn("Waiting for the full league roster. League share needs all prices.", summary)
        self.assertNotIn("roster..", summary)
        data["teams"][1]["players"].append(dict(id="3a"))
        self.assertIsNone(fv.measure(capture(data), 3, "Players"))
        for invalid in (at(-31), at(1), None):
            self.assertIsNone(
                fv.point(300, "FantasyCalc", [dict(retrieved_at=invalid)], START)
            )

    def test_publication_dedup_restoration_isolation_and_stale_writes(self):
        d = fixture()
        first = capture(d)
        self.assertTrue(store.record(first, self.db))
        self.assertFalse(store.record(dict(first, at=at(2)), self.db))
        self.assertFalse(store.record(capture(d, 1, {"1a": 50}), self.db))
        d["teams"][0]["owner_id"] = "replacement"
        fresh = capture(d, 3)
        with ThreadPoolExecutor(3) as pool:
            self.assertEqual(
                sum(
                    pool.map(
                        lambda _: store.record(
                            fresh, MinimalMetadataStore(self.db.path)
                        ),
                        range(3),
                    )
                ),
                1,
            )
        new = MinimalMetadataStore(self.db.path)
        self.assertEqual(
            store.detail(store.history("league-1", 2026, new)[0], new), first
        )
        self.assertEqual(len(store.history("league-1", 2026, new)), 2)
        self.assertFalse(store.history("another", 2026, new))
        self.assertFalse(store.history("league-1", 2027, new))
        with patch.object(store, "put", side_effect=ValueError):
            with self.assertRaises(ValueError):
                store.record(capture(d, 4, {"1b": 0}), self.db)
        self.assertEqual(
            store.detail(store.history("league-1", 2026, new)[-1], new), fresh
        )

    def test_predecessor_requires_verified_owner_continuity(self):
        d = fixture()
        s = capture(d)
        store.record(s, self.db)
        d["league"].update(
            league_id="new", previous_league_id="league-1", season="2027"
        )
        with patch("services.season_review.archives", return_value=[2026]):
            self.assertEqual(
                store.prior_seasons(d, capture(d, 365), self.db), [store.header(s)]
            )
            d["teams"][1]["owner_id"] = "changed"
            self.assertFalse(store.prior_seasons(d, capture(d, 365), self.db))

    def test_durable_receipts_work_after_cache_loss(self):
        for single in (True, False):
            d, rows = lineups.sample(self.folder, single)
            with patch("services.global_evidence._current_schedule", {}):
                lineups.capture_week(d, lineups.historical.PROJECTION_CLOCK)
            saved = deepcopy(d["season_matchups"]["lineup_evidence"])
            db = MinimalMetadataStore(self.folder / ("one" if single else "sf"))
            store.save_lineups(d, at(), db)
            restored = lineups.finish(d, rows)
            restored["season_matchups"].pop("lineup_evidence", None)
            store.restore_lineups(restored, MinimalMetadataStore(db.path))
            self.assertEqual(restored["season_matchups"]["lineup_evidence"], saved)
            result = lineups.review.review(restored, rows[0]["roster_id"])
            self.assertEqual(result["opportunities"][0]["gain"], 17 if single else 15)
            restored["season_matchups"].pop("lineup_evidence")
            restored["league"]["roster_positions"] = ["TE"]
            store.restore_lineups(restored, db)
            self.assertNotIn("lineup_evidence", restored["season_matchups"])

    def test_authenticated_portfolio_navigation(self):
        import dtos_app
        from playwright.sync_api import sync_playwright
        from tools.validation.browser_runtime import launch_chromium
        from routes.front_offices import create_front_offices_router
        from routes.navigation import create_navigation_router
        from tests import (
            test_offer_comparison_browser as comparison,
            test_pick_watch_and_roster_market as picks,
        )
        from components.franchise_value import render_value

        control = comparison.OfferComparisonBrowserTests()
        self.addCleanup(control.doCleanups)
        _, _, f = control.fixture(superflex=True)
        ed = f.editor
        client = ed.client
        if not any(
            getattr(r, "path", "") == "/static/js/contextual_navigation.js"
            for r in ed.app.routes
        ):
            ed.app.include_router(create_navigation_router())
        data = fixture()

        async def forbidden():
            self.fail("unexpected sync")

        ed.app.include_router(
            create_front_offices_router(
                page=dtos_app.page,
                require_data=lambda: data,
                ensure_fresh=forbidden,
                store=lambda: ed.store,
            )
        )
        css = "/static/css/franchise-planning.css"
        js = "/static/js/contextual_navigation.js"
        for path in (css, js):
            self.assertEqual(client.get(path).content, Path(path[1:]).read_bytes())
        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                for width, n in [(320, 10), (390, 12), (430, 10), (1280, 12)]:
                    db = MinimalMetadataStore(self.folder / f"{width}.sqlite")
                    data.update(fixture(n))
                    data["teams"][0]["team_name"] = "LongTeamNameWithoutSpaces" * 3
                    with patch.object(store, "storage", return_value=db):
                        for j in range(4):
                            saved = capture(
                                data,
                                j,
                                {
                                    "1a": [50, 160, 90, 130][j],
                                    "1b": [55, 30, 75, 20][j],
                                },
                            )
                            store.record(saved, db)
                        data["value_observed_at"] = saved["at"]
                        self.assertIn(
                            "130", render_value(data, 1, dict(view="value"), None, None)
                        )
                        with patch.dict(data["league"], league_id="other"):
                            self.assertEqual(
                                client.get(
                                    "/front-offices/planning?view=value"
                                ).status_code,
                                409,
                            )
                        page = browser.new_page(
                            viewport=dict(width=width, height=844), has_touch=True
                        )
                        calls = []

                        def bridge(route):
                            calls.append((route.request.method, route.request.url))
                            if route.request.url in (
                                "http://fixture" + css,
                                "http://fixture" + js,
                            ):
                                r = client.get(route.request.url.split("fixture")[1])
                                return route.fulfill(
                                    status=r.status_code,
                                    body=r.content,
                                    content_type=r.headers["content-type"],
                                )
                            return picks.WatchlistTests.bridge(route, client)

                        page.route("**/*", bridge)
                        page.set_default_timeout(5000)
                        page.goto("http://fixture/teams/1")
                        page.get_by_role(
                            "link", name="Franchise Value", exact=True
                        ).first.tap()

                        def check(key):
                            page.locator(".fv").wait_for()
                            self.assertLessEqual(
                                page.evaluate("document.documentElement.scrollWidth"),
                                width,
                            )
                            if out := os.getenv("DTOS_PLANNING_OUTPUT"):
                                page.screenshot(
                                    path=str(Path(out) / f"value-{key}-{width}.png"),
                                    full_page=True,
                                )

                        check("portfolio")
                        page.locator(".fv select[name=scope]").select_option("30")
                        page.locator(".fv select[name=selected]").select_option(
                            "average"
                        )
                        page.locator(".fv button").first.click()
                        slider = page.locator(".fv input[type=range]")
                        slider.press("Home")
                        self.assertIn("Aug 31, 2026 · 8:00 PM EDT", page.locator(".fv output").inner_text())
                        page.locator(".fv summary").filter(
                            has_text="Biggest losses"
                        ).press("Enter")
                        check("changes")
                        page.locator(".fv a").filter(
                            has_text="Dynasty Value standings"
                        ).tap()
                        check("standings")
                        page.locator("#dtos-back").click()
                        page.wait_for_url("**/*scope=30*")
                        self.assertTrue(
                            page.locator(".fv summary")
                            .filter(has_text="Biggest losses")
                            .evaluate("s=>s.parentElement.open")
                        )
                        self.assertFalse(
                            [
                                c
                                for c in calls
                                if c[0] != "GET" or "/api/trades/" in c[1]
                            ]
                        )
                        page.close()
            finally:
                browser.close()

    def test_retained_trade_price_cutoff_and_current_canonical_price(self):
        from tests.test_market_history_coverage import MarketHistoryFixture
        from src.core.intelligence_memory.market_memory import market_context_id
        from src.core.intelligence_memory.store import IntelligenceCheckpointStore

        # Only the already prepared provider observations are needed for the cutoff.
        f = MarketHistoryFixture.__new__(MarketHistoryFixture)
        f.memory = IntelligenceCheckpointStore(self.folder / "quotes.db")
        f.picks = False
        context = market_context_id(asset_type="player", scoring_profile_id=None)
        f.add_point("before", 1200, "2026-07-01", context=context)
        f.add_point("after", 3600, "2026-07-04", context=context)
        result = move.trade_quotes(
            dict(
                at="2026-07-02T12:00:00+00:00", moves=[("player:1", 1)], complete=False
            ),
            "league-1",
            f.memory,
        )
        self.assertEqual(result["quotes"]["player:1"]["value"], 100)
        self.assertFalse(result["quotes"]["player:1"]["exact"])
        self.assertNotIn("received", result)
        d = fixture()
        now = datetime.now(timezone.utc).isoformat()
        d["market_data"] = {
            "providers": {
                "FantasyCalc": {
                    "1a": dict(value=1200, updated_at=now, confidence=80),
                    "1b": dict(value=0, updated_at=now, confidence=80),
                }
            }
        }
        store.prepare(d, now, self.db)
        result = store.current(d, self.db)[-1]["teams"]["1"]
        self.assertEqual(result["assets"]["player:1a"]["value"], 100)
        self.assertEqual(result["assets"]["player:1b"]["value"], 0)
        self.assertEqual(result["groups"]["Players"], [100, 2, 3, False])

    def test_actual_completed_transaction_is_dated_and_not_claimed_twice(self):
        data = fixture()
        tx = dict(
            type="trade",
            status="complete",
            transaction_id="A",
            roster_ids=[1, 2],
            adds={"1a": 2, "2b": 1},
            drops={"1a": 1, "2b": 2},
            status_updated=at(1),
            draft_picks=[],
        )
        data["season_transactions"] = {
            "1": [tx, dict(tx, transaction_id="X", status="pending")]
        }
        data["transactions"] = [tx]
        events, unknown = move.recorded_moves(
            data, "1", START, START + timedelta(days=2)
        )
        self.assertEqual(len(events), 1)
        self.assertEqual(set(events[0]["moves"]), {("player:1a", -1), ("player:2b", 1)})
        self.assertFalse(unknown)

    def test_retention_and_failed_observation_leave_proof(self):
        data = fixture()
        for i in range(70):
            store.record(capture(data, i, {"1a": i}), self.db)
        saved = store.history("league-1", 2026, self.db)
        self.assertEqual(len(saved), 64)
        self.assertEqual(saved[0]["at"], at())
        self.assertEqual(saved[-1]["at"], at(69))
        original = store.put

        def fail(db, ns, key, value):
            if key.startswith("summary-"):
                raise OSError("simulated failed publication")
            original(db, ns, key, value)

        with patch.object(store, "put", side_effect=fail), self.assertRaises(OSError):
            store.record(capture(data, 70), self.db)
        self.assertEqual(store.history("league-1", 2026, self.db), saved)
