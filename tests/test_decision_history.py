"""Independently calculated controls for completed decisions and hypothetical results."""

from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from components.decision_history import decision_return, render_decisions
from components.trade_hindsight import _lineup, render_outcome
from services.decision_history import coaching_finding, decision_history, lineup_decision, nearby_rookies
from services.trade_hindsight import _matched_production, historical_lineups, review_trade
from src.core.history_context.timestamps import canonical_utc_timestamp
from tests import test_next_trade_package as package
from tests import test_history_intelligence as history


class DecisionHistoryTests(TestCase):
    def retained(self):
        fixture = package.NextTradePackageTests()
        fixture.setUp()
        self.addCleanup(fixture.tearDown)
        return fixture

    def test_shared_downstream_package_carries_no_individual_credit(self):
        fixture = self.retained()
        fixture.later = package.player_exchange(package.LATER, package.FEB, package=True)
        graph, timeline = fixture.model()
        dossier = graph.trade_dossier(package.ROOT)
        result = review_trade(graph, graph.current_data, dossier, timeline, include_lineup=True)
        a = next(row for row in result["sides"] if row["party"]["id"].endswith(":1"))
        self.assertEqual(len(a["hops"]), 1)
        self.assertFalse(a["hops"][0]["exclusive"])
        self.assertIsNone(a["net"])
        self.assertNotIn("DTOS-P-200", {x["id"] for x in a["held"]})
        self.assertEqual(dossier["value_at_trade"], graph.trade_dossier(package.ROOT)["value_at_trade"])
        html = render_outcome(timeline, result, preview_url="/trades/history/90001?outcome=1",
                              lineup_url="/trades/history/90001?outcome=1&keep=1")
        self.assertIn("Shared package", html)
        self.assertIn("next completed regular-season week", html)

    def test_two_original_players_are_one_exclusive_package(self):
        fixture = self.retained()
        fixture.root["adds"]["101"] = 1
        fixture.root["drops"]["101"] = 2
        fixture.later = package.player_exchange(package.LATER, package.FEB, package=True)
        graph, timeline = fixture.model()
        dossier = graph.trade_dossier(package.ROOT)
        outcome = review_trade(graph, graph.current_data, dossier, timeline)
        side = next(row for row in outcome["sides"] if row["party"]["id"].endswith(":1"))
        self.assertEqual(len(side["hops"]), 1)
        self.assertTrue(side["hops"][0]["exclusive"])
        self.assertEqual(len(side["hops"][0]["sent"]), 2)
        self.assertEqual(len(side["hops"][0]["received"]), 1)
        self.assertIsNone(graph.trade_dossier("TRADE-another-league-90001"))

    def test_real_exact_conversion_and_multi_asset_proceeds(self):
        fixture = self.retained()
        graph = fixture.f.load()
        trade = graph.trade_dossier("1333655835015942144")
        result = review_trade(graph, graph.current_data, trade, graph.trade_timeline(trade["trade_id"]))
        sides = [row for row in result["sides"] if row["hops"]]
        self.assertTrue(sides)
        hops = [hop for side in sides for hop in side["hops"]]
        self.assertTrue(any("1414718106177122304" in hop["url"] for hop in hops))
        self.assertFalse(any(p["id"] == "PICK-2026-R2-ORIG7" and p["price"] is not None
                             for side in result["sides"] for p in side["sent"]))

    def test_waiver_with_zero_bid_and_failed_claim_not_a_decision(self):
        fixture = self.retained()
        found = {"type": "waiver", "status": "complete", "transaction_id": "19002",
                 "created": package.JAN + 1, "status_updated": package.JAN + 1,
                 "roster_ids": [1], "adds": {"999": 1}, "drops": {"998": 1},
                 "settings": {"waiver_bid": 0}}
        failed = {**found, "status": "failed", "transaction_id": "19003"}
        graph = fixture.publish([fixture.root, found, failed])
        view = decision_history(graph, graph.current_data, 1, seasons=(2026,), kind="waiver",
                                asset="999", page=1)
        self.assertEqual(view["total"], 1)
        self.assertEqual(view["events"][0]["waiver_bid"], 0)
        html = render_decisions(view)
        self.assertIn("Recorded waiver cost · 0 FAAB", html)
        self.assertIn("999", html)
        self.assertNotIn("19003", html)

    def test_bounded_actual_draft_options_keep_original_order(self):
        draft = {"status": "complete", "type": "snake", "settings": {"player_type": 1}}
        rows = [{"pick_no": slot, "player_id": str(100 + slot)} for slot in range(1, 7)]
        self.assertEqual([row["player_id"] for row in nearby_rookies(rows[2], rows, draft)],
                         ["104", "105", "106"])
        self.assertIsNone(nearby_rookies(rows[2], rows, {**draft, "settings": {"player_type": 0}}))
        self.assertIsNone(nearby_rookies(rows[2], rows, {**draft, "settings": {"player_type": 1, "keeper_count": 1}}))
        self.assertIsNone(nearby_rookies(rows[2], rows[1:], draft))
        self.assertEqual(nearby_rookies(rows[2], rows[:3] + rows[4:], draft), [])

    def test_matching_weeks_keep_zero_and_negatives_with_missing_week_excluded(self):
        def scores(pairs):
            return [{"roster_id": idx, "players": [pid], "starters": [pid],
                     "players_points": {pid: points}}
                    for idx, (pid, points) in enumerate(pairs, 1)]
        rows = {4: scores([("sent", 99), ("in", 100)]),
                5: scores([("sent", 0), ("in", -2)]),
                6: scores([("in", 8)]),
                7: scores([("sent", 5), ("in", 1)]),
                8: scores([("sent", 2), ("sent", 2), ("in", 10)])}
        result = _matched_production(rows, 4, ["sent"], ["in"])
        self.assertEqual([w["week"] for w in result["weeks"]], [5, 7])
        self.assertEqual((result["sent"], result["received"]), (5, -1))
        self.assertIsNone(_matched_production(rows, 8, ["sent"], ["in"]))

    def test_legal_historical_what_if_and_score_override(self):
        from src.core.history_context.transaction_periods import current_period_metadata

        historic = history.HistoricalIntelligenceTests()
        self.addCleanup(historic.doCleanups)
        data = historic.sample(save=True)
        side0, side1 = deepcopy(data["season_matchups"]["weeks"]["11"]["rows"][:2])
        from services.weekly_lineups import read_week

        trade_date = "2026-11-01T00:00:00Z"
        for side, points in ((side0, 1), (side1, 10)):
            receipt, pool = read_week(data, side, 11)
            self.assertTrue(receipt and pool)
            rid = str(side["roster_id"])
            for pid in side["players"]:
                side["players_points"][pid] = points
            side["starters_points"] = [points] * len(side["starters"])
            side["points"] = sum(side["starters_points"])
            self.assertTrue(rid)
        outgoing, incoming = side1["starters"][0], side0["starters"][0]
        r0, r1 = str(side0["roster_id"]), str(side1["roster_id"])
        moves = [("player", incoming, r1, r0, None), ("player", outgoing, r0, r1, None)]
        transaction = {"transaction_id": "swap", "status": "complete", "roster_ids": [r0, r1],
                       "type": "trade", "status_updated": trade_date,
                       "adds": {incoming: r0, outgoing: r1}, "drops": {incoming: r1, outgoing: r0}}
        for when, records in ((10, [transaction]), (11, [])):
            data.setdefault("season_transactions", {})[str(when)] = records
            data["transaction_acquisition"] = current_period_metadata(data, when, records, "2026-12-01T01:00:00Z")
        dossier = {"week": 10, "transaction_id": "swap", "raw_transaction": transaction}
        outcome, blocker = historical_lineups(data, dossier, [side0, side1], 11, {r0, r1}, moves)
        self.assertIsNone(blocker)
        self.assertEqual(outcome[r0]["change"], 9)
        self.assertEqual(outcome[r1]["change"], 0)
        rendered = _lineup(outcome[r0])
        self.assertIn("Superflex", rendered)
        self.assertNotIn("SUPER_FLEX", rendered)
        self.assertIn("Hindsight", rendered)
        saved = data["transaction_acquisition"]["periods"].pop("11")
        unsupported, reason = historical_lineups(data, dossier, [side0, side1], 11, {r0, r1}, moves)
        self.assertEqual(unsupported, {})
        self.assertIn("other moves through kickoff", reason)
        data["transaction_acquisition"]["periods"]["11"] = saved
        side0["custom_points"] = 17
        unsupported, reason = historical_lineups(data, dossier, [side0, side1], 11, {r0, r1}, moves)
        self.assertEqual(unsupported, {})
        self.assertIn("scoring adjustment", reason)
        self.assertLess(canonical_utc_timestamp(trade_date),
                        canonical_utc_timestamp(read_week(data, side0, 11)[0]["observed"]))

    def test_coaching_has_sample_denominator_and_withholds_small_sample(self):
        def player(pid, starts, points, tracked=2):
            return dict(id=pid, name=pid, weeks=2, tracked=tracked, starts=starts, starter_points=points)

        moves = [{"kind": "waiver", "week": week, "players": [data]}
                 for week, data in enumerate([player("a", 2, 9.5), player("b", 1, -2.5),
                                             player("c", 0, 0), player("d", 0, 0, 1)], 1)]
        result = coaching_finding({"season": "2025", "moves": moves})
        self.assertEqual((result["contributors"], result["covered"], result["observed"]), (2, 3, 4))
        self.assertEqual((result["without_start"], result["starts"], result["points"]), (1, 3, 7))
        self.assertIsNone(coaching_finding({"moves": moves[:2]}))

    def test_current_league_only_contextual_return(self):
        local = "/front-offices/decisions?history_league=original&seasons=2025%2C2026&kind=trade&page=2"
        self.assertEqual(decision_return(local, "original"), local)
        for bad in (local, "//elsewhere/front-offices/decisions?history_league=other",
                    "/front-offices/decisions?history_league=other&history_league=original",
                    "/front-offices/decisions?history_league=other#bad", "/front-offices/decisions?history_league=other\n"):
            self.assertIsNone(decision_return(bad, "other"))

    def test_lineup_week_follows_selected_season_and_never_reuses_a_missing_week(self):
        fixture = history.HistoricalIntelligenceTests()
        self.addCleanup(fixture.doCleanups)
        data = fixture.sample(save=True)
        year = int(data["league"]["season"])
        options, selected, report = lineup_decision(data, 2, (year,), None)
        self.assertIn((11, False), options)
        self.assertEqual(selected, 11)
        self.assertEqual(report["weekly"][0]["points"], 12)
        self.assertEqual(lineup_decision(data, 2, (year,), 18), (options, None, None))
        prior = {"weeks": [{"week": 14, "points": 0}], "alternatives": []}
        with patch("services.season_review.archives", return_value=[year-1]), patch(
            "services.season_review.archived_review", return_value=prior
        ) as read:
            options, selected, report = lineup_decision(data, 2, (year-1,), None)
            read.assert_called_once_with(data, 2, year-1)
        self.assertEqual((options, selected), ([(14, False)], 14))
        self.assertEqual(report["weekly"][0]["points"], 0)
        self.assertEqual(lineup_decision(data, 2, (year, year-1), 11), ([], None, None))
