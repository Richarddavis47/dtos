"""Disposable league, provider, account and router controls. No production data or writes."""

import asyncio
from copy import deepcopy
from datetime import datetime, timezone, timedelta
from html.parser import HTMLParser
import os
from pathlib import Path
import unittest
from unittest.mock import patch
import httpx

from components import franchise_value as views
from services import franchise_value as fv
from services.opportunity_evidence import (
    dated_shift,
    production,
    peer_medians,
    football_context,
)
from services.player_opportunities import assess, board
from src.core.accounts import player_watch
from src.core.data_platform import provider_activation
from tests import test_franchise_value as values
from tests import test_sleeper_actual_results as actuals


def example(
    *,
    mine=False,
    change=-75,
    scores=(12, 12, 12, 12, 12, 12),
    loss=0,
    depth=2,
    price=300,
    age=31,
    role=None,
):
    from statistics import median

    return dict(
        pid="1",
        name="Fixture veteran",
        team="SEA",
        position="QB",
        age=age,
        availability="active",
        signal="",
        peer=10,
        peers=8,
        projection=17,
        current=True,
        source="FantasyCalc",
        basis="same",
        date=values.at(7),
        ownership=dict(
            state="OWNED_BY_ME" if mine else "OWNED_BY_OTHER",
            label="Example",
            owner={"roster_id": 1 if mine else 2},
        ),
        production=dict(
            prior=median(scores[:3]),
            recent=median(scores[3:]),
            values=scores,
            usage=role or {},
            week=6,
            weeks=list(range(1, 7)),
            last=scores[-1],
            count=6,
            average=sum(scores) / 6,
        ),
        fit=dict(starter=loss > 0, loss=loss, depth=depth, week=8)
        if mine
        else dict(gain=6, week=8, slot="SUPER_FLEX"),
        shift=dict(
            change=change,
            direction="rising" if change > 0 else "falling" if change < 0 else "stable",
            start=values.at(),
            end=values.at(7),
            prior=300 - change,
        ),
        price=price,
    )


