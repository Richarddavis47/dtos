"""Independent connected-ownership controls and authenticated, disposable HTTP journeys."""

import os
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tests import (
    test_franchise_value as portfolio,
    test_market_opportunities as opportunities,
)
from services import franchise_value as fv
from services.scenario_planner import Preview
from components.scenarios import PATH
from components.franchise_value import standings
from src.core.intelligence.scenario_impact import optimal
from src.core.accounts.scenarios import Conflict


def trade(a, b, other="2"):
    return dict(kind="trade", give=["player:" + a], get=["player:" + b], other=other)


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.data = portfolio.fixture()
        self.prices = {"1a": 100, "2a": 300, "3a": 200}
        self.start = deepcopy(self.data)

    def sim(self, custom=None):
        snap = portfolio.capture(self.data, prices=self.prices)
        with patch.object(fv, "snapshot", return_value=snap):
            return Preview(
                self.data, 1, custom=custom, method="Absolute Slot" if custom else ""
            )

    def test_connected_trade_both_sides_and_reacquisition(self):
        sim = self.sim()
        report = sim.plan(
            "Run",
            "WIN NOW",
            [trade("1a", "2a"), trade("2a", "3a", "3"), trade("3a", "1a")],
        )
        self.assertEqual(report["first"]["total"], 150)
        self.assertEqual(
            [(r["after"]["total"], r["after"]["rank"]) for r in report["steps"]],
            [(350, 1), (250, 2), (150, 3)],
        )
        self.assertEqual(fv.measure(sim.s, "2"), 250)
        self.assertEqual(fv.measure(sim.s, "3"), 350)
        self.assertEqual(report["last"]["total"], 150)
        self.assertEqual(self.data, self.start)

    def test_percentages_use_endpoints_and_concentration_uses_shares(self):
        from components.scenarios import summary

        for moves, expected in [
            ([trade("1a", "2a"), trade("2a", "3a", "3")], "+66.7%"),
            ([trade("1a", "2b")], "-33.3%"),
            ([trade("1a", "2a"), trade("2a", "1a")], "+0.0%"),
        ]:
            report = self.sim().plan("Alternatives", "BALANCED", moves)
            self.assertIn(expected, summary(report))
            self.assertEqual(report["last"]["top"], 100)
        self.data["teams"][0]["players"].append(
            dict(id="more", name="Fourth", position="K", roster_slot="Bench")
        )
        self.prices.update({"more": 25, "1c": 25})
        self.assertEqual(self.sim().report(True)["top"], 87.5)
        self.prices.update({k: 0 for k in ["1a", "1b", "1c", "more"]})
        report = self.sim().plan("Zero", "BALANCED", [trade("1a", "2a")])
        self.assertIsNone(report["first"]["top"])
        self.assertNotIn("%", summary(report))

    def test_removed_or_changed_dependency_and_double_spend(self):
        chain = trade("2a", "3a", "3")
        for prefix in ([], [trade("1a", "2b")]):
            result = self.sim().plan(
                "Edit",
                "BALANCED",
                [*prefix, chain, dict(kind="drop", give=["player:1c"])],
            )
            self.assertIn("error", result["steps"][-2])
            self.assertEqual(result["steps"][-1]["change"], 0)
        s = self.sim()
        s.advance(trade("1a", "2a"))
        with self.assertRaises(Conflict):
            s.apply(trade("1a", "2b"))
        with self.assertRaises(Conflict):
            s.apply(trade("1b", "2a"))
        with self.assertRaises(Conflict):
            s.apply(
                dict(kind="trade", give=["player:1b"] * 2, get=["player:2c"], other="2")
            )

    def test_independent_custom_zero_missing_and_no_projection(self):
        custom = {"player:1a": 400, "player:2a": 100, "player:1b": 50, "player:1c": 0}
        result = self.sim(custom).plan("Test", "RETOOL", [trade("1a", "2a")])
        self.assertEqual(
            (
                result["first"]["custom"],
                result["last"]["custom"],
                result["steps"][0]["change"],
            ),
            (450, 150, 200),
        )
        self.assertIsNone(result["last"]["lineup"])
        self.prices["2a"] = None
        result = self.sim().plan("Test", "REBUILD", [trade("1a", "2a")])
        self.assertEqual(result["last"]["priced"], [50, 2, 3, False])
        self.assertIsNone(result["steps"][0]["change"])
        self.assertIsNone(result["last"]["share"])
        self.assertIsNone(result["last"]["rank"])

    def test_calendar_and_closed_trade(self):
        self.data["league"]["status"] = "post_season"
        self.data["league"]["settings"]["last_scored_leg"] = 13
        self.data["week"] = 14
        report = self.sim().plan("Later", "REBUILD", [trade("1a", "2a")])
        self.assertIn("deadline has passed", report["steps"][0]["note"])
        self.assertEqual(report["last"]["total"], 350)
        old = self.sim().plan("Old", "REBUILD", [])
        self.data["league"]["scoring_settings"]["rec"] = 0.5
        self.assertIn("rules", self.sim().changes(old))
        self.prices["1a"] = 110
        self.assertIn("prices", self.sim().changes(old))

    def test_capacity_swap_ir_add_drop_and_eligibility(self):
        self.data["league"]["roster_positions"] = ["QB"]
        self.data["league"]["settings"]["reserve_slots"] = 2
        self.data["players_fetched_at"] = datetime.now(timezone.utc).isoformat()
        self.data["players"].update(
            x={"position": "WR", "full_name": "Unrostered"},
            **{"1a": dict(player_id="1a", injury_status=None, status="Active")},
        )
        sim = self.sim()
        self.assertEqual(sim.report()["room"], 0)
        with self.assertRaisesRegex(Conflict, "does not qualify"):
            sim.apply(dict(kind="ir", give=["player:1a"]))
        sim.advance(dict(kind="add", get=["player:x"]))
        self.assertEqual(sim.report()["room"], -1)
        sim.advance(dict(kind="drop", give=["player:x"]))
        sim.advance(dict(kind="swap", give=["player:1a"], get=["player:x"]))
        self.assertNotIn("player:1a", sim.held)
        self.assertEqual(sim.report()["room"], 0)
        self.data["league"]["settings"]["disable_adds"] = 1
        with self.assertRaises(Conflict):
            self.sim().apply(dict(kind="add", get=["player:x"]))

    def test_exact_pick_intention_conversion_and_no_reuse(self):
        pick = "pick:2027:1:2"
        self.data["pick_ledger"] = [
            dict(year=2027, round=1, original_roster_id=2, current_owner_id=2)
        ]
        self.data["players_fetched_at"] = datetime.now(timezone.utc).isoformat()
        self.data["rookie_index"] = {"2027": ["x"]}
        self.data["players"]["x"] = dict(
            player_id="x",
            rookie_year=2027,
            full_name="Rookie",
            position="WR",
            years_exp=0,
        )
        s = self.sim()
        acquire = trade("1a", "2b")
        acquire["get"].append(pick)
        s.advance(acquire)
        self.assertIn("Club 2", s.teams["1"]["assets"][pick]["name"])
        s.advance(dict(kind="reserve", give=[pick], position="RB"))
        self.assertEqual(s.reserved[pick], "RB")
        s.advance(dict(kind="draft", give=[pick], get=["player:x"]))
        self.assertNotIn(pick, s.held)
        self.assertNotIn(pick, s.reserved)
        self.assertEqual(s.held["player:x"], "1")
        with self.assertRaises(Conflict):
            s.apply(dict(kind="trade", give=[pick], get=["player:2a"], other="2"))
        self.assertEqual(self.data["pick_ledger"][0]["current_owner_id"], 2)

    def test_reused_optimizer_flex_and_superflex(self):
        for slots, points in [
            (["QB", "FLEX", "FLEX", "SUPER_FLEX"], 53),
            (["QB", "FLEX", "K", "DEF"], 35),
        ]:
            rows = {}
            assets = {}
            for k, pos, n in [
                ("a", "QB", 24),
                ("b", "QB", 11),
                ("c", "RB", 10),
                ("d", "TE", 8),
                ("e", "K", 3),
                ("f", "DEF", -2),
            ]:
                assets["player:" + k] = dict(name=k, role="Bench")
                rows[k] = dict(
                    position=pos,
                    canonical_projection=n,
                    availability="active",
                    source_timestamp=datetime.now(timezone.utc).isoformat(),
                )
            week = {"players": rows}
            result = optimal(
                assets, slots, 1, week, [], lambda pid: {"status": "Active"}
            )
            self.assertEqual(result["points"], points)
            self.assertEqual(len(set(row[1] for row in result["starters"])), 4)
            rows["a"]["week"] = 2
            self.assertIsNone(
                optimal(assets, slots, 1, week, [], lambda pid: {"status": "Active"})[
                    "points"
                ]
            )

    def test_prepared_projection_with_real_scoring(self):
        from tests import test_trade_actionable_week as week

        for sf in (True, False):
            f = week.ActionableTradeWeekTests.fixture(self, superflex=sf)
            s = Preview(f.data, 1, f.f.reader)
            folded = s.plan("Run", "WIN NOW", [trade(week.BIJAN, week.BURROW)])
            self.assertEqual(
                folded["first"]["lineup"], 45 if sf else 42, folded["first"]["weekly"]
            )
            self.assertEqual(folded["last"]["lineup"], 35 if sf else 30)
            self.assertEqual(folded["steps"][0]["gain"], -10 if sf else -12)
            self.assertEqual(f.data["teams"][0]["players"][0]["id"], week.BIJAN)

    def test_manual_package_stays_limited(self):
        from tests import test_trade_package_adjustment as adjustment

        f = adjustment.TradePackageAdjustmentTests()
        self.addCleanup(f.doCleanups)
        f.setUp()
        f.data["pick_ledger"] = deepcopy(f.data["teams"][0]["picks_owned"])
        s = Preview(f.data, 1, f.projections)
        m = dict(
            kind="trade",
            other="2",
            give=["player:nix", "player:young", "pick:2028:3:1"],
            get=["player:burrow", "player:skattebo"],
        )
        with patch(
            "services.trade_intelligence.generate_proposals", side_effect=AssertionError
        ):
            assessment = s.trade_check(m, "WIN NOW", False)
        self.assertEqual(assessment["verdict"], "COUNTERPARTY LIMITED")
        self.assertNotIn("error", s.plan("Package", "WIN NOW", [m])["steps"][0])

    def test_current_and_historical_rank_wording(self):
        for n in (10, 12):
            data = portfolio.fixture(n, best=n == 10)
            a = portfolio.capture(data)
            first = standings([a], "1", {})
            self.assertIn(f"#1 of {n}", first)
            self.assertNotIn("No comparable rank yet", first)
            self.assertIn("Rank movement will appear", first)
            self.assertIn(
                "Rank unchanged", standings([a, portfolio.capture(data, 1)], "1", {})
            )
            b = portfolio.capture(data, 1, {"2a": 101})
            self.assertIn("Down 1", standings([a, b], "1", {}))
            self.assertIn("Up 1", standings([b, portfolio.capture(data, 2)], "1", {}))
            gap = standings([a, portfolio.capture(data, 1, {"2a": None})], "1", {})
            self.assertIn("Possible league rank", gap)
            self.assertNotIn("% of league value", gap)


