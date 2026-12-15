"""Hand-calculated controls for Sleeper history and customer-facing qualifications."""

from datetime import datetime, timezone
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from components import scenarios, commissioner
from components.front_office_planning import coaching
from components.manager_seasons import acquisition_lines, season_panel
from services import manager_seasons, season_review, weekly_lineups, planning_activity
from services.commissioner import _briefing
from src.core.gm_behavioral_intelligence.diagnostics import (
    LeagueGMObservations,
    tendencies,
)
from tests import test_front_office_completion as fixture
from tests.test_league_gm_diagnostics import completed, observed_data
from tests.test_manager_activity_integrity import waiver


class HistoricalIntelligenceTests(TestCase):
    def sample(self, single=False, save=False):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        data, rows = fixture.sample(folder.name, single)
        if save:
            with patch("services.global_evidence._current_schedule", {}):
                weekly_lineups.capture_week(data, fixture.historical.PROJECTION_CLOCK)
        return fixture.finish(data, rows)

    def test_weekly_lists_are_independent_of_permission_to_start(self):
        for single in (False, True):
            data = self.sample(single)
            row = season_review.review(data, 6 if single else 2)
            self.assertFalse(row["opportunities"])
            week = row["weekly"][0]
            self.assertEqual(week["submitted"], 12)
            self.assertEqual([p[1] for p in week["listed"]["reserves"]], [15, 90, 80])
            self.assertFalse(week["partial"])
            self.assertIn(
                "outside the starting lineup",
                coaching(
                    data,
                    {
                        "rid": 6 if single else 2,
                        "teams": {t["roster_id"]: t for t in data["teams"]},
                    },
                    {"week": "11"},
                ),
            )

    def test_a_missing_unrelated_starter_score_preserves_a_known_open_switch(self):
        for single in (True, False):
            data = self.sample(single, True)
            row = data["season_matchups"]["weeks"]["11"]["rows"][0]
            row["starters_points"][-1] = None
            row["players_points"].pop(row["starters"][-1])
            report = season_review.review(data, 6 if single else 2)
            self.assertFalse(report["opportunities"])
            move = report["weekly"][0]["partial"]
            self.assertEqual(move[:2], (17, "K") if single else (15, "SUPER_FLEX"))
            rid = "6" if single else "2"
            self.assertEqual(move[-1], rid + "Bench")
            # Neither 90 on IR nor 80 on taxi contributes. Protect a locked incoming player.
            box = data["season_matchups"]["lineup_evidence"]["11"]
            receipt = box["records"][rid][-1][1]
            receipt["people"][rid + "Bench"][3] = receipt["observed"]
            box["records"][rid][-1][0] = weekly_lineups.digest(
                box["context"], rid, receipt
            )
            self.assertFalse(
                season_review.review(data, 6 if single else 2)["weekly"][0]["partial"]
            )

    def test_conflicting_roster_and_automatic_lineups(self):
        data = self.sample(save=True)
        sides = data["season_matchups"]["weeks"]["11"]["rows"]
        sides[1]["players"].append("2Bench")
        report = season_review.review(data, 2)
        self.assertFalse(report["opportunities"])
        self.assertFalse(report["weekly"][0]["partial"])
        self.assertEqual(report["weekly"][0]["listed"]["conflicts"], {"2Bench"})
        data["league"]["settings"]["best_ball"] = 1
        automatic = season_review.review(data, 2)
        self.assertTrue(automatic["automatic"])
        self.assertNotIn("partial", automatic["weekly"][0])

    def test_empty_slot_does_not_manufacture_zero_or_hide_bench(self):
        row = dict(
            players=["p", "q"], starters=["p", "0"], players_points={"p": 0, "q": -2}
        )
        self.assertEqual(
            season_review.weekly_members(row, [row])["starters"],
            [("p", 0), (None, None)],
        )
        self.assertEqual(
            season_review.weekly_members(row, [row])["reserves"], [("q", -2)]
        )
        row["players"].append("p")
        self.assertIsNone(season_review.weekly_members(row, [row]))

    def test_completed_trade_picks_and_composition_are_descriptive(self):
        from pathlib import Path
        from src.core.history_context.season_cache import SleeperSeasonCache

        data = observed_data()
        data["season_transactions"]["1"] = [
            completed(
                draft_picks=[
                    dict(
                        season="2028",
                        round=1,
                        roster_id=3,
                        previous_owner_id=1,
                        owner_id=2,
                    )
                ]
            )
        ]
        with TemporaryDirectory() as directory:
            rows = LeagueGMObservations(SleeperSeasonCache(Path(directory))).report(
                data
            )["teams"]
        self.assertIn("1 received", tendencies(rows["2"]))
        self.assertIn("1 sent", tendencies(rows["1"]))
        self.assertEqual(rows["1"]["manager"]["trades"], 0)
        self.assertEqual(rows["1"]["franchise"]["seasons"], {"2026": 1})

    def test_historical_waiver_periods_do_not_overlap(self):
        data = observed_data()
        data["season_transactions"] = {
            "1": [waiver("claim", "complete"), waiver("failed", "failed")],
            "3": [
                dict(
                    transaction_id="drop",
                    type="drop",
                    status="complete",
                    roster_ids=[1],
                    drops={"p": 1},
                )
            ],
            "4": [
                dict(
                    transaction_id="return",
                    type="free_agent",
                    status="complete",
                    roster_ids=[1],
                    adds={"p": 1},
                )
            ],
        }
        sample = dict(
            rostered={
                i: {"p": (v, True)} for i, v in enumerate([99, 3, 78, 99, -1, 0], 1)
            }
        )
        moves = planning_activity.acquisitions(data, 1, sample)
        self.assertEqual(len(moves), 2)
        self.assertIn("0 waiver dollars", [m["cost"] for m in moves])
        result = manager_seasons.outcomes(data, 1, moves)
        self.assertEqual(result["waiver"]["points"], 3)
        self.assertEqual(result["free_agent"]["points"], -1)
        self.assertEqual(result["free_agent"]["appearances"], 2)
        lines = acquisition_lines(result)
        self.assertIn("3.00 points from 1 start.", lines)
        self.assertIn("-1.00 points from 2 starts.", lines)
        self.assertIn("1 scoring appearance.", acquisition_lines(result, automatic=True))
        self.assertNotIn("1 measured additions", lines)

    def test_multi_asset_trade_and_subsequent_trade(self):
        data = observed_data()
        trade = completed(adds={"p": 1, "q": 2, "r": 1}, drops={"p": 2, "q": 1, "r": 2})
        data["season_transactions"] = {"1": [trade, trade], "3": [completed("later")]}
        sample = dict(
            rostered={
                2: {"p": (4, True), "r": (-1, True)},
                4: {"r": (3, True), "p": (90, True), "q": (3, False)},
            }
        )
        moves = planning_activity.acquisitions(data, 1, sample)
        group = manager_seasons.outcomes(data, 1, moves)["trade"]
        self.assertEqual((group["deals"], group["periods"], group["points"]), (2, 3, 6))

    def test_rookie_preseason_and_same_leg_conflict(self):
        data = observed_data()
        data.update(
            nfl_state=dict(season="2026", season_start_date="2026-09-09"),
            drafts=[
                dict(
                    draft_id="d",
                    season="2026",
                    league_id="league-a",
                    status="complete",
                    last_picked=1778444063684,
                    settings=dict(player_type=1),
                )
            ],
            draft_picks=[
                dict(draft_id="d", pick_no=12, round=2, player_id="p", roster_id=1)
            ],
        )
        sample = dict(rostered={1: {"p": (0, False)}, 2: {"p": (17, True)}})
        move = planning_activity.acquisitions(data, 1, sample)[0]
        self.assertEqual(move["cost"], "Selection 12 · Round 2")
        self.assertEqual(move["players"][0]["starter_points"], 17)
        data["season_transactions"]["1"] = [
            waiver("new", "complete"),
            waiver("other", "complete"),
        ]
        self.assertFalse(
            any(
                p["weeks"]
                for m in planning_activity.acquisitions(data, 1, sample)
                for p in m["players"]
            )
        )
        data["drafts"][0]["settings"]["player_type"] = 0
        self.assertFalse(
            any(
                m["kind"] == "rookie"
                for m in planning_activity.acquisitions(data, 1, sample)
            )
        )

    def test_manager_identity_and_season_observation(self):
        data = self.sample()
        team = next(t for t in data["teams"] if t["roster_id"] == 2)
        team.update(owner_id="new", co_owners=["assistant"])
        lid = data["league"]["league_id"]
        self.assertEqual(
            manager_seasons.owner_scope(data["teams"], 2, "former"), "different"
        )
        panel = season_panel(data, 2, manager_id=f"{lid}:gm:new")
        self.assertIn("co-managers", panel)
        self.assertIn("1 regular-season score.", panel)
        self.assertIn("Weekly player lists · 1 week.", panel)
        self.assertEqual(season_panel(data, 2, manager_id=f"{lid}:gm:former"), "")
        self.assertEqual(season_panel(data, 2, manager_id="other:gm:new"), "")

    def test_saved_plan_instructions_and_window(self):
        ctx = dict(
            hidden={}, goal="WIN NOW", window=("closed", "Future trading window")
        )
        plan = dict(sid="1", name="Preview", has_trade=True)
        self.assertIn("first plan", scenarios.home(ctx, []))
        self.assertIn("Select your saved plan", scenarios.home(ctx, [plan]))
        self.assertIn(
            "Choose up to three", scenarios.home(ctx, [plan, dict(plan, sid="2")])
        )
        self.assertIn("Future trading window", scenarios.home(ctx, [plan]))

    def test_mixed_completed_activity(self):
        event = dict(
            created_ms=1000,
            add_count=1,
            drop_count=1,
            assets=[{"label": "Receiver"}],
            teams=[dict(roster_id=1, team_name="East")],
        )
        moves = [
            dict(event, type=kind, type_label=kind.title(), id=kind)
            for kind in ("free_agent", "trade", "waiver")
        ]
        with patch("services.commissioner._completed_transactions", return_value=moves):
            report = _briefing({}, datetime.fromtimestamp(0, timezone.utc))
        html = commissioner.since_last_visit({"briefing": report})
        self.assertEqual(html.count('<article class="cd-event">'), 3)
        self.assertEqual(html.count("Transaction details"), 3)

    def test_account_footer_only_uses_selected_successful_clock(self):
        import dtos_app as app
        from types import SimpleNamespace

        item = SimpleNamespace(
            league_id="100", league_name="Blue", account_id="a", roster_id=1
        )
        account = SimpleNamespace(
            account_id="a", membership=item, csrf_token="test", display_name="A"
        )
        state = dict(
            last_sync="2026-11-11T11:10:00+00:00",
            data=dict(league=dict(league_id="100"), teams=[{}]),
        )
        with (
            patch.object(app, "current_account", return_value=account),
            patch.object(app, "current_league_context", return_value=None),
            patch.object(app.account_store, "memberships", return_value=[]),
            patch("src.core.team_identity.account_franchise_name", return_value="City"),
            patch("src.core.team_identity.membership_state", return_value=state),
        ):

            def footer():
                return (
                    app.page("My DTOS", '<section id="my-dtos"></section>')
                    .body.decode()
                    .split("<footer")[-1]
                )

            self.assertIn("2026-11-11", footer())
            self.assertNotIn("Time not recorded", footer())
            state["data"]["league"]["league_id"] = "200"
            self.assertNotIn("2026-11-11", footer())
            self.assertIn("Update schedule", footer())

    def test_only_matching_draft_class_round_and_weeks(self):
        picks = [
            dict(draft_id="d", round=1 if i < 4 else 2, pick_no=i, player_id=str(i))
            for i in range(1, 5)
        ]
        move = dict(
            kind="rookie",
            week=1,
            draft="d",
            round=1,
            cost="Selection 1",
            players=[dict(id="1", name="One")],
        )
        rows = [
            (w, [dict(players=list(pp), players_points=pp)])
            for w, pp in enumerate(
                [
                    {"1": 90},
                    {"1": 0, "2": -1, "3": 0, "4": 100},
                    {"1": 6, "2": 4, "4": 100},
                ],
                1,
            )
        ]
        report = manager_seasons.rookie_rounds(dict(draft_picks=picks), rows, [move])
        self.assertEqual(
            (report[0]["points"], report[0]["peers"], report[0]["median"]), (6, 1, 3)
        )
        picks[1]["draft_id"] = "other"
        self.assertFalse(
            manager_seasons.rookie_rounds(dict(draft_picks=picks), rows, [move])
        )

    def test_completed_playoff_leg_stays_separate_from_the_season(self):
        from tests.test_season_performance import fixture as scores, season_calendar

        data = scores()
        league = data["league"]
        league["status"] = "complete"
        league["settings"].update(leg=16, last_scored_leg=16)
        archive = data["season_matchups"]
        archive["calendar_reference"] = season_calendar(league)["reference"]
        archive["brackets"] = {
            "winners_bracket": [
                dict(m=1, r=1, t1=1, t2=2, w=1, l=2),
                dict(m=2, r=2, t1=1, t2=2),
            ]
        }
        archive["weeks"]["16"] = dict(
            availability="available",
            rows=[
                dict(roster_id=1, points=4, custom_points=-2, matchup_id=1),
                dict(roster_id=2, points=0, matchup_id=1),
            ],
        )
        report = season_review.review(data, 1, only_week=16)
        self.assertTrue(report["playoff_week"])
        self.assertEqual(
            (report["weekly"][0]["points"], report["weekly"][0]["against"]), (-2, 0)
        )
        self.assertNotIn(16, report["expected_weeks"])

    def test_trade_review_matches_only_original_recipient_and_season(self):
        data = dict(league=dict(league_id="abc", season=2026))
        timeline = dict(
            league_id="abc",
            season=2026,
            trade_id="TRADE-abc-7",
            branches=[
                dict(asset_id="DTOS-P-3", received_by=[dict(id="abc:franchise:1")])
            ],
        )
        sample = dict(
            moves=[
                dict(tid="7", players=[dict(id="3", weeks=2, points=-1)]),
                dict(tid="8", players=[dict(id="3", weeks=1, points=99)]),
            ]
        )
        with patch("services.manager_seasons.season_sample", return_value=sample):
            rows = manager_seasons.trade_periods(data, timeline, "7")
            self.assertEqual(rows["DTOS-P-3", "abc:franchise:1"]["points"], -1)
            timeline["season"] = 2025
            self.assertFalse(manager_seasons.trade_periods(data, timeline, "7"))
