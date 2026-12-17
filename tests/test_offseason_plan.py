"""Offseason decisions, matched input controls and disposable account boundaries."""

from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from services import offseason_plan as plan
from services import value_archive
from tests import test_franchise_value as value
from tests import test_market_opportunities as opportunities
from tests import test_scenario_planner as scenario_tests


def assessment(window="Contender", needs=(), depth=(), surplus=(), starters=()):
    positions = {p: {"conclusion_state": "current", "comparisons_supported": True}
                 for p in ("QB", "WR", "RB", "TE", "K", "DEF")}
    for p in surplus:
        positions[p]["surplus_assets"] = [{"player_id": "1d"}]
    positions["QB"]["strength"] = "QB" not in needs
    return dict(window=SimpleNamespace(classification=SimpleNamespace(value=window)), needs=list(needs),
                depth=list(depth), surplus=list(surplus), positions=positions, starters=starters, state="current")


def prepared(n=10, *, best=False):
    data = value.fixture(n, best)
    native = data["players"]
    for team in data["teams"]:
        for p in team["players"]:
            native[p["id"]] = dict(player_id=p["id"], full_name=p["name"], position=p["position"],
                                   fantasy_positions=[p["position"]], birth_date="1996-01-10")
    new = dict(id="1d", name="Reserve Receiver with a long surname across many characters", position="WR", roster_slot="Bench")
    data["teams"][0]["players"].append(new)
    native["1d"] = dict(player_id="1d", fantasy_positions=["WR"], position="WR")
    data["league"]["sport"] = "nfl"
    data["league"]["settings"].update(taxi_slots=2, reserve_slots=1)
    data["drafts"] = []
    return data


def context(data, own=None):
    rid = 1
    remaining = {team["roster_id"]: team for team in data["teams"]}
    me = own or assessment(needs=("QB",), surplus=("WR",), starters=("1a",))
    peer = assessment(depth=("WR",))
    return dict(rid=rid, team=remaining[rid], teams=remaining, league=data["league"], week=data["week"],
                goal="WIN NOW", playoffs=dict(qualifiers=set(), kind=None),
                assessment={rid: me, 2: peer})


def portfolio():
    return dict(assets=[
        dict(pid="1a", name="Starting QB", pos="QB", role="Starter", value=0, owner="Club 1"),
        dict(pid="1d", name="Reserve Receiver", pos="WR", role="Consider moving", value=60, owner="Club 1"),
        dict(pid="2a", name="Peer QB", pos="QB", role="Monitor", value=0, owner="Club 2"),
        dict(pid="3a", name="Other QB", pos="QB", role="Monitor", value=None, owner="Club 3"),
    ])


def exact(year, round_no, slot, priced=40):
    return dict(key=(year, round_no, slot), owned=True, original=f"Club {slot}", holder="Club 1", slot=None,
                tier="Mid estimate", path=f"/picks/PICK-{year}-R{round_no}-ORIG{slot}", value=priced,
                basis="Market", movement="No recorded change")


def model(data, ctx, *, picks=(), choices=None, rookie=None):
    return plan.build(data, ctx, ctx["assessment"][1], picks, portfolio(),
                      rookie or dict(status=None), None, choices or {})