class PrivatePlans(unittest.TestCase):
    def setUp(self):
        harness = opportunities.AccountJourneys()
        self.addCleanup(harness.doCleanups)
        self.helper, self.f = harness.fixture(True)
        self.ed = self.f.editor
        self.client = self.ed.client
        self.baseline = deepcopy(self.ed.data["teams"])

    def fields(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.text[-300:])
        return opportunities.Form(response.text).fields

    def create(self):
        r = self.client.post(
            PATH,
            data=dict(
                self.fields(PATH), op="create", name="First option", goal="WIN NOW"
            ),
            follow_redirects=False,
        )
        self.assertEqual(r.status_code, 303, r.text[-480:])
        return r.headers["location"]

    def test_private_save_update_undo_sign_in_conflicts_and_delete(self):
        path = self.create()
        edit = path + "&kind=trade&other=2"
        form = dict(
            self.fields(edit),
            op="move",
            kind="trade",
            give="player:a",
            get="player:c",
            other="2",
            index="0",
        )
        self.assertEqual(
            self.client.post(PATH, data=dict(form, csrf_token="wrong")).status_code, 403
        )
        r = self.client.post(PATH, data=form, follow_redirects=False)
        self.assertEqual(r.status_code, 303, r.text[-560:])
        self.assertEqual(self.client.post(PATH, data=form).status_code, 409)
        self.assertIn("Move history", self.client.get(path).text)
        self.ed.use_account("account-b")
        self.assertEqual(self.client.get(path).status_code, 403)
        self.assertNotIn("First option", self.client.get(PATH).text)
        self.assertEqual(
            self.client.post(
                PATH,
                data={
                    **self.fields(PATH),
                    "sid": form["sid"],
                    "revision": 2,
                    "op": "delete",
                    "confirm": "yes",
                },
            ).status_code,
            403,
        )
        self.ed.use_account("account-a")
        self.ed.tokens["account-a"] = self.ed.service.new_session("account-a")
        self.ed.use_account("account-a")
        self.assertIn("Move history", self.client.get(path).text)
        r = self.client.post(PATH, data=dict(self.fields(path), op="undo"))
        self.assertNotIn("Move history", r.text)
        self.assertEqual(r.status_code, 200)
        with patch.dict(
            self.ed.data["teams"][0], players=self.baseline[0]["players"][1:]
        ):
            self.assertIn("Saved results only", self.client.get(path).text)
        with patch.dict(self.ed.data["league"], league_id="other"):
            self.assertEqual(self.client.get(path).status_code, 403)
        self.client.post(PATH, data=dict(self.fields(path), op="delete", confirm="yes"))
        self.assertEqual(self.client.get(path).status_code, 403)
        self.assertEqual(self.ed.data["teams"], self.baseline)

    def test_planner_phone_http_import_trade_back_and_compare(self):
        from playwright.sync_api import sync_playwright
        from tools.validation.browser_runtime import launch_chromium
        from tests import test_offer_comparison_browser as trade_browser

        helper, f = self.helper, self.f
        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                page, requests, _, _, errors = helper.page(
                    SimpleNamespace(
                        new_page=lambda **kw: browser.new_page(has_touch=True, **kw)
                    ),
                    f,
                )
                page.set_default_timeout(7000)
                helper.ready(page)
                page.set_viewport_size({"width": 320, "height": 480})
                trade_browser.OfferComparisonBrowserTests.evaluate(
                    self, page, helper, "c"
                )
                original = helper.draft(page)["currentProposal"]

                def button(name):
                    return page.get_by_role("button", name=name, exact=True)

                def link(name):
                    return page.get_by_role("link", name=name, exact=True).first

                button("Add to scenario").first.tap()
                button("Start new scenario").click()
                page.locator(".sp-step").first.wait_for()
                self.assertIn(
                    "Original review", page.locator(".sp-step").first.inner_text()
                )
                button("Check both teams").click()
                page.get_by_text("Neutral trade review", exact=False).first.wait_for(
                    timeout=5000
                )
                link("All scenarios").click()
                for i in range(2):
                    page.locator("input[name=name]").fill(
                        "A very long planning name for the coming draft " + str(i)
                    )
                    button("Create scenario").click()
                    link("Add move").click()
                    page.check('input[name=give][value="player:a"]')
                    page.check('input[name=get][value="player:d"]')
                    button("Save move").click()
                    page.locator(".sp-step").first.wait_for()
                    link("All scenarios").click()
                page.locator("input[name=plan2]").wait_for()
                self.assertEqual(page.locator("input[name^=plan]").count(), 3)
                for checkbox in page.locator("input[name^=plan]").all():
                    checkbox.check()
                before = len(requests)
                button("Compare scenarios").click()
                page.locator(".sp-compare").wait_for()
                self.assertEqual(
                    page.locator(".sp-compare article, .sp-compare section").count(), 4
                )
                for kind in ("compare", "plan"):
                    for width, height in (
                        (320, 480),
                        (390, 844),
                        (430, 820),
                        (820, 430),
                        (1280, 850),
                    ):
                        page.set_viewport_size(dict(width=width, height=height))
                        self.assertEqual(
                            page.locator(".sp").evaluate(
                                "n=>getComputedStyle(n).maxWidth"
                            ),
                            "1080px",
                        )
                        self.assertLessEqual(
                            page.evaluate("document.documentElement.scrollWidth"), width
                        )
                        if dest := os.environ.get("DTOS_PLANNING_OUTPUT"):
                            page.screenshot(
                                path=str(Path(dest) / f"planner-{kind}-{width}.png"),
                                full_page=True,
                            )
                    page.locator(".sp summary").first.press("Enter")
                    self.assertTrue(
                        page.locator(".sp summary").first.evaluate(
                            "s=>s.parentElement.open"
                        )
                    )
                    if kind == "compare":
                        link("Open plan").click()
                self.assertFalse(
                    [
                        x
                        for x in requests[before:]
                        if "/api/trades/" in x[1] or "/sync" in x[1]
                    ]
                )
                self.assertTrue(
                    any(
                        x[1] == "/static/css/franchise-planning.css" and x[2] == 200
                        for x in requests
                    )
                )
                page.locator("#dtos-back").click()
                page.wait_for_url(lambda url: "plan2=" in url, timeout=7000)
                page.locator(".sp-compare").wait_for()
                self.assertEqual(
                    page.locator(".sp-compare article, .sp-compare section").count(), 4
                )
                page.goto(helper.origin + "/trades/create")
                helper.ready(page)
                self.assertEqual(helper.draft(page)["currentProposal"], original)
                self.assertFalse(errors)
            finally:
                browser.close()
        self.assertEqual(self.ed.data["teams"], self.baseline)
