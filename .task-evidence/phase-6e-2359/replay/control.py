"""Matched full-search tie and strategy controls using repository fixture data."""
from copy import deepcopy
from datetime import datetime
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


def main(tmp):
    for key in ("CACHE", "PROJECTION_DB", "METADATA_DB", "INTELLIGENCE_CHECKPOINT",
                "FOIS_DB", "HISTORY_DB", "ACCOUNT_DB"):
        os.environ[f"DTOS_{key}_FILE"] = str(Path(tmp) / (key + (".json" if key == "CACHE" else ".sqlite3")))
    os.environ.update(DTOS_DURABLE_HISTORY_REQUIRED="0", SLEEPER_BASE_URL="http://127.0.0.1:9/v1",
                      DTOS_FIXTURE_ROOT=tmp, DTOS_HISTORY_STORAGE_ROOT=tmp)
    from services import trade_intelligence as trade
    from services.trade_calculator import calculate_trade_market
    from tests import test_capital_strategy_reconciliation as fixtures
    from tests.test_personal_trade_workflows import PersonalTradeWorkflowTests

    stamp = datetime.fromisoformat(os.environ["DTOS_CONTROL_TIME"])
    class FixtureClock:
        @staticmethod
        def now(tz=None):
            return stamp.astimezone(tz) if tz else stamp.replace(tzinfo=None)
    with patch.object(fixtures, "datetime", FixtureClock):
        fixture = fixtures.CapitalStrategyTests()
        fixture.setUp()
        try:
            team = fixture.data["teams"][1]
            more = dict(year=2028, round=1, original_roster_id=10, current_owner_id=2)
            team["picks_owned"].append(more)
            fixture.publish()
            request = dict(workflow="shop", active_roster_id=1, asset_id="a",
                strategy="REBUILD", shop_preference="draft_capital")
            def record(row):
                p, e = row["proposal"], row["evaluation"]
                return dict(give=p["assets_sent"], take=p["assets_received"],
                            partner=p["partner_roster_id"], values=e["values"],
                            verdict=e["recommendation"], eligible=e["generated_trade_eligible"],
                            partner_verdict=e["dimensions"]["counterparty_plausibility"]["assessment"],
                            id=e["provenance"].get("evaluation_id"),
                            strategy=(e.get("decision_depth") or {}).get("strategy"),
                            shown_picks=[x for x in row.get("proposal_presentation", {}).get("receive", [])
                                         if x.get("kind")=="pick"])
            observed=[]
            with patch("services.trade_intelligence._trade_projection_service", return_value=fixture.reader):
                for iteration in range(3):
                    if iteration == 2:
                        team["picks_owned"].reverse()
                    result = trade.generate_trade_workflow(fixture.data, request)
                    groups = [[record(x) for x in m["returns"]] for m in result.get("markets", [])]
                    observed.append(dict(groups=groups, count=result["count"],
                                         requests=result["search_evidence"]["provider_requests"]))
                for goal in ("WIN NOW","RETOOL","REBUILD"):
                    result = trade.evaluate_trade_request(fixture.data,
                        dict(active_roster_id=1,partner_roster_id=2,assets_sent=["a"],
                             assets_received=["2028-R1-4"],strategy=goal),projection_reader=fixture.reader)
                    print("GOAL " + json.dumps(dict(goal=goal, case=record(result)), default=str), flush=True)
            for ix, r in enumerate(observed):
                print("PICK_CONTROL " + json.dumps(dict(iteration=ix+1, **r), default=str), flush=True)
            if not any({"2028-R1-4","2028-R1-10"} <= {p for row in group for p in row["take"]}
                       for group in observed[0]["groups"]):
                print("PICK_COVERAGE limitation: both exact origins did not surface together in this return window")
            assert all(r["requests"] == 0 for r in observed)
        finally:
            fixture.doCleanups()
        personal=PersonalTradeWorkflowTests()
        personal.setUp()
        try:
            personal.fixture.prices(a=350,b=100,c=250,d=100,e=200,f=20)
            workspace = trade.build_trade_workspace(personal.data, 1)
            values = {a.asset_id:a.trade_value for pool in workspace["pools"].values() for a in pool}
            personal.context["neutral_values"]=dict(values)
            personal.context["values"]=dict(values,a=250,c=350)
            payload=personal.payload(assets_sent=["a"],assets_received=["c"],strategy="RETOOL")
            output=calculate_trade_market(personal.data,payload)
            print("CUSTOM " + json.dumps(dict(
                neutral=[output["market"][s]["total"] for s in ("sent","received")],
                private=[output["personal"][s]["total"] for s in ("sent","received")],
                verdict_neutral=output["market"]["verdict"], verdict_custom=output["personal"]["verdict"])), flush=True)
        finally:
            personal.doCleanups()
        result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(PersonalTradeWorkflowTests))
        if not result.wasSuccessful():
            raise SystemExit(1)
    print("CONTROL_CAP " + json.dumps({p:Path("/sys/fs/cgroup",p).read_text().strip()
        for p in ("memory.max","memory.swap.max","memory.peak","memory.events","cpu.stat")}), flush=True)


with TemporaryDirectory() as temp:
    main(temp)