class PlanEvidence(TestCase):
    def test_direction_respects_independent_strategy_and_supported_replacement(self):
        data = prepared()
        ctx = context(data, assessment(window="Elite Contender", starters=("1a",)))
        data["league"]["roster_positions"] = ["QB", "BN"]
        before = model(data, ctx)
        self.assertEqual("Compete while preparing a replacement", before["direction"])
        self.assertEqual(["QB"], before["structure"]["one"]["open"])
        data["teams"][0]["players"][3]["position"] = "QB"
        data["players"]["1d"]["fantasy_positions"] = ["QB"]
        next_ = model(data, ctx)
        self.assertEqual([], next_["structure"]["one"]["open"])
        self.assertEqual("Consider a championship push", next_["direction"])
        ctx["goal"] = "REBUILD"
        self.assertEqual("WIN NOW", model(data, ctx)["goal"])
        self.assertEqual("REBUILD", ctx["goal"])
        self.assertEqual("REBUILD", plan.direction(assessment(window="Rebuilding"), None)[1])
        self.assertEqual("RETOOL", plan.direction(assessment(window="Re-tooling"), None)[1])

    def test_formats_zero_and_missing_prices_and_protection_leave_market_unchanged(self):
        for n, best in [(10, False), (12, False), (10, True)]:
            with self.subTest(teams=n, best_ball=best):
                data = prepared(n, best=best)
                ctx = context(data)
                before = deepcopy(data)
                initial = model(data, ctx)
                revised = model(data, ctx, choices={"player:1d": {"state": "protect"}})
                self.assertEqual((0, None), tuple(row["value"] for row in initial["targets"]))
                self.assertEqual([r["value"] for r in initial["targets"]], [r["value"] for r in revised["targets"]])
                self.assertEqual({"Starter", "Taxi", "IR", "Bench"}, {p["role"] for p in revised["players"]})
                first = next(p for p in initial["players"] if p["pid"] == "1d")
                next_ = next(p for p in revised["players"] if p["pid"] == "1d")
                self.assertEqual((60, 60), (first["value"], next_["value"]))
                self.assertEqual("Protect", next_["label"])
                self.assertEqual("Shop" if not best else "Review", first["label"])
                self.assertEqual([(2, "Club 2", "coverage", None)] if not best else [], first["peers"])
                self.assertEqual(data, before)

    def test_playoffs_draft_unconfirmed_and_future_trades(self):
        data = prepared()
        ctx = context(data)
        with patch.object(plan, "playoff_week", return_value={"state": "confirmed", "week": 14, "href": "/matchups?week=14"}):
            data["league"]["status"] = "post_season"
            data["league"]["settings"]["last_scored_leg"] = 13
            ctx["week"] = data["week"] = 14
            article = model(data, ctx)
            self.assertEqual("task:playoff", article["priorities"][0]["key"])
            self.assertEqual("future", article["window"][0])
            self.assertTrue(all(r["trade"] is None for r in article["targets"]))
        with patch.object(plan, "playoff_week", return_value={"state": "eliminated", "week": 14}):
            self.assertEqual("eliminated", model(data, ctx)["phase"][0])
        with patch.object(plan, "playoff_week", return_value=None):
            self.assertEqual("postseason", model(data, ctx)["phase"][0])
        data["league"]["status"] = "pre_draft"
        data["roster_observed_ms"] = 1_771_000_000_000
        data["players"]["not-yet-owned"] = {"player_id": "not-yet-owned"}
        draft = dict(status="drafting", progress=True, latest_pick_ms=1_771_000_000_100,
                     picks=[dict(roster_id=1, player_id="not-yet-owned")])
        active = model(data, ctx, rookie=draft)
        self.assertEqual("draft", active["phase"][0])
        self.assertEqual("task:draft", active["priorities"][0]["key"])
        self.assertEqual(1, active["capacity"]["draft_pending"])
        self.assertEqual("unknown", active["window"][0])

    def test_confirmed_capacity_resolution_and_historical_dismissal(self):
        data = prepared(12)
        ctx = context(data)
        data["league"]["roster_positions"] = ["QB"]
        first = model(data, ctx)
        self.assertEqual(-1, first["capacity"]["room"])
        cap = first["priorities"][0]
        self.assertEqual("task:capacity", cap["key"])
        prefs = {cap["key"]: {"state": "dismissed", "condition": cap["condition"]}}
        self.assertEqual("dismissed", model(data, ctx, choices=prefs)["priorities"][0]["state"])
        data["league"]["roster_positions"] += ["BN"]
        resolved = next(p for p in model(data, ctx, choices=prefs)["priorities"] if p["key"] == cap["key"])
        self.assertEqual(("resolved", "dismissed"), (resolved["state"], resolved["previous"]))
        data["league"]["roster_positions"] = ["IR"]
        finished = {cap["key"]: {"state": "done", "condition": cap["condition"]}}
        self.assertEqual("reopened", model(data, ctx, choices=finished)["priorities"][0]["state"])

    def test_exact_draft_flexibility_changes_without_using_price_or_tier(self):
        data = prepared()
        ctx = context(data)
        picks = [exact(2027, 4, 1, 0), exact(2028, 3, 8)]
        complete = dict(before=[list(row["key"]) for row in picks], seasons=[2027, 2028], complete=True)
        with patch.object(plan, "future_pick_inventory", return_value=complete), patch.object(plan, "inventory_baseline", return_value=complete):
            before = model(data, ctx, picks=picks)
        self.assertIn("task:first", {row["key"] for row in before["priorities"]})
        pick = exact(2027, 1, 2, 250)
        complete["before"].append(list(pick["key"]))
        picks.append(pick)
        with patch.object(plan, "future_pick_inventory", return_value=complete), patch.object(plan, "inventory_baseline", return_value=complete):
            after = model(data, ctx, picks=picks, choices={"pick:2027:1:2": {"state": "protect"}})
        first = after["draft"][-1]
        self.assertEqual(("Protect", "pick:2027:1:2", 250), (first["label"], first["pref_key"], first["value"]))
        self.assertIn("either of the next two", first["cost"])
        self.assertNotIn("task:first", {row["key"] for row in after["priorities"]})
        self.assertEqual("2027-R1-2", plan.trade_key(first["pref_key"]))
        comparison = plan.scenario_priority_effect(
            dict(room=-1, structure=before["structure"]), dict(room=0, structure=after["structure"]))
        self.assertEqual(2, len(comparison))
        self.assertIn("first-round option", comparison[1])
        self.assertIn("without a first", plan.scenario_priority_effect(
            dict(room=0, structure=after["structure"]), dict(room=0, structure=before["structure"]))[0])

    def test_target_eligibility_exact_identity_transfer_and_ownership_conflict(self):
        data = prepared()
        fields = dict(offseason_player="2a", offseason_side="receive", offseason_partner="2")
        self.assertEqual("player:2a", plan.scenario_focus(data, 1, fields)["asset"])
        self.assertIsNone(plan.scenario_focus(data, 1, dict(fields, offseason_partner="3")))
        data["teams"][0]["players"].append(data["teams"][1]["players"][0])
        self.assertIsNone(plan.scenario_focus(data, 1, fields))
        ctx = context(data)
        self.assertEqual(["3a"], [r["pid"] for r in model(data, ctx)["targets"]])
        self.assertIsNone(model(data, ctx)["capacity"]["room"])
        no_peers = dict(assets=[p for p in portfolio()["assets"] if p["role"] != "Monitor"])
        fallback = plan.build(data, ctx, ctx["assessment"][1], [], no_peers, {"status": None}, None, {})
        self.assertEqual("/teams/1#positional-depth", fallback["priorities"][0]["href"])

    def test_compatible_history_dated_market_and_no_trade_attribution(self):
        data = prepared()
        endpoints = [value.capture(data, i=0), value.capture(data, i=1, prices={"1a": 125})]
        data["value_observed_at"] = endpoints[-1]["at"]
        stored = SimpleNamespace(history=lambda *_: list(map(value_archive.header, endpoints)),
                                 detail=lambda h: next(s for s in endpoints if s["at"] == h["at"]))
        found = plan.progress(data, 1, stored)
        self.assertEqual((180, 205), (found["start_value"], found["end_value"]))
        self.assertEqual((25, 0, 0), tuple(found["movement"][k] for k in ("held_players", "held_picks", "residual")))
        self.assertEqual([], found["added"])
        endpoints[-1]["teams"]["1"]["owner"] = "other manager"
        self.assertIsNone(plan.progress(data, 1, stored))