class Intelligence(unittest.TestCase):
    def test_general_discount_needs_both_scoring_and_fit(self):
        x = example()
        self.assertEqual(assess(x, "WIN NOW")["action"], "Buy Low")
        self.assertEqual(assess(x, "REBUILD")["action"], "Monitor")
        self.assertEqual((x["signal"], x["price"]), ("Buy Low", 300))
        x["fit"] = {}
        self.assertEqual(assess(x, "WIN NOW")["action"], "Monitor")
        for field, value in [
            ("bye", True),
            ("restricted", True),
            ("availability", "out"),
            ("current", False),
        ]:
            row = example()
            row[field] = value
            self.assertNotEqual(assess(row, "WIN NOW")["action"], "Buy Low")

    def test_usage_decline_team_change_and_spike(self):
        for row in [
            example(role=dict(metrics={"carries": [15, 9]})),
            example(role=dict(changed_team=True)),
            example(scores=(12, 12, 12, 2, 3, 45)),
            example(scores=(2, 3, 4, 8, 7, 24)),
            example(change=0),
        ]:
            self.assertNotEqual(assess(row, "WIN NOW")["action"], "Buy Low")
        up = example(mine=True, change=75, scores=(10, 11, 12, 15, 17, 19))
        self.assertEqual(assess(up, "WIN NOW")["action"], "Hold")

    def test_costly_qb_versus_spare_depth_and_best_ball(self):
        core = example(mine=True, loss=11, depth=0)
        self.assertEqual(assess(core, "WIN NOW")["action"], "Core Asset")
        self.assertEqual(assess(core, "REBUILD")["action"], "Hold")
        x = example(mine=True, change=75, scores=(12, 12, 14, 10, 9, 10), loss=9)
        self.assertEqual(assess(x, "WIN NOW")["action"], "Hold")
        self.assertEqual(x["signal"], "Sell High")
        x["fit"]["loss"] = 0
        self.assertEqual(assess(x, "REBUILD")["action"], "Sell High")
        self.assertIn("future picks", x["recheck"])
        self.assertEqual(assess(x, "WIN NOW", best_ball=True)["action"], "Hold")
        x["shift"] = {}
        self.assertEqual(assess(x, "WIN NOW")["action"], "Trade Candidate")
        x["fit"]["depth"] = 0
        self.assertNotEqual(assess(x, "WIN NOW")["action"], "Trade Candidate")

    def test_missing_prices_and_true_zero(self):
        self.assertEqual(
            assess(example(price=None), "WIN NOW")["action"], "Insufficient evidence"
        )
        d = values.fixture()
        now = datetime.now(timezone.utc).isoformat()
        d["market_data"] = {
            "providers": {
                "FantasyCalc": {"1a": dict(value=0, updated_at=now, confidence=80)}
            }
        }
        rows, ctx = board(d, 1, "", None)
        prices = {r["pid"]: r["price"] for r in rows}
        self.assertEqual(prices["1a"], 0)
        self.assertIsNone(prices["1b"])

    def test_live_clock_and_basis_required(self):
        t = dict(
            asset_id="player:1",
            magnitude=-50,
            comparison_reasons=[],
            comparison_units="0-1000",
            comparison_scope="historical_to_current",
            comparison_start_at=values.at(),
            comparison_end_at=values.at(3),
        )
        latest = dict(observed_at=values.at(3))
        self.assertEqual(dated_shift(300, t, "1", latest)["prior"], 350)
        for bad in [
            dict(comparison_start_at=values.at(3)),
            dict(comparison_reasons=["conflict"]),
            dict(comparison_scope="history_only"),
            dict(comparison_units="other"),
            dict(asset_id="player:2"),
        ]:
            self.assertFalse(dated_shift(300, {**t, **bad}, "1", latest))
        self.assertFalse(dated_shift(300, t, "1", dict(observed_at=values.at(4))))

    def test_sleeper_scoring_zero_negative_missing_and_wrong_context(self):
        d = actuals.actual_data(scores=[1, 1, -2, 10, 11, 12, 0, 15])
        s = actuals.publish(d)
        r = production(d, ["4984"])["4984"]
        self.assertEqual((r["average"], r["last"], r["count"]), (6.0, 15, 8))
        self.assertNotIn("recent", r)
        s["players"]["4984"] = dict(
            opportunity_usage=dict(
                weeks=[3, 4, 5, 6, 7, 8], through=8, metrics={"carries": [6, 7]}
            )
        )
        self.assertEqual(production(d, ["4984"])["4984"]["recent"], 12)
        s["sleeper_actuals"]["players"]["4984"][-1]["points"] = None
        self.assertNotIn("recent", production(d, ["4984"])["4984"])
        d["league"]["league_id"] = "B"
        self.assertFalse(production(d, ["4984"]))
        d["league"]["league_id"] = "A"
        d["scoring_settings"] = {"rec": 0.5}
        self.assertFalse(production(d, ["4984"]))

    def test_positional_peers_same_period_only(self):
        group = [example(scores=(n,) * 6) for n in (3, 4, 10, 35, 80)]
        group[3]["position"] = "WR"
        group[4]["production"]["weeks"] = [2, 3, 4, 5, 6, 7]
        for item in group:
            item.pop("peer")
        peer_medians(group)
        self.assertEqual((group[0]["peer"], group[0]["peers"]), (4, 3))
        self.assertNotIn("peer", group[3])
        self.assertNotIn("peer", group[4])

    def test_actual_removal_solver_protects_starters_and_checks_spare_depth(self):
        from src.core.intelligence.roster_diagnostics import player_removal_effects

        pool = [
            dict(id=pid, position="QB", projected_points=points)
            for pid, points in zip("abcd", [23, 18, 12, 0])
        ]
        baseline = {"optimal": {"projected_points": 41}}
        slots = ["QB", "SUPER_FLEX", "BN", "BN"]
        moves = player_removal_effects(pool, slots, 9, baseline)
        self.assertEqual(
            (moves["a"]["loss"], moves["a"]["backup"], moves["a"]["depth"]),
            (11, "c", 0),
        )
        self.assertEqual((moves["c"]["loss"], moves["c"]["depth"]), (0, 0))
        pool.append(dict(id="e", position="QB", projected_points=7))
        partial = player_removal_effects(pool, slots, 9, baseline, {"c"})
        self.assertEqual(list(partial), ["c"])
        self.assertEqual(partial["c"]["depth"], 1)
        self.assertFalse(player_removal_effects(pool + [pool[-1]], slots, 9, baseline))
        self.assertFalse(
            player_removal_effects(
                pool, slots, 9, {"optimal": {"projected_points": 999}}
            )
        )

    def test_real_target_optimizer_and_closed_deadline(self):
        from tests import test_trade_actionable_week as replay

        for sf in [True, False]:
            f = replay.ActionableTradeWeekTests.fixture(
                self, superflex=sf, played=False
            )
            with patch("src.core.intelligence.win_now_targets.datetime") as clock:
                clock.now.return_value = replay.OBSERVED
                ctx = football_context(f.data, 1, f.f.reader)
                # Superflex swaps the 11 point QB for 15. In 1-QB, a 13-point
                # RB replaces 8 at FLEX and the +3 QB is outside the top three.
                self.assertEqual(
                    ctx["fit"][replay.BURROW if sf else "j"]["gain"], 4 if sf else 5
                )
                if not sf:
                    self.assertNotIn(replay.BURROW, ctx["fit"])
                f.data["league"]["settings"]["trade_deadline"] = 12
                with patch(
                    "src.core.intelligence.win_now_targets.targets",
                    side_effect=AssertionError,
                ):
                    blocked = football_context(f.data, 1, f.f.reader)
                self.assertIn("passed", blocked["closed"])
                self.assertIsNone(blocked["discovery_restriction"])
                self.assertNotIn(replay.BURROW, blocked["fit"])
                f.data["league"]["settings"]["disable_trades"] = 1
                disabled = football_context(f.data, 1, f.f.reader)
                self.assertIn("disabled", disabled["discovery_restriction"])
                self.assertFalse(any(row.get("gain") for row in disabled["fit"].values()))

    def test_real_checkpoint_current_and_history_cutoff(self):
        from tests.test_market_history_coverage import MarketHistoryFixture
        from src.core.market_trends import MarketTrendService

        fixed = datetime(2026, 8, 31, 13, tzinfo=timezone.utc)
        for sf in (True, False):
            f = MarketHistoryFixture(
                self, points=((8268, "2026-08-24"),), current_raw=7800, superflex=sf
            )
            d = f.data
            team = next(
                t for t in d["teams"] if any(p["id"] == "1" for p in t["players"])
            )
            reader = MarketTrendService(f.memory)
            with patch("services.player_opportunities.datetime") as clock:
                clock.now.return_value = fixed

                def get():
                    rows, _ = board(
                        d, team["roster_id"], "", None, player="1", reader=reader
                    )
                    return rows[0]

                row = get()
                self.assertEqual(row["price"], 650)
                self.assertTrue(row["current"])
                self.assertTrue(row["unknown_update"])
                self.assertTrue(row["basis"])
                self.assertEqual(row["shift"]["change"], -39)
                self.assertEqual(row["shift"]["prior"], 689)
                self.assertEqual(row["shift"]["direction"], "falling")
                f.add_point("same", 7800, "2026-08-31")
                self.assertEqual(get()["shift"]["change"], -39)
                clock.now.return_value = fixed + timedelta(days=2)
                self.assertFalse(get()["current"])
                prior = reader.trend_for_asset(
                    "player:1",
                    None,
                    league_id=d["league"]["league_id"],
                    as_of="2026-08-25T00:00:00Z",
                )
                self.assertIsNone(prior["magnitude"])

    def test_prepared_scores_reach_render_and_usage_is_separate(self):
        from components.player_opportunities import card

        d = values.fixture()
        data = actuals.actual_data(
            league_id="league-1",
            scores=[8, 9, 10, 11, 12, 13, 14, 15],
            player="1a",
            scoring=d["league"]["scoring_settings"],
        )
        actuals.publish(data)
        d["league"]["settings"]["last_scored_leg"] = 8
        d.update(
            {k: data[k] for k in ["season_matchups", "canonical_player_production"]}
        )
        d["players"] = {
            "1a": dict(full_name="Starting QB", status="Active", team="SEA")
        }
        d["market_data"] = dict(
            providers=dict(
                FantasyCalc={
                    "1a": dict(
                        value=3600,
                        confidence=85,
                        updated_at=datetime.now(timezone.utc).isoformat(),
                    )
                }
            )
        )
        rows, ctx = board(d, 1, "WIN NOW", None, player="1a")
        r = rows[0]
        self.assertIn("11 → 14", card(r, ctx, {}, brief=True))
        self.assertEqual(r["price"], 300)
        self.assertNotIn("signal", r["production"])
        self.assertIn("No matching six-game workload", card(r, ctx, {}))


