"""No catalog identities, provider acquisition, or assumed injury odds."""
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
import unittest

from services.trade_exchange_candidates import ordered_swaps, reserve_upgrades
from services.trade_franchise import _vacated_role, assess
from services.trade_search_guidance import assessed_cost, search_guidance
from services.trade_search_policy import SearchFunnel
from src.ui.customer_experience import eastern_day, exact_time, readable_time


CLOCKS = {
    "2026-01-01T05:00:00Z": "Jan 1, 2026 · 12:00 AM EST",
    "2026-06-01T16:00:00Z": "Jun 1, 2026 · 12:00 PM EDT",
    "2026-01-01T04:59:00Z": "Dec 31, 2025 · 11:59 PM EST",
    "2026-03-08T06:59:00Z": "Mar 8, 2026 · 1:59 AM EST",
    "2026-03-08T07:00:00Z": "Mar 8, 2026 · 3:00 AM EDT",
    "2026-11-01T05:30:00Z": "Nov 1, 2026 · 1:30 AM EDT",
    "2026-11-01T06:30:00Z": "Nov 1, 2026 · 1:30 AM EST",
    "2027-07-01T00:00:00+02:00": "Jun 30, 2027 · 6:00 PM EDT",
    "2013-09-15T13:00:00-04:00": "Sep 15, 2013 · 1:00 PM EDT",
}


class EasternTests(unittest.TestCase):
    def test_instants_and_lock_order(self):
        for raw, label in CLOCKS.items():
            self.assertEqual(readable_time(raw), label)
            self.assertIn(f'datetime="{raw}"', exact_time(raw))
        a, b = [datetime.fromisoformat(key) for key in CLOCKS if key.startswith("2026-11")]
        self.assertLess(a, b)
        self.assertNotEqual(readable_time(a), readable_time(b))
        self.assertEqual(eastern_day("2026-01-01T04:59:00Z"), "2025-12-31")

    def test_calendar_and_unattributed_values(self):
        self.assertEqual(eastern_day("2026-01-01"), "2026-01-01")
        self.assertEqual(readable_time("2026-01-01"), "Jan 1, 2026")
        self.assertIn("timezone not recorded", exact_time("2026-07-01T10:00:00"))
        for invalid in ("2026-02-30T23:59:00Z", "missing", None):
            self.assertEqual(exact_time(invalid), "Time not recorded")

    def test_clock_in_non_eastern_browser(self):
        from playwright.sync_api import sync_playwright
        from tools.validation.browser_runtime import launch_chromium

        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True, args=["--no-sandbox"])
            try:
                page = browser.new_page(timezone_id="Asia/Tokyo")
                page.add_script_tag(path=str(Path(__file__).resolve().parents[1] / "static/js/eastern-time.js"))
                for value, expected in CLOCKS.items():
                    self.assertEqual(page.evaluate("x => window.dtosEasternTime(x)", value),
                                     expected.replace(" ·", ","))
                self.assertEqual(page.evaluate("dtosEasternTime('2026-01-01')"), "2026-01-01")
                self.assertEqual(page.evaluate("dtosEasternTime('2026-02-30T00:00:00Z')"), "Time not recorded")
                self.assertIn("timezone not recorded", page.evaluate("dtosEasternTime('2026-07-01T10:00')"))
            finally:
                browser.close()


def role(id_, price=200):
    return SimpleNamespace(asset_id=id_, trade_value=price, position="WR", kind="player")


def team(starter):
    return {"weekly": {1: {"available": True, "optimal": {"entries": [{"asset_id": starter}]}}}}


def bids(*, surplus=True, seller="b", active="a", available=True):
    first, second = role("2029-R2-8"), role("2029-R2-2")
    sale, target = role("a"), role("b", 400)
    buyer = team(active)
    buyer["weekly"][1]["available"] = available
    weeks = [{"baseline_projection": 5, "incoming_projection": 12}]
    sales = [{"asset_id": "a", "weeks": weeks}] if surplus else []
    return reserve_upgrades(sales, [{"asset_id": "b", "weeks": weeks}], buyer, team(seller),
                            {"a": sale}, {"b": target}, [first, second])


