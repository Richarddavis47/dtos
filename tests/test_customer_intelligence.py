"""Customer outcomes from isolated, manually priced and scored observations."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from components import front_office_planning as planning, scenarios
from components.commissioner import since_last_visit
from routes.valuation import _calibration_freshness, _valuation_evidence
from services import commissioner, matchup_season, value_archive, value_movement
from src.core.history_context.metadata import MinimalMetadataStore
from src.core.intelligence.lineup_review import METHOD
from src.core.intelligence.trade_window import planning_window
from src.ui.matchup_season import games_waiting_for_result
from tests import test_franchise_value as values
from tests import test_front_office_completion as weekly
from tests import test_scenario_planner as planner


class CustomerIntelligence(TestCase):
    def test_price_movement_and_net_ownership_do_not_double_count(self):
        data = values.fixture()
        start = values.capture(data)
        data["teams"][0]["players"][1] = dict(id="new", position="WR")
        end = values.capture(data, 2, {"1a": 90, "new": 80})
        trade = values.transfer("trade", ["new"], ["1b"])
        report = value_movement.reconcile(start, end, 1, [trade])
        # 100 + 50 + 0 becomes 90 + 80 + 0. Only the QB was held and repriced.
        self.assertEqual((-10, 0, 30, 20, 0), tuple(report[k] for k in (
            "held_players", "held_picks", "ownership", "total", "residual")))
        end["teams"]["1"]["assets"]["player:1a"]["source"] = "other"
        self.assertIsNone(value_movement.reconcile(start, end, 1)["total"])
        no_price = values.capture(data, 2, {"1a": None, "new": 80})
        self.assertIsNone(value_movement.reconcile(start, no_price, 1)["total"])

    def test_partial_cache_restore_recovers_single_franchise_not_mixed_players(self):
        for single in (False, True):
            with TemporaryDirectory() as folder:
                d, rows = weekly.sample(folder, single)
                with patch("services.global_evidence._current_schedule", {}):
                    weekly.capture_week(d, weekly.historical.PROJECTION_CLOCK)
                db = MinimalMetadataStore(Path(folder) / "history")
                value_archive.save_lineups(d, values.at(), db)
                data = weekly.finish(d, rows)
                rid = rows[0]["roster_id"]
                records = data["season_matchups"]["lineup_evidence"]["11"]["records"]
                original = deepcopy(records)
                records.pop(str(rid))
                self.assertTrue(records)
                value_archive.restore_lineups(data, MinimalMetadataStore(db.path))
                self.assertEqual(data["season_matchups"]["lineup_evidence"]["11"]["records"], original)
                html = planning.render(data, rid, "WIN NOW", None, {"view":"coaching","week":"11"})
                for term in ("Week 11 · 12.00 points", "Loss", "Hindsight only", "Pregame projections were incomplete",
                             "29.00 · +17.00" if single else "27.00 · +15.00", "Starting points by slot"):
                    self.assertIn(term, html)

    def test_weekly_missing_bench_keeps_corrected_zero_and_negative(self):
        with TemporaryDirectory() as folder:
            data, rows = weekly.sample(folder)
            data = weekly.finish(data, rows)
            rid = rows[0]["roster_id"]
            for points in (-3, 0, 16):
                data["season_matchups"]["weeks"]["11"]["rows"][0]["custom_points"] = points
                html = planning.render(data, rid, "", None, {"view":"coaching","week":"11"})
                self.assertIn(f"{points:.2f} points", html)
                self.assertIn("Tie" if points == 16 else "Loss", html)
                self.assertIn("commissioner adjustment", html)
                self.assertNotIn("Best verified lineup", html)
            data["league"]["settings"]["best_ball"] = 1
            self.assertIn("Best ball selected", planning.render(data, rid, "", None, {"view":"coaching","week":"11"}))

    def test_only_verified_games_can_finish_before_sleeper_final(self):
        clock = datetime(2026, 12, 10, 18, tzinfo=timezone.utc)
        data = dict(league=dict(season="2026", roster_positions=["QB"]), players={"x":{"team":"BUF"}})
        player = dict(player_id="x", actual=0, identity_available=True, name="Quarterback")
        side = dict(lineup=[player], roster_id=1)
        game = dict(kickoff=(clock-timedelta(hours=4)).isoformat(), reference="prepared")
        schedule = dict(method=METHOD, season=2026, games={"14:BUF":game})
        def finished():
            return matchup_season.playoff_starter_watch(data, side, schedule, 14, now=clock)["all_final"]
        self.assertFalse(finished())
        game.update(status="final")
        self.assertTrue(finished())
        side["lineup"].append(player)
        self.assertFalse(finished())
        sides = [dict(roster_id=i, games_finished=True) for i in (1,2)]
        self.assertTrue(games_waiting_for_result(sides, "in-game"))
        self.assertFalse(games_waiting_for_result(sides, "final"))
        sides[0]["games_finished"] = False
        self.assertFalse(games_waiting_for_result(sides, "in-game"))

    def test_closed_plan_reopening_unknown_timing_and_invalid_dependencies(self):
        f = planner.PlanTests()
        f.setUp()
        league = f.data["league"]
        league.update(sport="nfl")
        self.assertEqual(planning_window(league, 1)[0], "open")
        league.update(status="post_season")
        league["settings"].update(last_scored_leg=13, playoff_week_start=14)
        f.data.update(week=14)
        sim = f.sim()
        plan = dict(sim.plan("Future offer", "WIN NOW", [planner.trade("1a","2a")]), sid="example")
        self.assertIn("Future window only", plan["steps"][0]["note"])
        self.assertIn("Future window only", scenarios.summary(plan))
        html = scenarios.comparison({"window":sim.window}, [plan], [[]])
        self.assertIn("Neutral value · 350 · Future offer · Future window only", html)
        self.assertIn("No clear winner", html)
        league["settings"].pop("trade_deadline")
        new = f.sim()
        self.assertEqual(new.window[0], "unknown")
        self.assertIn("trade timing", new.changes(plan))
        stale = scenarios.comparison({"window":new.window}, [plan], [new.changes(plan)])
        self.assertIn("Trade timing unconfirmed", stale)
        self.assertNotIn("Neutral value · 350 ·", stale)
        league["settings"].update(disable_trades=1)
        self.assertIn("disabled", f.sim().window[1])

    def test_compare_keep_and_reject_unmatched_weeks(self):
        start = dict(total=110, firsts=2, inventory=True, room=1, capital=30,
                     week=2, weeks=[2,3], lineup=101, remaining=190, positions={"QB":2}, blockers=[])
        plan = dict(name="Fewer picks", goal="WIN NOW", moves=[], steps=[],
                    last=dict(start, total=90, firsts=1, lineup=97))
        self.assertIn("Keeping your team leads", scenarios.decision(start,[plan],None))
        plan["last"]["week"] = 3
        text = scenarios.decision(start,[plan],None)
        self.assertNotIn("Keeping your team leads", text)
        self.assertIn("matching weekly projections", text)

    def test_components_group_by_exact_completed_transaction_only(self):
        event = dict(created_ms=1000, type="free_agent", type_label="Free agent", add_count=1,
                     drop_count=1, assets=[{"label":"Same player"}], teams=[{"roster_id":2,"team_name":"East"}])
        with patch.object(commissioner, "_completed_transactions", return_value=[dict(event,id=k) for k in ("x","y")]):
            briefing = commissioner._briefing({}, datetime.fromtimestamp(0, timezone.utc))
        self.assertEqual(len(briefing.events), 6)
        html = since_last_visit({"briefing":briefing})
        self.assertEqual(html.count('<article class="cd-event">'), 2)
        for part in ("1 player add", "1 player drop", "Transaction details"):
            self.assertEqual(html.count(part), 2)

    def test_saved_observations_and_connection_are_independent(self):
        self.assertIn("3 saved asset records", _valuation_evidence(3,False,None,None,None,None))
        self.assertIn("Saved prices", _calibration_freshness({}, "Partial")[1])
        self.assertIn("0/100", _valuation_evidence(3,True,None,0,0,0))

    def test_saved_membership_placeholder_uses_only_matching_resident(self):
        from types import SimpleNamespace
        from src.core.team_identity import account_franchise_name, membership_state

        member = SimpleNamespace(league_id="unique", account_id="a", roster_id=2, season=2026,
                                 franchise_name=None, sleeper_user_id="mgr")
        account = SimpleNamespace(account_id="a", sleeper_username="handle", display_name="Manager")
        league = dict(league_id="unique", season="2026")
        state = dict(last_sync="2026-12-10T12:30:00Z", data=dict(league=league,teams=[
            dict(roster_id=2,owner_id="mgr",co_owners=[],verified_franchise_name="Home team")]))
        resident = SimpleNamespace(resident=lambda key: SimpleNamespace(state=state))
        self.assertEqual(account_franchise_name(account,member,resident,prepared=dict(league=league)), "Home team")
        account.account_id="b"
        self.assertIsNone(account_franchise_name(account,member,resident))
        league.update(season="2025")
        self.assertEqual(membership_state(member,resident), {})

    def test_customer_scoring_rules_are_counted_and_zero_preserved(self):
        from fastapi import FastAPI
        from fastapi.responses import HTMLResponse
        from fastapi.testclient import TestClient
        from unittest.mock import AsyncMock
        from routes.settings import create_settings_router

        app = FastAPI()
        data = dict(league={"league_id":"x"},scoring_settings=dict(def_st_ff=0,fgm_0_19=3,pass_td_40p=1,rush_td_40p=2,rec_td_40p=3,pts_allow_35p=-3,safe=2),
                    roster_positions=["SUPER_FLEX"]+["BN"]*15)
        app.include_router(create_settings_router(ensure_fresh=AsyncMock(), require_data=lambda:data,
                                                 page=lambda name,html:HTMLResponse(html)))
        with TestClient(app) as client:
            text = client.get("/settings").text
        self.assertIn("15 Bench spots", text)
        self.assertIn("Superflex", text)
        self.assertIn("Forced fumble by team special teams</td><td>0", text)
        self.assertIn("Field goal made · 0–19 yards</td><td>3", text)
        self.assertIn("See every slot in order", text)
        for rule in ("Passing touchdown of 40+ yards","Rushing touchdown of 40+ yards","Receiving touchdown of 40+ yards","Defense allows 35+ points</td><td>-3","Safety</td><td>2"):
            self.assertIn(rule, text)