class Recovery(unittest.TestCase):
    def test_day_precision_reaches_portfolio_and_is_not_a_timed_quote(self):
        d = values.fixture()
        now = datetime.now(timezone.utc)
        row = dict(
            value=1234,
            format="dynasty_2qb",
            source_updated_at=str((now - timedelta(days=1)).date()),
            source_timestamp_precision="day",
            updated_at=now.isoformat(),
            retrieved_at=now.isoformat(),
            confidence=75,
        )
        d["market_data"] = {"providers": {"DynastyProcess": {"1a": row}}}

        def price():
            asset = fv.snapshot(d, now)["teams"]["1"]["assets"]["player:1a"]
            self.assertEqual(asset["clocks"][0][1], row["source_updated_at"])
            return asset["value"]

        self.assertEqual(price(), 123)
        for age in (31, -1):
            row["source_updated_at"] = str((now - timedelta(days=age)).date())
            self.assertIsNone(price())

    def test_preparation_whitespace_bom_and_conflict(self):
        class Client:
            async def get(self, url):
                if url == provider_activation.FANTASYCALC_URL:
                    return httpx.Response(
                        200,
                        json=[
                            dict(player=dict(sleeperId=" 17 ", name="Test"), value=0),
                            dict(player=dict(sleeperId=" 18 ", name="A"), value=2),
                            dict(player=dict(sleeperId="18", name="B"), value=8),
                            dict(player=dict(sleeperId="18", name="B"), value=8),
                        ],
                        request=httpx.Request("GET", url),
                    )
                text = (
                    "\ufefffantasypros_id,sleeper_id\n42, 12 \n 45,13\n45,14\n"
                    if url == provider_activation.DYNASTYPROCESS_IDS_URL
                    else "\ufefffp_id,value_2qb,pos\n 42 ,1234,QB\n45,3456,QB\n"
                )
                return httpx.Response(200, text=text, request=httpx.Request("GET", url))

        market = asyncio.run(provider_activation.refresh_public_market(Client()))
        self.assertEqual(market["providers"]["FantasyCalc"]["17"]["value"], 0)
        self.assertNotIn("18", market["providers"]["FantasyCalc"])
        self.assertEqual(list(market["providers"]["DynastyProcess"]), ["12"])

    def test_fourth_of_seven_and_bounded_overall_rank(self):
        d = values.fixture()
        s = values.capture(d)
        for i, total in enumerate((900, 800, 700, 600, 500, 400, 300, 650, 150, 0), 1):
            team = s["teams"][str(i)]
            for name in ("a", "b", "c"):
                team["assets"][f"player:{i}{name}"]["value"] = (
                    total if name == "a" else None if i > 7 and name == "b" else 0
                )
            team["groups"] = fv.totals(team)
        self.assertFalse(fv.cohort(s))
        result = fv.comparison_bounds(s, 4)
        self.assertEqual(
            (result["rank"], result["count"], result["best"], result["worst"]),
            (4, 7, 5, 7),
        )
        self.assertEqual(
            (result["above"], result["below"], result["uncertain"]), (4, 3, 2)
        )
        html = views.standings([s], "4", {})
        self.assertIn("#4 among 7 fully priced teams", html)
        self.assertIn("#5–#7", html)
        self.assertNotIn("% of league", html)
        self.assertIn("Missing prices", html)
        self.assertEqual(fv.cohort(s, "Picks")["4"]["rank"], 1)
        s["teams"]["9"]["roster"] = False
        self.assertFalse(fv.comparison_bounds(s, 4))
        self.assertIn("#4 among 7", views.comparison_text(s, "4"))
        self.assertNotIn("Possible league rank", views.comparison_text(s, "4"))

    def test_ties_zero_and_team_with_complete_prices(self):
        s = values.capture(values.fixture(12))
        self.assertEqual(fv.cohort(s)["1"]["rank"], 1)
        self.assertAlmostEqual(fv.cohort(s)["1"]["share"], 100 / 12)
        self.assertEqual(fv.comparison_bounds(s, 1)["tied"], 11)


