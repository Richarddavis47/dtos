"""Independent arithmetic, boundaries and signed-in disposable manager journeys."""

import os
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from playwright.sync_api import sync_playwright

from components.front_office_planning import render, season, partner_history
from services import franchise_planning as planning, season_review
from services.planning_activity import events, patterns, acquisitions
from tests import test_roadmap_matchup_evidence as historical
from tests import test_pick_watch_and_roster_market as picks
from tests import test_offer_comparison_browser as comparison
from tests.test_season_performance import fixture
from tools.validation.browser_runtime import launch_chromium


def completed(directory):
    data, rows, service = historical.fixture(directory, historical.DAY)
    data["league"]["settings"]["num_teams"] = 2
    for team, row in zip(data["teams"], rows):
        team["players"] = [
            dict(
                id=pid,
                position=data["players"][pid]["position"],
                roster_slot="Starter",
                team="DAL",
            )
            for pid in row["starters"]
        ]
        for suffix, slot in [("b", "Bench"), ("i", "IR"), ("x", "Taxi")]:
            pid = str(team["roster_id"]) + suffix
            team["players"].append(
                dict(id=pid, position="QB", team="DAL", roster_slot=slot)
            )
            data["players"][pid] = dict(
                player_id=pid, position="QB", team="DAL", full_name="Alternative " + pid
            )
            row["players"].append(pid)
    data["season_matchups"] = historical.prepared(data, rows)
    historical.finish(data, rows)
    week = data["season_matchups"]["weeks"][str(historical.WEEK)]
    for i, row in enumerate(week["rows"]):
        values = [10, -2, 0, 4, 15, 90, 80] if i == 0 else [10, 3, 2, 1, 0, 0, 0]
        row.update(
            players_points=dict(zip(row["players"], values)),
            points=sum(values[:4]),
            starters_points=values[:4],
        )
    return data


def rookies():
    data = fixture()
    data["league"].update(league_id="A")
    data["drafts"] = [
        dict(
            league_id="A",
            draft_id="d",
            season="2026",
            settings={"player_type": 1},
            status="drafting",
        )
    ]
    data["players"] = {
        pid: dict(
            full_name="Prospect " + pid,
            position="WR",
            player_id=pid,
            rookie_year="2026",
        )
        for pid in ("a", "b", "c")
    }
    data["players"]["old"] = dict(player_id="old", position="QB", rookie_year="2025")
    data["players_fetched_at"] = datetime.now(timezone.utc).isoformat()
    data["rookie_index"] = planning.rookie_index(
        data["players"], 2026, {"season": "2026"}
    )
    data["active_draft_selections"] = {
        "d": [dict(pick_no=1, draft_id="d", roster_id=1, player_id="a")]
    }
    return data


