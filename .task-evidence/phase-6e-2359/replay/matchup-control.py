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
    import asyncio
    from datetime import timezone
    from services.matchup_season import prepare_season_matchups
    from services.trade_intelligence import evaluate_trade_request
    from src.core.intelligence.team_strength import prepare_for_data
    from tests.test_capital_strategy_reconciliation import CapitalStrategyTests

    stamp=datetime.fromisoformat(os.environ["DTOS_CONTROL_TIME"])
    fixture=CapitalStrategyTests()
    fixture.setUp()
    try:
        data=fixture.data
        data["league"].update(status="in_season",roster_positions=["QB","RB","BN","BN","BN"],
                              scoring_settings={"pass_yd":1,"rush_yd":1})
        data["league"]["settings"].update(trade_deadline=8,disable_trades=0)
        stats={"a":18,"b":17,"e":5,"c":7,"d":15,"f":8}
        roles={"a":"QB","b":"QB","e":"RB","c":"QB","d":"RB","f":"RB"}
        for t in data["teams"]:
            for p in t["players"]:
                pid=p["id"]
                p.update(position=roles[pid],fantasy_positions=[roles[pid]],
                         roster_slot="Starter" if pid in ("a","e","c","d") else "Bench")
                data["players"][pid].update(position=roles[pid],fantasy_positions=[roles[pid]])
        schedule_rows=[dict(roster_id=rid,matchup_id=1,starters=ids,players=[p["id"]
                              for p in data["teams"][rid-1]["players"]],points=0,starters_points=[0,0])
                       for rid,ids in [(1,["a","e"]),(2,["c","d"])]]
        async def read_fixture(path):
            return schedule_rows if "/matchups/" in path else []
        data["season_matchups"]=asyncio.run(prepare_season_matchups(data["league"], 2, schedule_rows,
                                                    read_fixture, observed_at=stamp.isoformat()))
        request=dict(active_roster_id=1,partner_roster_id=2,assets_sent=["b"],assets_received=["f"],strategy="WIN NOW")
        for scenario in ("lead-reversal","keep-projected-edge","no-confirmed-opponent"):
            stats["a"]=18 if scenario=="lead-reversal" else 25
            if scenario=="no-confirmed-opponent":
                data.pop("season_matchups")
            weeks={week:[dict(player_id=pid,season=2026,week=week,
                              player={"position":roles[pid]},updated_at=stamp.isoformat(),
                              stats={"pass_yd" if roles[pid]=="QB" else "rush_yd":1.0*score})
                         for pid,score in stats.items()] for week in (2,3,4,5)}
            fixture.reader.publish_horizon(weeks,data=data,league_id="league-1",season=2026,current_week=2)
            with patch("services.global_evidence.retained_global_evidence",return_value=None):
                prepare_for_data(fixture.reader,data)
            r=evaluate_trade_request(data,request,projection_reader=fixture.reader)["evaluation"]
            production={side:r["lineup_impact"][side]["delta"] for side in ("active","partner")}
            assert production=={"active":3,"partner":10}, production
            review=(r.get("decision_depth") or {}).get("strategy")
            print("MATCHUP_CONTROL "+json.dumps(dict(scenario=scenario,production=production,
                verdict=r.get("recommendation"), eligible=r.get("generated_trade_eligible"), values=r.get("values"),
                partner=r["dimensions"]["counterparty_plausibility"]["assessment"], review=review),default=str),flush=True)
    finally:
        fixture.doCleanups()


with TemporaryDirectory() as temp:
    main(temp)