class WatchControls(unittest.TestCase):
    def test_returned_quote_and_changed_owner_and_league(self):
        ctx = dict(league="A", rid=1, goal="REBUILD", season="2026", scoring="a")
        row = assess(example(price=None), "REBUILD")
        row["ownership"].update(owner=None, state="FREE_AGENT", label="Free agent")
        entry = player_watch.mark(row, ctx)
        doc = dict(checks={"A": dict(entry=entry)})
        self.assertEqual(player_watch.changes(doc, row, ctx), [])
        now = assess(example(), "REBUILD")
        news = " ".join(player_watch.changes(doc, now, ctx))
        self.assertIn("No gain", news)
        self.assertIn("Ownership changed", news)
        self.assertNotIn("+300", news)
        self.assertFalse(player_watch.changes(doc, now, {**ctx, "league": "B"}))
        self.assertIsNone(player_watch.price_change(entry, player_watch.mark(now, ctx)))

    def test_unrostered_to_owned_and_protection_precedence(self):
        from routes.player_opportunities import preferences

        ctx = dict(league="A", season="2026", scoring="s", goal="WIN NOW", rid=1)
        row = assess(example(), "WIN NOW")
        free = {
            **row,
            "ownership": dict(owner=None, state="FREE_AGENT", label="Free agent"),
        }
        doc = {"checks": {"A": {"entry": player_watch.mark(free, ctx)}}}
        self.assertIn(
            "Ownership changed from Free agent",
            " ".join(player_watch.changes(doc, row, ctx)),
        )
        preferences([row], dict(preferences={"player:1": {"avoid": True}}))
        self.assertEqual((row["action"], row["signal"]), ("Monitor", "Buy Low"))

    def test_price_loss_and_repeated_observations(self):
        ctx = dict(league="A", rid=1, goal="WIN NOW", season="2026", scoring="a")
        row = assess(example(), "WIN NOW")
        mark = player_watch.mark(row, ctx)
        doc = dict(checks={"A": dict(entry=mark)})
        row.update(price=250)
        self.assertFalse(player_watch.changes(doc, row, ctx))
        row.update(date=values.at(8))
        self.assertIn("-50", " ".join(player_watch.changes(doc, row, ctx)))
        row.update(basis="other")
        self.assertFalse(player_watch.changes(doc, row, ctx))
        row["price"] = None
        self.assertIn("missing", " ".join(player_watch.changes(doc, row, ctx)))


