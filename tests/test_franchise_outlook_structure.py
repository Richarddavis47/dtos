"""Independently computed controls for future roster and exact-pick scenarios."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from components.outlook_structure import horizons, scenario_changes
from services.outlook_structure import (
    draft_flexibility,
    league_structures,
    roster_facts,
    starter_age_reference,
    structural_outlook,
    window_guidance,
)
from services.scenario_planner import Preview
from services import franchise_value as value
from tests import test_franchise_value as portfolio


def player(pid, pos, born, role="Starter", eligibility=None):
    return dict(id=pid, position=pos, name=f"Player {pid}", birth_date=born,
                roster_slot=role, fantasy_positions=eligibility)


def roster():
    return [
        player("q", "QB", "1988-01-01"),
        player("r", "RB", "1996-01-01"),
        player("w", "WR", "2002-01-01"),
        player("dual", "RB", "2004-01-01", "Bench", ["RB", "WR"]),
        player("ir", "QB", "1998-01-01", "IR"),
        player("taxi", "WR", "2003-01-01", "Taxi"),
    ]


def pick_inventory(data):
    data["league"]["settings"]["draft_rounds"] = 1
    data["traded_picks"] = []
    data["pick_ledger"] = [
        dict(season=year, round=1, original_roster_id=rid, current_owner_id=rid)
        for year in (2027, 2028, 2029) for rid in range(1, 11)
    ]
    for team in data["teams"]:
        team["picks_owned"] = [dict(row) for row in data["pick_ledger"]
                               if row["current_owner_id"] == team["roster_id"]]
    return data


class StructuralOutlookTests(TestCase):
    def setUp(self):
        self.league = dict(season="2026", league_id="qualified", roster_positions=["QB", "SUPER_FLEX", "FLEX", "BN"])
        self.reference = {"QB": (35, 6), "RB": (24, 8), "WR": (26, 8)}

    def test_superflex_two_departures_use_the_dual_eligible_backup_once(self):
        data = roster()
        view = structural_outlook(roster_facts(self.league, data, {}), reference=self.reference)
        self.assertEqual(view["covered"], 3)
        self.assertEqual(view["one"]["names"], ["Player r"])
        self.assertEqual(view["one"]["open"], [])
        self.assertEqual(view["two"]["names"], ["Player r", "Player q"])
        self.assertEqual(view["two"]["open"], ["QB"])
        self.assertEqual(view["positions"]["QB"]["eligible"], 1)
        self.assertEqual(view["positions"]["WR"]["eligible"], 2)
        self.assertEqual(view["positions"]["RB"]["ages"], [30])
        self.assertEqual(view["positions"]["QB"]["ages"], [38])
        self.assertNotIn("ir", roster_facts(self.league, data, {})["players"])
        self.assertEqual(data, roster())

    def test_changing_only_age_changes_the_tested_case_without_changing_coverage(self):
        before = roster()
        after = deepcopy(before)
        after[1]["birth_date"] = "2004-09-01"
        a, b = [structural_outlook(roster_facts(self.league, rows, {}), reference=self.reference)
                for rows in (before, after)]
        self.assertEqual((a["covered"], b["covered"]), (3, 3))
        self.assertEqual(a["capital"], b["capital"])
        self.assertEqual((a["one"]["names"], b["one"]["names"]), (["Player r"], ["Player q"]))
        self.assertEqual(b["one"]["open"], ["QB"])
        self.assertIn("replacement concern", window_guidance("Contender", b))
        self.assertIn("depth", window_guidance("Contender", a).lower())

    def test_one_qb_kicker_defense_idp_and_unknown_designations(self):
        league = {**self.league, "roster_positions": ["QB", "K", "DEF", "LB", "BN"],
                  "settings": {"best_ball": 1}, "scoring_settings": {"bonus_rec_te": 1.5}}
        data = [player(str(i), pos, "1997-01-01") for i, pos in enumerate(("QB", "K", "DEF", "LB"))]
        data += [player("unknown", "K", "", "Unknown")]
        model = structural_outlook(roster_facts(league, data, {}))
        self.assertEqual(model["covered"], 4)
        self.assertFalse(model["complete"])
        self.assertIsNone(model["one"])
        self.assertEqual(model["current_open"], [])
        data[-1]["roster_slot"] = "Bench"
        data.append(player("irrelevant", "RB", "2000-01-01", "Bench"))
        verified = structural_outlook(roster_facts(league, data, {}))
        self.assertTrue(verified["complete"])
        self.assertNotIn("RB", verified["positions"])
        self.assertEqual(verified["covered"], 4)
        self.assertEqual(verified["one"]["names"], ["Player 0"])

    def test_old_and_new_years_keep_partial_ownership_distinct_from_zero(self):
        keys = [(2027, 1, 4), (2027, 1, 5), (2028, 3, 1)]
        self.assertEqual(draft_flexibility(2026, keys, [2027, 2028]), {
            "2027": {"firsts": 2, "picks": 2, "complete": True},
            "2028": {"firsts": 0, "picks": 1, "complete": True},
        })
        newer = draft_flexibility(2027, keys, [2028])
        self.assertEqual(newer["2028"], {"firsts": 0, "picks": 1, "complete": True})
        self.assertEqual(newer["2029"], {"firsts": 0, "picks": 0, "complete": False})
        partial = structural_outlook(roster_facts(self.league, [], {}, verified=False), picks=keys)
        html = horizons(partial, {"title": "Awaiting a comparison", "guidance": partial["action"]})
        self.assertIn("2 first-round picks individually recorded", html)
        self.assertNotIn("0 first-round picks among", html)
        self.assertIn("fantasy points are unknown", html)

    def test_career_reference_is_same_position_verified_starters_only(self):
        rows = []
        for i in range(4):
            league = {**self.league, "roster_positions": ["QB", "RB", "BN"]}
            people = [player(f"q{i}", "QB", f"{1987+i}-01-01"),
                      player(f"r{i}", "RB", f"{1998+i}-01-01"),
                      player(f"b{i}", "RB", "1985-01-01", "Bench")]
            rows.append(roster_facts(league, people, {}))
        self.assertEqual(starter_age_reference(rows), {"QB": (37.5, 4), "RB": (26.5, 4)})
        rows[0]["complete"] = False
        self.assertEqual(starter_age_reference(rows), {})

    def test_exact_pick_transfer_and_duplicate_league_player_qualifications(self):
        data = pick_inventory(portfolio.fixture())
        teams = data["teams"]
        data["traded_picks"] = []
        for team in teams:
            team["picks_owned"] = []
        for row in data["pick_ledger"]:
            year, round_number, original = row["season"], row["round"], row["original_roster_id"]
            row["current_owner_id"] = owner = 2 if (year, round_number, original) == (2027, 1, 1) else original
            teams[owner - 1]["picks_owned"].append(row.copy())
            if owner != original:
                data["traded_picks"].append(dict(season=year, round=round_number, roster_id=original, owner_id=owner))
        before = league_structures(data, {})
        self.assertEqual(before[1]["capital"]["2027"]["firsts"], 0)
        self.assertEqual(before[2]["capital"]["2027"]["firsts"], 2)
        unspent_current = dict(season=2026, round=1, original_roster_id=1, current_owner_id=2)
        data["pick_ledger"].append(unspent_current)
        data["teams"][1]["picks_owned"].append(unspent_current)
        self.assertEqual(league_structures(data, {})[2]["capital"], before[2]["capital"])
        data["teams"][0]["players"].append(deepcopy(data["teams"][1]["players"][0]))
        duplicate = league_structures(data, {})
        self.assertFalse(duplicate[1]["complete"])
        self.assertFalse(duplicate[2]["complete"])
        self.assertEqual(duplicate[2]["capital"], before[2]["capital"])

    def test_explicit_scenario_pick_spend_is_advisory_and_never_changes_market(self):
        data = pick_inventory(portfolio.fixture())
        prices = {"1a": 100, "2a": 300, "3a": 200}
        quote = {"normalized_market_price": 0, "quote": {
            "provider": "Fixture Market", "retrieved_at": portfolio.at()}}
        with patch.object(value, "canonical_pick_market", return_value=quote):
            verified = portfolio.capture(data, prices=prices)
        snapshot = deepcopy(data)
        move = dict(kind="trade", other="2", give=["pick:2027:1:1"], get=["player:2a"])
        with patch.object(value, "snapshot", return_value=verified):
            sim = Preview(data, 1)
            with patch.object(sim, "projection", side_effect=AssertionError("forecast preview solved lineup")):
                before, after = sim.offer_structure(move)
            self.assertEqual((before["capital"]["2027"]["firsts"], after["capital"]["2027"]["firsts"]), (1, 0))
            self.assertIn("2027 first-round picks · 1 → 0", scenario_changes(before, after))
            self.assertEqual(value.measure(sim.s, 1), 150)
            self.assertEqual(set(sim.teams["2"]["assets"]), set(verified["teams"]["2"]["assets"]))
        self.assertEqual(data, snapshot)