class DecisionTests(unittest.TestCase):
    def test_same_position_and_exact_pick(self):
        offers = bids(active="own")
        self.assertEqual([(s["asset_id"], t["asset_id"], k) for _, s, t, k in offers],
                         [("a", "b", "2029-R2-2")])

        # Even a short partner turn retains both complementary structures.
        score, sale, buy, pick = offers[0]
        original = [(score, sale, {"asset_id": "c"}, pick), (score, sale, buy, pick)]
        different_right = (score, sale, buy, "2029-R2-3")
        queue = list(ordered_swaps(original, [different_right, *offers]))
        self.assertEqual(queue[:2], original)
        self.assertEqual(queue, [*original, different_right])

    def test_spare_is_not_just_an_owned_asset(self):
        self.assertFalse(bids())
        self.assertFalse(bids(active="own", available=False))
        self.assertFalse(bids(active="own", surplus=False))
        self.assertTrue(bids(active="own", surplus=False, seller="other"))

    def test_role_requires_repeated_start_and_no_incoming_starter(self):
        full = {"pre": {"state": "complete"}, "post": {"state": "complete"}}
        week = dict(state="supported", left=["a"], entered=["c"], phases=full)
        weeks = {1: week, 2: week.copy()}
        self.assertEqual(_vacated_role(weeks, [role("a")], {"b": role("b")}), "WR")
        self.assertIsNone(_vacated_role(weeks, [role("a")], {"c": role("c")}))
        mixed = {1: dict(week, left=[], entered=["b"]), 2: week, 3: dict(week, state="provisional")}
        self.assertEqual(_vacated_role(mixed, [role("a")], {"b": role("b")}), "WR")
        for change in (dict(state="provisional", phases={}), dict(state="unavailable"),
                       dict(phases={**full, "post": {"state": "partial"}}), dict(left=[])):
            self.assertIsNone(_vacated_role({1: week, 2: dict(week, **change)}, [role("a")], {}))

    def test_rebuild_production_loss_and_compensation(self):
        def result(round_=3, material=True, goal="REBUILD"):
            ours = dict(manager_strategy=dict(strategy=goal),
                        production_evidence=dict(material_loss=material, mean_weekly_delta=-7.5),
                        future_capital=dict(received=[dict(year=2028, round=round_)]))
            return assess(ours, {}, ["WR"], {}, set(), {}, {"vacated_role": "WR"}, 2027)

        plan = result()
        self.assertTrue(plan["withhold"])
        self.assertIn("7.50", plan["reason"])
        self.assertIn(plan["next_step"], assessed_cost({"franchise_decision": plan}, "STRATEGICALLY POOR"))
        self.assertIsNone(result(1))
        self.assertIsNone(result(material=False))
        self.assertIsNone(result(goal="RETOOL"))

    def test_empty_example_is_one_bilateral_assessment_only(self):
        from tests.test_trade_search_guidance import assessment

        for cause in ("blocked", "filtered", "partial", "no_loss"):
            ev = assessment()
            ev["recommendation"] = "WORTH PURSUING"
            ev["dimensions"].update(confidence={"assessment": "HIGH"},
                                    counterparty_plausibility={"assessment": "LOW"})
            if cause == "partial":
                ev["personal_value_evidence"] = {"availability": "partial"}
            if cause != "no_loss":
                ev["dimensions"]["strategic_fit"]["partner"]["production_evidence"]["mean_weekly_delta"] = -6
            f = SearchFunnel(1)
            proposal = dict(active_roster_id=1, partner_roster_id=2, assets_sent=["a"], assets_received=["b"])
            self.assertFalse(f.assessed({"evaluation": ev, "proposal": proposal}, filtered=cause == "filtered"))
            example = search_guidance(f, [])["example"]
            if cause == "blocked":
                self.assertEqual(example, dict(sent=["a"], received=["b"], active_weekly=3.03829,
                                               partner_weekly=-6, partner=2, recommendation=False))
            else:
                self.assertIsNone(example)

    def test_rejected_example_can_be_read_without_another_request(self):
        from tests import test_trade_scout_state_browser as browser

        fixture = browser.ScoutWorkspaceStateBrowserTests()
        f = SearchFunnel(1)
        f.counts["evaluated"] = f.outcomes["partner"] = 1
        guide = search_guidance(f, [])
        guide["example"] = dict(sent=["player:a"], received=["player:x"], partner=2,
                                active_weekly=3.04, partner_weekly=-6, recommendation=False)
        response = dict(search_evidence=f.result(0), workflow="shop", results=[], markets=[], count=0,
                        search_guidance=guide, quiet_state="No bilateral recommendation in this search.")
        with fixture.page(320, api=lambda r, p: r.fulfill(json=response)) as (page, requests):
            fixture.ready(page, "/trades/shop?asset_id=player:a")
            page.locator("#trade-find").click()
            panel = page.locator(".tw-search-example")
            panel.locator("summary").press("Enter")
            self.assertIn("Do not send as shown. Give A for X.", panel.inner_text())
            self.assertIn("Partner would lose 6.00", panel.inner_text())
            self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), 320)
            self.assertEqual(len(requests), 1)