class Form(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.fields = {}
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "input" and fields.get("type") == "hidden":
            self.fields.setdefault(fields.get("name"), fields.get("value"))


class AccountJourneys(unittest.TestCase):
    def fixture(self, sf):
        from tests import test_offer_comparison_browser as comparison
        import dtos_app
        from routes.front_offices import create_front_offices_router

        c = comparison.OfferComparisonBrowserTests()
        self.addCleanup(c.doCleanups)
        _, helper, f = c.fixture(superflex=sf)
        ed = f.editor
        # Resolve the fixture by player ID and current retrieval, across both entry points.
        for quote in (
            (ed.data.get("market_data", {}).get("providers") or {})
            .get("FantasyCalc", {})
            .values()
        ):
            quote.update(
                retrieved_at=datetime.now(timezone.utc).isoformat(),
                source_updated_at=None,
            )
        ed.data["players"]["d"]["full_name"] = "A Very Long Fixture Quarterback Name"

        async def forbidden():
            raise AssertionError("No sync")

        ed.app.include_router(
            create_front_offices_router(
                page=dtos_app.page,
                store=lambda: ed.store,
                require_data=lambda: ed.data,
                ensure_fresh=forbidden,
            )
        )
        return helper, f

    def test_csrf_session_two_accounts_two_leagues_and_reopen(self):
        from src.core.accounts.store import AccountStore

        helper, f = self.fixture(False)
        ed = f.editor
        before = deepcopy(ed.state())
        path = "/market/opportunities"
        url = path + "?player=d"
        client = ed.client
        saved = Form(client.get(url).text).fields
        body = dict(saved, intent="Acquire", op="add")
        self.assertEqual(body["pid"], "d")
        self.assertEqual(
            client.post(
                path + "/watch", data={**body, "csrf_token": "wrong"}
            ).status_code,
            403,
        )
        added = client.post(path + "/watch", data=body, follow_redirects=False)
        self.assertEqual(added.status_code, 303, added.text)
        self.assertIn("Watching · Acquire", client.get(url).text)
        fresh = Form(client.get(url).text).fields
        self.assertEqual(
            client.post(
                path + "/watch", data=dict(fresh, op="review"), follow_redirects=False
            ).status_code,
            303,
        )
        ed.use_account("account-b")
        self.assertNotIn("Watching · Acquire", client.get(url).text)
        ed.use_account("account-a")
        ed.store.upsert_membership(
            "account-a",
            {"league_id": "league-2", "season": "2026"},
            "account-a",
            1,
            "Second league",
            "active",
        )
        ed.store.activate("account-a", "league-2")
        self.assertEqual(client.get(url).status_code, 409)
        with patch.dict(ed.data["league"], league_id="league-2"):
            self.assertIn("Watching · Acquire", client.get(url).text)
            self.assertIn("start tracking this league", client.get(url).text)
            self.assertEqual(client.post(path + "/watch", data=body).status_code, 409)
        ed.store.activate("account-a", "league-1")
        ed.tokens["account-a"] = ed.service.new_session("account-a")
        ed.use_account("account-a")
        with AccountStore(ed.store.path).transaction() as db:
            self.assertEqual(
                db.execute("SELECT count(*) FROM account_player_watch").fetchone()[0], 1
            )
        reopened = client.get(path + "?scope=watch").text
        self.assertIn("Watching · Acquire", reopened)
        self.assertEqual(
            client.post(
                path + "/watch",
                data=dict(Form(reopened).fields, op="remove"),
                follow_redirects=False,
            ).status_code,
            303,
        )
        self.assertIn("No watched players", client.get(path + "?scope=watch").text)
        reopened_state = ed.state()
        self.assertNotEqual(before["csrf_token"], reopened_state["csrf_token"])
        self.assertNotEqual(
            before["context"]["binding"], reopened_state["context"]["binding"]
        )
        before["csrf_token"] = reopened_state["csrf_token"]
        before["context"]["binding"] = reopened_state["context"]["binding"]
        self.assertEqual(before, reopened_state)

    def test_routed_market_watch_trade_and_back(self):
        from playwright.sync_api import sync_playwright
        from tools.validation.browser_runtime import launch_chromium

        helper, f = self.fixture(True)
        ed = f.editor
        before = deepcopy(ed.state())
        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                from types import SimpleNamespace

                touch = SimpleNamespace(
                    new_page=lambda **kw: browser.new_page(has_touch=True, **kw)
                )
                page, requests, _, _, errors = helper.page(touch, f)
                page.set_default_timeout(5000)
                helper.ready(page)
                page.locator("[data-side=sent]").click()
                page.locator("#trade-sent-board button[data-asset-id=a]").click()
                original = helper.draft(page)["currentProposal"]
                page.locator("#calculator-protect").click()
                page.locator("#trade-constraint-asset").select_option("b")
                page.locator("#calculator-lock").click()
                self.assertEqual(helper.draft(page)["protectedAssets"], ["b"])
                path = helper.origin + "/market/opportunities"
                for width in (320, 390, 430, 1280):
                    page.set_viewport_size({"width": width, "height": 820})
                    self.assertEqual(
                        page.goto(path + "?owner=other&position=QB&sort=price").status,
                        200,
                    )
                    page.locator(".opportunity").first.wait_for()
                    self.assertEqual(
                        page.locator(".op").evaluate("n=>getComputedStyle(n).maxWidth"),
                        "1080px",
                    )
                    self.assertTrue(
                        any(
                            x[1] == "/static/css/franchise-planning.css" and x[2] == 200
                            for x in requests
                        )
                    )
                    page.locator("#op-d summary").press("Enter")
                    for kind in ("board", "watch"):
                        if kind == "watch":
                            page.locator("#op-d select[name=intent]").select_option(
                                "Acquire"
                            )
                            page.locator("#op-d button[value=add]").tap()
                            page.locator("#op-d button[value=remove]").wait_for()
                            page.get_by_role(
                                "link", name="Watchlist (1)", exact=True
                            ).click()
                            page.locator("#op-d button[value=review]").wait_for()
                            self.assertIn(
                                "Watching · Acquire", page.locator("#op-d").inner_text()
                            )
                        self.assertLessEqual(
                            page.evaluate("document.documentElement.scrollWidth"), width
                        )
                        if dest := os.environ.get("DTOS_PLANNING_OUTPUT"):
                            page.screenshot(
                                path=str(
                                    Path(dest) / f"opportunity-{kind}-{width}.png"
                                ),
                                full_page=True,
                            )
                    page.locator("#op-d button[value=remove]").click()
                    page.get_by_text("No watched players", exact=False).wait_for()
                    page.goto(path + "?owner=other&position=QB&sort=price")
                    page.locator("#op-d summary").press("Enter")
                    page.locator("#op-d").get_by_role(
                        "link", name="Trade For", exact=True
                    ).click()
                    page.wait_for_url("**/trades/trade-for?**")
                    self.assertIn("asset_id=d", page.url)
                    page.locator("#trade-context").wait_for()
                    page.wait_for_function(
                        "history.state?.dtosTrade?.draft?.requiredIncomingAsset === 'd'"
                    )
                    self.assertEqual(helper.draft(page)["currentProposal"], original)
                    self.assertEqual(helper.draft(page)["protectedAssets"], ["b"])
                    self.assertEqual(
                        page.evaluate(
                            "history.state.dtosTrade.draft.requiredIncomingAsset"
                        ),
                        "d",
                    )
                    self.assertEqual(
                        page.evaluate("history.state.dtosTrade.draft.protectedAssets"),
                        ["b"],
                    )
                    page.locator("#dtos-back").click()
                    page.wait_for_url("**/market/opportunities?**")
                    self.assertIn("position=QB", page.url)
                    page.wait_for_selector("#op-d details[open]")
                league = ed.data["league"]
                league["status"] = "in_season"
                rules = league.setdefault("settings", {})
                rules.update(trade_deadline=1, last_scored_leg=1, disable_trades=0)
                page.goto(path + "?owner=other&position=QB&sort=price")
                page.get_by_text("You can still explore deals", exact=False).wait_for()
                page.locator("#op-d").get_by_role("link", name="Trade For", exact=True).click()
                page.wait_for_url("**/trades/trade-for?**")
                self.assertIn("asset_id=d", page.url)
                page.wait_for_function(
                    "history.state?.dtosTrade?.draft?.requiredIncomingAsset === 'd'"
                )
                rules["disable_trades"] = 1
                page.goto(path + "?owner=other&position=QB&sort=price")
                target = page.locator("#op-d")
                target.get_by_role("link", name="Open Calculator").wait_for()
                self.assertEqual(target.get_by_role("link", name="Trade For", exact=True).count(), 0)
                self.assertFalse(
                    [
                        t
                        for t in requests
                        if t[0] == "POST" and t[1] != "/market/opportunities/watch"
                    ]
                )
                self.assertEqual(errors, [])
                self.assertEqual(before, ed.state())
            finally:
                browser.close()
