"""Independent arithmetic controls for the League presentation layer."""
import unittest
from copy import deepcopy

from src.ui.league_board import breakdown, closest, mark, season_form, slot_totals
from src.ui.standings import _streak_cell


def side(name, values, slots):
    rows = [dict(slot=slot, player_id=name+str(i), actual=v, projection=v+2)
            for i, (slot, v) in enumerate(zip(slots, values))]
    return dict(team=name, lineup=rows, actual=sum(values), projection=sum(values)+2*len(rows),
                expected_slots=len(slots))


class LeagueBoardTests(unittest.TestCase):
    def test_positions_use_assignments_once_including_nonstandard_slots(self):
        for slots in (("QB", "WR", "WR", "SUPER_FLEX"), ("QB", "WR", "WR", "FLEX"),
                      ("QB", "WR", "WR", "K"), ("QB", "WR", "WR", "DEF")):
            a = side("A", [-1, 12.5, 0, 21], slots)
            b = side("B", [14, 5, 3, 0], slots)
            self.assertEqual(slot_totals([a, b], "actual"),
                             {"QB": (-1, 14), "WR": (12.5, 8), slots[-1]: (21, 0)})
            self.assertEqual(slot_totals([a, b], "projection")["WR"], (16.5, 12))
            self.assertIn("Final edge", breakdown([a, b], "final"))
            self.assertIn("+10.50", breakdown([a, b], "in-game"))
            self.assertIn("Projected edge", breakdown([a, b], "pregame"))
            b["is_viewer"] = True
            self.assertIn("-10.50", breakdown([a, b], "pregame"))

    def test_slot_mismatch_partial_lineup_adjustments_and_duplicates_withhold(self):
        sides = [side(name, [1, 5], ["QB", "FLEX"]) for name in ("a", "b")]
        for change in (dict(player_id="a0"), dict(player_id="b1"), dict(slot="WR"),
                       dict(player_id="0"), dict(projection=None), dict(participation_gap=True),
                       dict(slot="Source starter"), dict(projection=float("nan"))):
            rows = deepcopy(sides)
            rows[1]["lineup"][0].update(change)
            self.assertFalse(slot_totals(rows, "projection"))
        sides[1]["actual"] = 6.5
        self.assertFalse(slot_totals(sides, "actual"))
        self.assertTrue(slot_totals(sides, "projection"))
        sides[0]["expected_slots"] = 3
        self.assertFalse(slot_totals(sides, "projection"))

    def test_spotlight_only_for_comparable_pregame_pairs(self):
        groups = {str(i): [dict(roster_id=i*2+j, projection=x) for j, x in enumerate(pair)]
                  for i, pair in enumerate(((85, 92), (101, 102), (133, 134), (125, None)), 1)}
        view = dict(groups=groups, period="current", opponents_locked=True,
                    states={k: "pregame" for k in groups})
        self.assertEqual(closest(view), "3")
        view["states"]["3"] = "in-game"
        self.assertEqual(closest(view), "2")
        for changes in (dict(period="historical"), dict(opponents_locked=False),
                        dict(groups={"1": groups["1"]})):
            self.assertIsNone(closest(view | changes))
        self.assertIn("T1", _streak_cell(["W", "W", "T"]))
        self.assertIn("L2", _streak_cell(["T", "L", "L"]))

    def test_matched_week_means_are_not_season_totals(self):
        report = dict(expected_weeks=[1, 2, 3, 4], weekly=[
            dict(week=i, points=a, league_average=b)
            for i, (a, b) in enumerate(((120, 96), (222, None), (0, -2), (-2, 6)), 1)])
        html = season_form(report)
        self.assertIn("3 of 4 weeks · Partial", html)
        self.assertIn("6.00 points per week above", html)
        self.assertIn("Week 4 · -2.00 vs 6.00 (-8.00)", html)
        self.assertNotIn("222", html)
        self.assertIn("needs scores", season_form({"weekly": []}))

    def test_marks_reject_non_asset_paths(self):
        self.assertNotIn("<img", mark(dict(avatar="../x", team="India")))
        self.assertIn("loading=\"lazy\"", mark(dict(avatar="ABC_1", team="Alpha")))
