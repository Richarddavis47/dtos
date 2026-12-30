"""Sealed pregame lineup comparisons must survive adverse results."""

import asyncio
from copy import deepcopy
from datetime import timedelta
import unittest
from unittest.mock import patch

from components.front_office_planning import efficiency_panel
from services.matchup_season import prepare_season_matchups, season_week_view
from services.season_review import _opportunity, review
from services.weekly_lineups import capture_week, read_week
from src.core.intelligence.lineup_review import review_lineup
from src.ui.lineup_review import forecast_result, lineup_change_text, review_panel
from tests.lineup_review_fixture import prepared


class ForecastReplayTests(unittest.TestCase):
    def capture(self, **kwargs):
        data, service, now = prepared(self, **kwargs)
        data["league"]["settings"]["num_teams"] = 2
        archive = data["season_matchups"]
        with patch("services.global_evidence._current_schedule", {}):
            capture_week(data, now.isoformat())
        rows = archive["weeks"]["8"]["rows"]
        return data, rows, now, service

    def finish(self, data, rows, scores):
        for row in rows:
            keys = [f"{row['roster_id']}-{k}" for k in ("q", "r", "w", "s", "bq", "br")]
            points = dict(zip(keys, scores))
            # The player's identity, not the order of the bench list, is decisive.
            row.update(players_points=points,
                       starters_points=[points[p] for p in row["starters"]],
                       points=sum(points[p] for p in row["starters"]))
        data["week"] = 9
        data["league"]["settings"].update(last_scored_leg=8, leg=9)
        async def fetch(path):
            return rows if path.endswith("/matchups/8") else []

        data["season_matchups"] = asyncio.run(prepare_season_matchups(
            data["league"], 9, [], fetch, observed_at="2026-12-31T12:00:00+00:00",
            previous=data["season_matchups"]))
        return review(data, 1, only_week=8)

    def test_replay_scores_the_pregame_set_even_when_it_hurts(self):
        data, rows, _, _ = self.capture()
        self.assertCountEqual(rows[0]["players"], ["1-q", "1-r", "1-w", "1-s", "1-bq"])
        report = self.finish(data, rows, [20, 12, 14, 11, -3])
        outcome, = report["opportunities"]
        self.assertEqual(outcome["gain"], 0)
        self.assertEqual(outcome["forecast_gain"], 15)
        self.assertEqual(outcome["forecast_replay"], dict(projected=62, submitted_projection=47,
                                                         scored=34, difference=-23, changes=1))
        self.assertIn("23.00 points fewer", forecast_result(outcome))
        data["players"].clear()
        data["teams"][0]["players"].clear()
        self.assertEqual(review(data, 1, only_week=8)["opportunities"][0]["forecast_replay"],
                         outcome["forecast_replay"])

    def test_different_hindsight_winner_does_not_change_projected_selection(self):
        data, rows, _, _ = self.capture(separate_early_rb=True)
        outcome, = self.finish(data, rows, [0, 12, 14, 11, 5, 40])["opportunities"]
        self.assertEqual(outcome["forecast_replay"]["difference"], 5)
        self.assertGreater(outcome["gain"], 5)
        self.assertEqual(outcome["forecast_additions"][0][1], "Example BQ 1")

    def test_tie_is_not_an_improvement_or_an_unchanged_lineup(self):
        data, rows, _, _ = self.capture()
        move, = self.finish(data, rows, [0, 12, 14, 11, 0])["opportunities"]
        self.assertIn("tied", forecast_result(move))
        move["score"] = None
        report = dict(automatic=False, opportunities=[move], expected_weeks=[8],
                      missing=[], gaps_by_reason={})
        panel = efficiency_panel({}, report)
        self.assertIn("higher in 0, lower in 0, tied in 1", panel)

    def test_no_edge_zero_missing_and_absence_are_different(self):
        for options, expected in [({"points": {"bq": 0}}, 0),
                                  ({"points": {"bq": None}}, None),
                                  ({"absent": "q"}, None)]:
            with self.subTest(options=options):
                data, rows, _, _ = self.capture(**options)
                move, = self.finish(data, rows, [0, 12, 14, 11, 40])["opportunities"]
                self.assertEqual(move["forecast_gain"], expected)
                self.assertIsNone(move["forecast_replay"])
                self.assertEqual(move["gain"], 40)

    def test_mismatched_clock_or_receipt_cannot_create_an_audit(self):
        from services.weekly_lineups import _pool
        data, rows, now, _ = self.capture()
        record, pool = read_week(data, rows[0], 8)
        self.assertIsNotNone(pool)
        stale = dict(record, forecast_at=(now + timedelta(days=1)).isoformat())
        self.assertIsNone(_pool(stale, data["league"])["players"]["1-q"][1])
        record["people"]["1-q"][6] = 1000
        self.assertEqual(read_week(data, rows[0], 8), (None, None))

    def test_automatic_format_and_manual_adjustment_never_credit_a_swap(self):
        data, rows, _, _ = self.capture()
        rows[0]["custom_points"] = 57
        self.assertFalse(self.finish(data, rows, [20, 12, 14, 11, -3])["opportunities"])
        data["league"]["settings"]["best_ball"] = 1
        rows[0]["custom_points"] = None
        result = review(data, 1, only_week=8)
        self.assertTrue(result["automatic"])
        self.assertFalse(result["opportunities"])

    def test_linked_slots_count_one_new_player_and_require_all_actuals(self):
        row = dict(roster_id=1, starters=["a", "b"], players_points={"a": 6, "b": 9, "c": 10})
        frozen = dict(players={"a": (["WR"], 10, "WR"), "b": (["RB"], 3, "RB"),
                               "c": (["WR"], 12, "WR")}, excluded={})
        def compare():
            return _opportunity(dict(league=dict(roster_positions=["WR", "FLEX"])),
                                [row], row, 1, frozen, 15)[0]
        replay = compare()["forecast_replay"]
        self.assertEqual((replay["changes"], replay["difference"]), (1, 1))
        del row["players_points"]["c"]
        self.assertIsNone(compare())

    def test_close_and_conditional_advice_preserve_unrounded_order_and_lock(self):
        for uncertain, points, label in [(None, 10.2, "Less than a point"),
                                         ("bq", 25, "Example BQ 1 is questionable")]:
            data, service, now = prepared(self, uncertain=uncertain, points={"bq": points})
            side = season_week_view(data, 8, service)["groups"]["1"][0]
            original = deepcopy(side["lineup"])
            def assess(at):
                return review_lineup(data, side, service.week_snapshot(8, generation_snapshot=service.snapshot()),
                                     data["team_strength"], week=8, now=at,
                                     observed_at=data["season_matchups"]["observed_at"])
            current = assess(now)
            self.assertTrue(current["actionable"], current["reason"])
            self.assertAlmostEqual(current["gain"], points - 10)
            self.assertIn(label, lineup_change_text(current))
            self.assertIn(label, review_panel(current))
            self.assertEqual(side["lineup"], original)
            self.assertFalse(assess(now + timedelta(hours=3))["actionable"])