class PlanningTests(unittest.TestCase):
    def test_hindsight_has_exact_eligible_snapshot_only(self):
        with tempfile.TemporaryDirectory() as directory:
            data = completed(directory)
            report = season_review.review(data, 2)
            self.assertEqual(len(report["opportunities"]), 1, report["gaps_by_reason"])
            move = report["opportunities"][0]
            self.assertEqual(
                (move["actual"], move["maximum"], move["gain"], move["score"]),
                (12, 29, 17, 16),
            )
            self.assertTrue(move["flip"])
            self.assertIsNone(move["forecast_gain"])
            self.assertEqual(report["positions"]["QB"]["points"], 8)
            self.assertEqual(report["positions"]["QB"]["peer"], 13)
            data["teams"][0]["players"] = []
            self.assertEqual(
                season_review.review(data, 2)["opportunities"][0]["maximum"], 29
            )
            row = data["season_matchups"]["weeks"][str(historical.WEEK)]["rows"][0]
            row["players"].remove("2b")
            self.assertFalse(season_review.review(data, 2)["opportunities"])
            row["players"].append("2b")
            row["custom_points"] = 0
            report = season_review.review(data, 2)
            self.assertEqual(report["average"], 0)
            self.assertFalse(report["opportunities"])
            self.assertIn(
                "official score", season(data, planning.league_context(data, 2), {})
            )

    def test_completion_corrections_gaps_best_ball_and_rollover(self):
        data = fixture()
        result = season_review.review(data, 1)
        self.assertEqual(
            (result["low"]["points"], result["average"], result["high"]["points"]),
            (-2, 12, 30),
        )
        self.assertEqual(result["peer_record"]["wins"], 2)
        self.assertFalse(result["opportunities"])
        data["season_matchups"]["weeks"]["1"]["rows"][0]["points"] = 8
        self.assertEqual(season_review.review(data, 1)["average"], 14)
        del data["season_matchups"]["weeks"]["1"]
        data["league"]["settings"]["best_ball"] = 1
        result = season_review.review(data, 1)
        self.assertTrue(result["automatic"])
        self.assertEqual(result["missing"], [1])
        self.assertIn("automatically", render(data, 1, "", None, {"view": "season"}))
        data["league"]["season"] = "2027"
        self.assertIsNone(season_review.review(data, 1)["average"])

    def test_archive_requires_predecessor_and_keeps_zero(self):
        data = fixture()
        data["league"]["previous_league_id"] = "prior"
        records = [
            dict(
                season=2025,
                payload=dict(
                    sleeper_season_league_id="prior", previous_league_id="unknown"
                ),
            )
        ]
        with patch(
            "services.history.history_records", return_value={"records": records}
        ):
            self.assertEqual(season_review.archives(data), [2025])
            with patch(
                "services.history.season_archive_section",
                side_effect=[
                    {"standings": [dict(roster_id=1, rank=2)]},
                    {
                        "weeks": [
                            dict(
                                week=1,
                                matchups=[
                                    dict(
                                        postseason=False,
                                        teams=[dict(roster_id=1, score=0)],
                                    )
                                ],
                            )
                        ]
                    },
                ],
            ):
                old = season_review.archived_review(data, 1, 2025)
                self.assertEqual(old["average"], 0)
                self.assertEqual(old["team"]["rank"], 2)
            data["league"]["previous_league_id"] = "other"
            self.assertEqual(season_review.archives(data), [])

    def test_observed_franchise_not_owner_and_package_boundaries(self):
        data = fixture()
        data["players"] = {
            "p": dict(birth_date="2002-02-01", full_name="Observed Player"),
            "b": dict(full_name="Outgoing"),
        }
        trade = dict(
            type="trade",
            transaction_id="t",
            status="complete",
            status_updated=1767312000000,
            roster_ids=[1, 2],
            adds={"p": 1, "b": 2},
            drops={"p": 2, "b": 1},
            draft_picks=[
                dict(
                    season="2028", round=1, roster_id=2, previous_owner_id=1, owner_id=2
                )
            ],
        )
        data["season_transactions"] = {
            "1": [
                trade,
                deepcopy(trade),
                dict(trade, transaction_id="other", league_id="B"),
            ],
            "3": [
                dict(
                    type="drop",
                    transaction_id="d",
                    status="complete",
                    roster_ids=[1],
                    drops={"p": 1},
                )
            ],
        }
        history = events(data)
        pattern = patterns(data, history, 1)
        self.assertEqual(
            (pattern["count"], pattern["firsts"]["out"], pattern["median"]), (1, 1, 3)
        )
        self.assertEqual(pattern["ages"]["under 25"], 1)
        data["teams"][0]["owner_id"] = "replacement"
        result = acquisitions(
            data,
            1,
            {
                "rostered": {
                    1: {"p": (5, False)},
                    2: {"p": (-1, True)},
                    3: {"p": (20, True)},
                    4: {"p": (90, True)},
                }
            },
        )
        self.assertIn("Outgoing", result[0]["cost"])
        self.assertIn("2028 Round 1", result[0]["cost"])
        self.assertEqual(result[0]["players"][0]["starter_points"], -1)
        self.assertIn(
            "different managers", partner_history({"patterns": {1: pattern}}, 1)
        )
        data["season_transactions"]["1"].append(dict(trade, status="pending"))
        self.assertFalse(patterns(data, events(data), 1))

    def test_ten_team_exact_capital_and_ownership_changes(self):
        data = picks.pick_fixture()
        pick = planning.capital(data, 1)[0]
        self.assertFalse(pick["owned"])
        self.assertEqual(pick["value"], 266)
        self.assertIn("Early → Late", pick["movement"])
        self.assertIn("ORIG1", pick["path"])
        for row in data["pick_ledger"]:
            if (row["season"], row["round"], row["original_roster_id"]) == pick["key"]:
                row["current_owner_id"] = 1
        self.assertTrue(planning.capital(data, 1)[0]["owned"])
        data["market_data"] = {}
        self.assertIsNone(planning.capital(data, 1)[0]["value"])

    def test_partial_live_completed_and_unknown_class(self):
        data = rookies()
        personal = {"order": ["player:a", "player:b", "player:old", "player:c"]}
        with patch(
            "services.franchise_planning.cached_market_facts",
            return_value={
                "b": SimpleNamespace(value=0),
                "c": SimpleNamespace(value=35),
            },
        ):
            room = planning.draft_room(data, personal)
            self.assertEqual(
                [
                    (r["pid"], r["value"], r["neutral"], r["personal"])
                    for r in room["rookies"]
                ],
                [("c", 35, 1, 4), ("b", 0, 2, 2)],
            )
            self.assertTrue(room["progress"])
            self.assertIsNone(planning.draft_room(data, None)["rookies"][0]["personal"])
            data["active_draft_selections"]["d"][0]["pick_no"] = 2
            self.assertFalse(planning.draft_room(data, None)["progress"])
            data["drafts"][0]["status"] = "complete"
            data["draft_picks"] = data["active_draft_selections"]["d"]
            self.assertFalse(planning.draft_room(data, personal)["rookies"])
            data["drafts"][0].update(status="pre_draft", season="2027")
            self.assertFalse(planning.draft_room(data, personal)["rookies"])
            data["league"]["league_id"] = "another"
            self.assertIsNone(planning.draft_room(data, personal)["status"])

    def test_league_sizes_median_and_excluded_clocks(self):
        for count, slots in [(10, ["QB", "SUPER_FLEX"]), (12, ["QB", "K", "DEF"])]:
            data = fixture()
            data["league"].update(roster_positions=slots + ["BN"])
            data["league"]["settings"].update(
                num_teams=count, league_average_match=1, trade_deadline=3
            )
            data.update(
                week=5,
                teams=[
                    dict(
                        roster_id=i,
                        team_name=f"Club {i}",
                        wins=4,
                        losses=4,
                        ties=0,
                        points_for=100 + i,
                        points_against=120,
                    )
                    for i in range(1, count + 1)
                ],
            )
            for week in data["season_matchups"]["weeks"].values():
                week["rows"] = [
                    dict(roster_id=i, points=i) for i in range(1, count + 1)
                ]
            ctx = planning.league_context(data, count)
            self.assertEqual(ctx["scoring"][count], 1)
            self.assertEqual(
                ctx["results"][count]["peer_record"]["wins"], 4 * (count - 1)
            )
            self.assertIn("deadline", ctx["closed"])
            self.assertIsNone(ctx["discovery_restriction"])
            data["league"]["settings"]["disable_trades"] = 1
            self.assertIn("disabled", planning.league_context(data, count)["discovery_restriction"])
            data["league"]["settings"]["disable_trades"] = 0
            self.assertIn("4–4–0", season(data, ctx, {}))
            data["league"]["settings"]["trade_deadline"] = 8
            self.assertIsNone(planning.league_context(data, count)["closed"])

    def test_confirmed_slot_and_same_evidence_as_watchlist(self):
        data = picks.pick_fixture()
        data["drafts"] = [
            dict(
                league_id="league-1",
                draft_id="native",
                season="2027",
                type="linear",
                status="drafting",
                settings=dict(player_type=1, rounds=4, teams=10),
                slot_to_roster_id={str(i): i for i in range(1, 11)},
            )
        ]
        picks.publish_pick_context(data)
        self.assertEqual(
            planning.capital(data, 1)[0]["tier"], "Confirmed Sleeper slot 1.01"
        )

    def test_eligible_defence_kicker_and_superflex(self):
        for slots, positions, bench, expected in [
            (["QB", "K", "DEF"], ["QB", "K", "DEF"], "K", 23),
            (["QB", "SUPER_FLEX", "FLEX"], ["QB", "RB", "TE"], "QB", 23),
        ]:
            ids = ["1", "2", "3", "4"]
            row = dict(
                matchup_id=1,
                roster_id=1,
                players=ids,
                starters=ids[:3],
                players_points=dict(zip(ids, [12, -2, 2, 9])),
                points=12,
            )
            frozen = dict(
                players={
                    pid: ([pos], 0, pos) for pid, pos in zip(ids, positions + [bench])
                },
                excluded={},
            )
            move, reason = season_review._opportunity(
                dict(league=dict(roster_positions=slots)), [row], row, 1, frozen, 12
            )
            self.assertIsNone(reason)
            self.assertEqual(move["maximum"], expected)
            self.assertEqual(move["forecast_gain"], 0)
            self.assertFalse(move["flip"])

    def test_signed_in_mobile_navigation_and_league_binding(self):
        import dtos_app
        from routes.front_offices import create_front_offices_router

        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                for superflex in (True, False):
                    control = comparison.OfferComparisonBrowserTests()
                    self.addCleanup(control.doCleanups)
                    _, _, fixture = control.fixture(superflex=superflex)
                    editor = fixture.editor
                    data = editor.data
                    data["league"]["name"] = (
                        "Day Traders fixture"
                        if superflex
                        else "Granite Gridiron fixture"
                    )

                    # A prepared class bound to this season, with one selection.
                    data["league"]["status"] = "in_season"
                    data["drafts"] = [
                        dict(
                            league_id="league-1",
                            season="2026",
                            draft_id="class",
                            settings=dict(player_type=1),
                            status="drafting",
                        )
                    ]
                    data["active_draft_selections"] = {
                        "class": [
                            dict(
                                player_id="a", draft_id="class", pick_no=1, roster_id=1
                            )
                        ]
                    }
                    data["players_fetched_at"] = datetime.now(timezone.utc).isoformat()
                    data["rookie_index"] = {"2026": ["a", "b", "c"]}
                    for pid in ("a", "b", "c"):
                        data["players"][pid].update(
                            player_id=pid,
                            rookie_year=2026,
                            full_name="Rookie " + pid.upper(),
                            position="QB",
                        )

                    async def no_sync():
                        self.fail("Planning requested a sync")

                    editor.app.include_router(
                        create_front_offices_router(
                            page=dtos_app.page,
                            store=lambda: editor.store,
                            require_data=lambda: data,
                            ensure_fresh=no_sync,
                        )
                    )
                    client = editor.client
                    css = "/static/css/franchise-planning.css"
                    asset = client.get(css)
                    self.assertEqual(asset.status_code, 200)
                    self.assertEqual(asset.headers["content-type"].split(";")[0], "text/css")
                    self.assertEqual(asset.content, Path(css.lstrip("/")).read_bytes())
                    path = "/front-offices/planning"
                    # The account middleware replaces untrusted page parameters with
                    # the signed-in membership. A mismatched prepared league still fails.
                    for suffix in ("?league=elsewhere", "?front_office=2"):
                        result = client.get(path + suffix)
                        self.assertEqual(result.status_code, 200)
                        self.assertIn('fp-caption">Team 1 ·', result.text)
                    with patch.dict(data["league"], league_id="other"):
                        self.assertEqual(client.get(path).status_code, 409)
                    with patch.dict(data, teams=data["teams"][1:]):
                        self.assertEqual(client.get(path).status_code, 409)
                    before = deepcopy(data["teams"])
                    for width in (320, 390, 430, 1280):
                        page = browser.new_page(
                            viewport={"width": width, "height": 846}, has_touch=True
                        )
                        requests = []

                        def bridge(route):
                            requests.append((route.request.method, route.request.url))
                            if route.request.url == "http://fixture" + css:
                                response = client.get(css)
                                return route.fulfill(
                                    status=response.status_code,
                                    body=response.content,
                                    content_type=response.headers["content-type"],
                                )
                            picks.WatchlistTests.bridge(route, client)

                        page.route("**/*", bridge)
                        page.goto("http://fixture/teams/1")
                        outlook_shortcut = page.get_by_role(
                            "link", name="Three-season outlook", include_hidden=True
                        )
                        self.assertEqual(outlook_shortcut.count(), 1)
                        self.assertEqual(
                            outlook_shortcut.get_attribute("href"), "/front-offices/planning?view=window"
                        )

                        def check(key):
                            page.locator("[data-franchise-planning]").wait_for(
                                timeout=5000
                            )
                            self.assertLessEqual(
                                page.evaluate("document.documentElement.scrollWidth"),
                                width,
                            )
                            self.assertEqual(
                                page.locator("[data-franchise-planning]").evaluate(
                                    "node => getComputedStyle(node).maxWidth"
                                ),
                                "1080px",
                            )
                            if folder := os.getenv("DTOS_PLANNING_OUTPUT"):
                                page.screenshot(
                                    path=str(
                                        Path(folder)
                                        / f"{'sf' if superflex else 'one'}-{key}-{width}.png"
                                    ),
                                    full_page=True,
                                )

                        page.get_by_role(
                            "link", name="Season Performance", exact=True
                        ).tap(timeout=5000)
                        check("season")
                        details = page.locator(".fp summary").first
                        details.press("Enter")
                        self.assertTrue(details.evaluate("s=>s.parentElement.open"))
                        page.locator("#dtos-back").click(timeout=5000)
                        page.wait_for_url("**/teams/1*", timeout=5000)
                        for key, title in [
                            ("window", "Competitive Window"),
                            ("plan", "Offseason Plan"),
                            ("draft", "Draft War Room"),
                        ]:
                            page.get_by_role(
                                "link", name=title, exact=True
                            ).first.click(timeout=5000)
                            check(key)
                            if key == "window":
                                page.get_by_role("heading", name="Three-season outlook").wait_for()
                                outlook = page.get_by_role("navigation", name="League outlook season")
                                year = int(data["league"]["season"]) + 1
                                outlook.get_by_role("link", name=str(year), exact=True).tap()
                                page.wait_for_url("**horizon=next*")
                                peer = page.locator("#league-franchise-outlook summary").first
                                peer.press("Enter")
                                self.assertTrue(peer.evaluate("s=>s.parentElement.open"))
                                check("window-next")
                                page.get_by_role("link", name="Offseason Plan", exact=True).first.click()
                                page.locator("#dtos-back").click()
                                page.wait_for_url("**horizon=next*")
                                self.assertTrue(peer.evaluate("s=>s.parentElement.open"))
                        self.assertIn(
                            "Rookie B",
                            " ".join(page.locator(".fp-asset").all_inner_texts()),
                        )
                        self.assertNotIn(
                            "Rookie A",
                            " ".join(page.locator(".fp-asset").all_inner_texts()),
                        )
                        page.select_option(".fp select[name=sort]", "personal")
                        page.get_by_role("button", name="Apply", exact=True).press(
                            "Enter"
                        )
                        page.wait_for_url("**sort=personal*", timeout=5000)
                        self.assertEqual(
                            page.locator(".fp select[name=sort]").input_value(),
                            "personal",
                        )
                        self.assertFalse(
                            [
                                r
                                for r in requests
                                if r[0] != "GET" or "/api/trades/" in r[1]
                            ]
                        )
                        page.close()
                    self.assertEqual(data["teams"], before)
            finally:
                browser.close()