class PrivateOffseason(TestCase):
    def setUp(self):
        self.fixture = scenario_tests.PrivatePlans()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.client, self.editor = self.fixture.client, self.fixture.ed

    def test_saved_choices_require_explicit_write_and_are_private(self):
        url = plan.PLAN
        page = self.client.get(url)
        self.assertEqual(page.status_code, 200, page.text[-500:])
        data = opportunities.Form(page.text).fields
        data.update(choice="player:a", state="protect", condition="", revision="0")
        api = "/api/offseason-plan/protections?binding=" + data["binding"]
        self.assertEqual(self.client.get(api).json()["assets"], [])
        endpoint = "/front-offices/planning/preferences"
        self.assertEqual(self.client.post(endpoint, data=dict(data, csrf_token="wrong")).status_code, 403)
        self.assertEqual(self.client.post(endpoint, data=dict(data, choice="player:c")).status_code, 409)
        response = self.client.post(endpoint, data=data, follow_redirects=False)
        self.assertEqual(response.status_code, 303, response.text[-500:])
        self.assertEqual(self.client.get(api).json()["assets"], ["a"])
        self.assertEqual(self.client.post(endpoint, data=data).status_code, 409)
        self.editor.use_account("account-b")
        self.assertNotIn("a", self.client.get(api).json().get("assets", []))
        self.editor.use_account("account-a")
        self.assertEqual(self.client.get(api).json()["assets"], ["a"])
        restored = self.client.post(endpoint, data=dict(data, revision="1", state="restore"), follow_redirects=False)
        self.assertEqual(restored.status_code, 303)
        self.assertEqual(self.client.get(api).json()["assets"], [])
        self.assertEqual(self.editor.data["teams"], self.fixture.baseline)

    def test_exact_scenario_player_selection_never_writes_on_open(self):
        path = plan.SCENARIO + "?offseason_player=c&offseason_partner=2&offseason_side=receive"
        draft = self.client.get(path)
        self.assertEqual(draft.status_code, 200)
        self.assertIn("From Offseason Plan", draft.text)
        self.assertIn("No plans saved yet", self.client.get(plan.SCENARIO).text)
        fields = opportunities.Form(draft.text).fields
        fields.update(op="create", goal="BALANCED", name="Target test")
        created = self.client.post(plan.SCENARIO, data=fields, follow_redirects=False)
        self.assertEqual(created.status_code, 303, created.text[-500:])
        self.assertIn("offseason_player=c", created.headers["Location"])
        open_ = self.client.get(created.headers["Location"])
        self.assertIn('name="get" value="player:c" checked', open_.text)
        self.assertNotIn("Move history", self.client.get(created.headers["Location"].split("&")[0]).text)
        self.assertEqual(self.editor.data["teams"], self.fixture.baseline)

    def test_mobile_plan_choices_and_explicit_protection_handoff(self):
        from playwright.sync_api import sync_playwright
        from tools.validation.browser_runtime import launch_chromium

        helper, fixture = self.fixture.helper, self.fixture.f
        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                page, requests, _, _, errors = helper.page(browser, fixture, 320, 620)
                page.goto(helper.origin + plan.PLAN)
                page.get_by_role("heading", name="Offseason overview").wait_for()
                section = page.locator("details[id^=offseason-players-]").filter(has=page.locator('details[id="player:a"]'))
                section.locator(":scope > summary").press("Enter")
                row = page.locator('details[id="player:a"]')
                row.locator("summary").first.press("Enter")
                self.assertTrue(row.evaluate("node => node.open"))
                for w in (320, 390, 430, 1280):
                    page.set_viewport_size({"width": w, "height": 720})
                    self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth"), w)
                with page.expect_response(lambda r: r.url.endswith("/front-offices/planning/preferences")) as saved:
                    row.get_by_role("combobox", name="Planning choice").select_option("protect")
                    row.get_by_role("button", name="Save choice").click()
                self.assertIn(saved.value.status, (200, 303))
                page.get_by_text("Planning choice saved.").wait_for()
                self.assertTrue(page.locator('details[id="player:a"]').evaluate("node => node.open"))
                before = len(requests)
                page.get_by_role("link", name="Set up a trade search").click()
                control = page.get_by_role("button", name="Load offseason protections for this search")
                page.wait_for_function("""() => {
                    const scope = document.querySelector('meta[name=dtos-navigation-scope]')?.content;
                    return scope && sessionStorage.getItem('dtos-trade-workspace:' + scope)
                        && !document.querySelector('#trade-offseason-protect')?.disabled;
                }""")
                self.assertFalse([r for r in requests[before:] if "/offseason-plan/protections" in r[1] or r[0] == "POST"])
                before_import = helper.draft(page)
                control.click()
                page.get_by_role("button", name="Remove offseason protection", exact=False).first.wait_for()
                self.assertEqual(before_import, helper.draft(page))
                self.assertFalse([r for r in requests[before:] if r[0] == "POST"])
                page.select_option("#trade-strategy", "REBUILD")
                with page.expect_response(lambda r: r.url.endswith("/api/trades/generate") and r.request.method == "POST") as result:
                    page.locator("#trade-find").click()
                self.assertEqual(result.value.request.post_data_json["protected_assets"], ["a"])
                self.assertEqual(result.value.status, 200)
                page.locator("#dtos-back").click()
                page.get_by_role("heading", name="Offseason overview").wait_for()
                self.assertTrue(page.locator('details[id="player:a"]').evaluate("node => node.open"))
                self.assertFalse(errors, errors)
            finally:
                browser.close()
