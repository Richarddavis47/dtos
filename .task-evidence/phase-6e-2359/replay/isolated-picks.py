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
    from services.trade_search_policy import SearchFunnel
    from tests import test_capital_strategy_reconciliation as fixtures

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
                strategy="REBUILD", shop_preference="draft_capital",
                excluded_assets=["b","c","d","e","f","2028-R1-3","2028-R2-3","2028-R4-3","2028-R2-4","2028-R4-4"])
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
            assessed=[]
            count = SearchFunnel.assessed
            def monitor(self, row, **options):
                yes = count(self, row, **options)
                assessed.append(dict(qualified=yes, **record(row)))
                return yes
            with patch("services.trade_intelligence._trade_projection_service", return_value=fixture.reader), \
                 patch.object(SearchFunnel, "assessed", monitor):
                for iteration in range(3):
                    if iteration == 2:
                        team["picks_owned"].reverse()
                    assessed.clear()
                    result = trade.generate_trade_workflow(fixture.data, request)
                    groups = [[record(x) for x in m["returns"]] for m in result.get("markets", [])]
                    observed.append(dict(groups=groups, count=result["count"],
                                         requests=result["search_evidence"]["provider_requests"],
                                         evaluated=list(assessed)))
            for ix, r in enumerate(observed):
                print("PICK_CONTROL " + json.dumps(dict(iteration=ix+1, **r), default=str), flush=True)
            def exact_order(r):
                return [tuple(row["take"]) for group in r["groups"] for row in group]
            for r in observed:
                order = exact_order(r)
                evaluated = {tuple(a["take"]) for a in r["evaluated"] if a["qualified"]}
                assert {("2028-R1-4",), ("2028-R1-10",)} <= evaluated, evaluated
                assert order, "At least one represented return is required"
                assert r["requests"] == 0
                assert order == exact_order(observed[0]), order
            print("EQUAL_PICK_ORDER " + json.dumps(exact_order(observed[0])), flush=True)
        finally:
            fixture.doCleanups()
    print("CONTROL_CAP " + json.dumps({p:Path("/sys/fs/cgroup",p).read_text().strip()
        for p in ("memory.max","memory.swap.max","memory.peak","memory.events","cpu.stat")}), flush=True)


with TemporaryDirectory() as temp:
    main(temp)
