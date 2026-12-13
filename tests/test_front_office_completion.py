"""Independent arithmetic and role evidence, separate from Trade advice."""

import json
from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from services import franchise_planning as planning, season_review as review
from services.planning_activity import acquisitions, events, patterns
from services.weekly_lineups import capture_week, read_week
from src.core.fois.process_execution import compact_fois_input
from tests import test_roadmap_matchup_evidence as historical
from tests.test_franchise_planning import rookies
from tests.test_season_performance import fixture
from components.front_office_planning import season, slot_priority


def sample(folder, single=False):
    data, rows, _ = historical.fixture(
        folder, historical.GRANITE if single else historical.DAY
    )
    league = data["league"]
    league["settings"].update(num_teams=2)
    if single:
        league["roster_positions"] = ["QB", "WR", "K", "DEF", "BN"]
    for team, row in zip(data["teams"], rows):
        if single:
            for position in ("K", "DEF"):
                pid = str(team["roster_id"]) + position
                row["starters"].append(pid)
                row["players"].append(pid)
                data["players"][pid] = dict(position=position, team="DAL")
        roster = []
        for pid in row["starters"]:
            roster.append(
                dict(
                    id=pid,
                    position=data["players"][pid]["position"],
                    team="DAL",
                    roster_slot="Starter",
                )
            )
        for slot in ("Bench", "IR", "Taxi"):
            pid = str(team["roster_id"]) + slot
            pos = "K" if single else "QB"
            roster.append(dict(id=pid, position=pos, team="DAL", roster_slot=slot))
            row["players"].append(pid)
            data["players"][pid] = dict(
                player_id=pid, position=pos, team="DAL", full_name="Reserve " + pid
            )
        team["players"] = roster
    data["season_matchups"] = historical.prepared(data, rows)
    data["team_strength"].update(
        league_id=league["league_id"],
        season=league["season"],
        calendar_reference=data["season_matchups"]["calendar_reference"],
    )
    data.pop("projection_intelligence", None)
    return data, rows


def finish(data, rows):
    historical.finish(data, rows, preserve_archive=False)
    for i, row in enumerate(data["season_matchups"]["weeks"]["11"]["rows"]):
        actual = [10, 0, -2, 4, 15, 90, 80] if i == 0 else [10, 3, 2, 1, 0, 0, 0]
        row.update(
            points=sum(actual[:4]),
            players_points=dict(zip(row["players"], actual)),
            starters_points=actual[:4],
        )
    return json.loads(json.dumps(data))


class CompletionTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def test_official_season_independent_of_hindsight(self):
        data = fixture()
        league = data["league"]
        league["settings"].update(
            last_scored_leg=13,
            leg=14,
            num_teams=10,
            playoff_week_start=14,
            trade_deadline=13,
            trade_review_days=0,
            disable_trades=0,
        )
        league.update(status="post_season", roster_positions=["QB", "SUPER_FLEX", "BN"])
        data["teams"] = [
            dict(
                roster_id=i,
                team_name=f"Club {i}",
                points_for=2151.44
                if i == 1
                else (1300 if i <= 7 else 2500 if i == 8 else 2600),
                max_points=2714.10
                if i == 1
                else (2000 if i <= 7 else 5000 if i == 8 else 4000),
            )
            for i in range(1, 11)
        ]
        from src.core.intelligence.season_calendar import matchup_calendar

        data["week"] = 14
        archive = data["season_matchups"]
        archive["calendar_reference"] = matchup_calendar(league, 14, None)["reference"]
        archive["weeks"] = {
            str(w): dict(
                availability="available",
                rows=[
                    dict(
                        roster_id=i,
                        points=(165 if w < 13 else 171.44)
                        if i == 1
                        else (100 if i <= 7 or i == 8 and w == 13 else 200),
                    )
                    for i in range(1, 11)
                ],
            )
            for w in range(1, 14)
        }
        ctx = planning.league_context(data, 1)
        result = review.season_totals(ctx, 1)
        self.assertEqual(
            (result["percent"], result["difference"], result["peer"], result["sample"]),
            (79.27, 562.66, (65 * 8 + 50) / 9, 9),
        )
        self.assertEqual(ctx["results"][1]["peer_record"]["wins"], 79)
        self.assertEqual(ctx["results"][1]["peer_record"]["losses"], 38)
        self.assertIn("More wins", planning.present_strength(ctx["results"][1]))
        self.assertIn("deadline", ctx["closed"])
        text = season(data, ctx, {})
        for message in ("79.27%", "562.66", "0 of 13", "No matching pre-kickoff"):
            self.assertIn(message, text)
        data["teams"][0]["season"] = "2025"
        self.assertIn("gap", review.season_totals(ctx, 1))

    def test_official_adjustments_negative_and_zero(self):
        self.assertIsNone(
            review.official_comparison(dict(points_for=0, max_points=0), [], False)[
                "percent"
            ]
        )
        self.assertEqual(
            review.official_comparison(dict(points_for=-3, max_points=10), [], False)[
                "difference"
            ],
            13,
        )
        data = fixture()
        data["teams"][0].update(points_for=48, max_points=60)
        self.assertEqual(
            review.season_totals(planning.league_context(data, 1), 1)["percent"], 80
        )
        data["season_matchups"]["weeks"]["1"]["rows"][0]["custom_points"] = -4
        self.assertIn("gap", review.season_totals(planning.league_context(data, 1), 1))
        data["teams"][0].update(points_for=44)
        self.assertEqual(
            review.season_totals(planning.league_context(data, 1), 1)["difference"], 16
        )
        del data["season_matchups"]["weeks"]["2"]
        self.assertFalse(
            review.season_totals(planning.league_context(data, 1), 1)["checked"]
        )

    def test_projection_free_roster_survives_week_roll_and_restoration(self):
        for single in (False, True):
            data, rows = sample(self.folder, single)
            with patch("services.global_evidence._current_schedule", {}):
                capture_week(data, historical.PROJECTION_CLOCK)
                capture_week(data, historical.PROJECTION_CLOCK)
            self.assertNotIn(
                "lineup_evidence", compact_fois_input(data)["season_matchups"]
            )
            rid = rows[0]["roster_id"]
            restored = finish(data, rows)
            restored["teams"][0]["players"] = []
            restored["teams"][0]["owner_id"] = "new-owner"
            report = review.review(restored, rid)
            self.assertEqual(len(report["opportunities"]), 1, report["gaps_by_reason"])
            move = report["opportunities"][0]
            # QB in Superflex replaces zero, kicker in 1-QB replaces -2.
            self.assertEqual(
                (move["actual"], move["maximum"], move["gain"]),
                (12, 29, 17) if single else (12, 27, 15),
            )
            self.assertTrue(move["flip"])
            self.assertEqual((move["excluded"]["IR"], move["excluded"]["Taxi"]), (1, 1))
            self.assertIsNone(move["forecast_gain"])
            self.assertEqual(sum(v["points"] for v in report["slots"].values()), 12)
            self.assertEqual(sum(v["points"] for v in report["positions"].values()), 12)
            self.assertEqual(report["slots"]["K" if single else "WR"]["points"], -2)
            self.assertEqual(report["slots"]["DEF" if single else "TE"]["points"], 4)

    def test_after_lock_change_and_cross_league_refused(self):
        data, rows = sample(self.folder)
        with patch("services.global_evidence._current_schedule", {}):
            capture_week(data, historical.PROJECTION_CLOCK)
            data["season_matchups"]["weeks"]["11"]["rows"][0]["players"].append("added")
            data["teams"][0]["players"].append(
                dict(id="added", position="QB", team="DAL", roster_slot="Bench")
            )
            data["players"]["added"] = dict(position="QB", team="DAL")
            capture_week(data, historical.KICKOFF)
        result = finish(data, rows)
        self.assertFalse(review.review(result, 2)["opportunities"])
        result["league"]["league_id"] = "other"
        self.assertEqual(read_week(result, rows[0], 11), (None, None))
        result["league"]["league_id"] = historical.DAY
        result["league"]["season"] = "2027"
        self.assertFalse(review.review(result, 2)["weeks"])

    def test_slot_totals_do_not_depend_on_bench_or_other_teams(self):
        data, rows = sample(self.folder)
        data = finish(data, rows)
        sides = data["season_matchups"]["weeks"]["11"]["rows"]
        sides[1]["players_points"] = {}
        sides[1]["starters_points"] = []
        data["players"] = {}
        report = review.review(data, 2)
        self.assertEqual(report["weekly"][0]["submitted"], 12)
        self.assertEqual(report["slots"]["SUPER_FLEX"]["points"], 0)
        self.assertIsNone(report["slots"]["WR"]["peer"])
        self.assertFalse(report["positions"])
        self.assertFalse(report["opportunities"])
        sides[0]["players_points"]["23"] = 20
        self.assertNotIn("WR", review.review(data, 2)["slots"])
        self.assertIn("QB", review.review(data, 2)["slots"])
        data["league"]["settings"]["best_ball"] = 1
        self.assertFalse(review.review(data, 2)["opportunities"])

    def test_changed_rules_tampering_and_missing_kickoff(self):
        data, rows = sample(self.folder)
        with patch("services.global_evidence._current_schedule", {}):
            data["team_strength"]["lineup_review_schedule"]["games"].clear()
            capture_week(data, historical.PROJECTION_CLOCK)
        result = finish(data, rows)
        report = review.review(result, 2)
        self.assertFalse(report["opportunities"])
        self.assertEqual(report["positions"]["QB"]["points"], 10)
        changed = deepcopy(result)
        changed["league"]["roster_positions"].reverse()
        self.assertFalse(review.review(changed, 2)["slots"])
        result["season_matchups"]["lineup_evidence"]["11"]["records"]["2"][0][1][
            "people"
        ]["21"][1] = "WR"
        self.assertFalse(review.review(result, 2)["positions"])

    def test_multi_flex_chain_reports_all_moves(self):
        slots = ["QB", "SUPER_FLEX", "FLEX", "FLEX"]
        ids = ["q", "runner", "w", "te", "extra"]
        values = [12, 8, 5, -2, 15]
        players = {
            pid: ([pos], None, pos)
            for pid, pos in zip(ids, ["QB", "RB", "WR", "TE", "QB"])
        }
        row = dict(
            roster_id=1,
            starters=ids[:4],
            players_points=dict(zip(ids, values)),
            matchup_id=1,
        )
        data = dict(
            league=dict(roster_positions=slots),
            players={pid: dict(full_name=pid) for pid in ids},
        )
        opt, gap = review._opportunity(
            data, [row], row, 1, dict(players=players, excluded={}), 23
        )
        self.assertIsNone(gap)
        self.assertEqual(opt["maximum"], 40)
        self.assertIn(("FLEX", "te", "runner"), opt["moves"])
        self.assertIn("SUPER_FLEX", [m[0] for m in opt["moves"]])

    def test_upcoming_class_before_draft_survives_relevance_filter(self):
        data = rookies()
        data["drafts"] = []
        data["rookie_index"]["2027"] = ["new", "b"]
        data["sleeper_ranking_names"] = {"new": ["Incoming receiver", "WR"]}
        board = dict(order=["player:b", "player:new"])
        room = planning.draft_room(data, board)
        self.assertIsNone(room["status"])
        self.assertEqual(room["class_year"], "2027")
        self.assertEqual([r["pid"] for r in room["rookies"]], ["new"])
        self.assertEqual(room["rookies"][0]["personal"], 2)
        self.assertIsNone(room["rookies"][0]["value"])
        self.assertIsNone(planning.draft_room(data, None)["rookies"][0]["personal"])
        self.assertEqual(board["order"], ["player:b", "player:new"])
        data["rookie_index"].pop("2027")
        self.assertFalse(planning.draft_room(data, None)["rookies"])

    def test_pick_only_package_and_tendency(self):
        data = fixture()
        data["season_transactions"] = {
            "1": [
                dict(
                    type="trade",
                    transaction_id="deal",
                    status="complete",
                    status_updated=1767312000000,
                    roster_ids=[1, 2],
                    draft_picks=[
                        dict(
                            season="2028",
                            round=1,
                            roster_id=2,
                            previous_owner_id=2,
                            owner_id=1,
                        )
                    ],
                    drops={"b": 1},
                    adds={"b": 2},
                )
            ]
        }
        pattern = patterns(data, events(data), 1)
        self.assertEqual((pattern["recent_firsts"], pattern["sample"]), (1, 1))
        deal = acquisitions(data, 1, dict(rostered={}))[0]
        self.assertIn("2028 Round 1", deal["received"])
        self.assertEqual(deal["tid"], "deal")
        self.assertFalse(deal["players"])

    def test_one_qb_twelve_team_repeated_deficit_and_capital(self):
        data = fixture()
        data["league"]["settings"]["num_teams"] = 12
        data["league"]["roster_positions"] = ["QB", "K", "DEF"]
        data["teams"] = [dict(roster_id=i) for i in range(1, 13)]
        for key, week in data["season_matchups"]["weeks"].items():
            week["rows"] = [
                dict(
                    roster_id=i,
                    points=10 + i,
                    starters=["q", "k", "d"],
                    starters_points=[10, i, 0],
                )
                for i in range(1, 13)
            ]
        data["pick_ledger"] = [
            dict(year=2027, round=1, original_roster_id=i, current_owner_id=max(i, 2))
            for i in range(1, 13)
        ]
        self.assertEqual(planning.pick_comparison(data, 1), [(2027, 1, 0)])
        report = review.review(data, 1)
        self.assertIn("K · -6.00", slot_priority(report))
        self.assertEqual(report["slots"]["K"]["sizes"], [11])
        self.assertEqual(report["slots"]["DEF"]["points"], 0)
        data["pick_ledger"].pop()
        self.assertFalse(planning.pick_comparison(data, 1))

    def test_archive_requires_matching_rules_and_original_season(self):
        data = fixture()
        league = dict(
            league_id="legacy",
            season="2025",
            roster_positions=["QB", "FLEX"],
            scoring_settings={"rec": 1},
        )
        facts = dict(
            league=league,
            matchups={
                "1": [
                    dict(
                        roster_id=1,
                        points=8,
                        starters=["a", "b"],
                        starters_points=[10, -2],
                    )
                ]
            },
        )
        record = dict(payload=dict(**league, sleeper_season_league_id="legacy"))
        with (
            patch("services.history.sleeper_season_cache.sections", return_value=facts),
            patch(
                "services.history.history_records", return_value={"records": [record]}
            ),
        ):
            self.assertEqual(
                review.archived_slots(data, 1, 2025, [dict(week=1, points=8)]),
                {"QB": (10, 1), "FLEX": (-2, 1)},
            )
            league["roster_positions"] = ["WR", "QB"]
            self.assertFalse(
                review.archived_slots(data, 1, 2025, [dict(week=1, points=8)])
            )

    def test_missing_schedule_refresh_preserves_earlier_lineup(self):
        data, rows = sample(self.folder)
        with patch("services.global_evidence._current_schedule", {}):
            capture_week(data, historical.PROJECTION_CLOCK)
            data["team_strength"]["lineup_review_schedule"]["games"].clear()
            capture_week(data, historical.KICKOFF)
        restored = finish(data, rows)
        self.assertEqual(review.review(restored, 2)["opportunities"][0]["maximum"], 27)
        row = restored["season_matchups"]["weeks"]["11"]["rows"][0]
        row["players_points"].pop("2Bench")
        self.assertFalse(review.review(restored, 2)["opportunities"])
        self.assertEqual(review.review(restored, 2)["weekly"][0]["submitted"], 12)
