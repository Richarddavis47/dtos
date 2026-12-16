"""Independently verify three allowed Sleeper trade assets through current roster records."""
from datetime import datetime, timezone
import json
from pathlib import Path
from time import sleep
import sys
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
ROOT = "https://api.sleeper.app/v1"
LEAGUE = "1313066632158924800"
reference = json.loads((BASE.parent / "sleeper-live-reference.json").read_text())
trade = next(record for record in reference["trade_records"] if record["transaction_id"] == "1414718106177122304")
pick = trade["draft_picks"][0]
players = {str(pid) for pid in trade["adds"]}
pick_id = (str(pick["season"]), pick["round"], pick["roster_id"])
calls = []
fixture = json.loads(Path("/workspace/dtos/tests/fixtures/trade_timeline_sources.json").read_text())
source = next(league for league in fixture["leagues"] if league["league"]["league_id"] == LEAGUE)
original_bucket = min(int(period) for period, records in source["transactions"].items()
                      if any(row["transaction_id"] == trade["transaction_id"] for row in records))

def fetch(path):
    with urlopen(Request(ROOT + path, headers={"Accept": "application/json",
                                              "User-Agent": "DTOS Decision History acceptance"}), timeout=15) as reply:
        data = json.load(reply)
        calls.append(dict(path=path, status=reply.status))
    sleep(0.25)
    return data

def matches_pick(record):
    return (str(record.get("season")), record.get("round"), record.get("roster_id")) == pick_id

resume = "--include-original-bucket" in sys.argv[1:]
destination = BASE / "sleeper-live-trade-endpoints.json"
if resume:
    earlier = json.loads(destination.read_text())
    assert earlier["original_trade"] == trade["transaction_id"] and original_bucket not in earlier["observed_buckets"]
    assert earlier["observed_buckets"][0] == original_bucket + 1
    upper = original_bucket
    owners = earlier["official_current_player_rosters"]
    pick_owners = earlier["official_current_exact_pick_owners"]
else:
    state = fetch("/state/nfl")
    assert str(state["season"]) == str(reference["season"])
    upper = min(int(state["week"]), 18)
    assert upper >= original_bucket
    rosters = fetch(f"/league/{LEAGUE}/rosters")
    ledger = fetch(f"/league/{LEAGUE}/traded_picks")
    owners = {
        pid: sorted(row["roster_id"] for row in rosters if pid in (row.get("players") or []))
        for pid in players
    }
    pick_owners = sorted({record["owner_id"] for record in ledger if matches_pick(record)})
movements = {}
conflicts = set()
source_buckets = []
for week in range(original_bucket, upper + 1):
    rows = fetch(f"/league/{LEAGUE}/transactions/{week}")
    assert isinstance(rows, list)
    source_buckets.append(week)
    for record in rows:
        clock = record.get("status_updated")
        if record.get("status") != "complete" or type(clock) is not int or clock <= trade["status_updated"]:
            continue
        adds = {pid: rid for pid, rid in (record.get("adds") or {}).items() if pid in players}
        drops = {pid: rid for pid, rid in (record.get("drops") or {}).items() if pid in players}
        transfers = [entry for entry in record.get("draft_picks") or [] if matches_pick(entry)]
        if not (adds or drops or transfers):
            continue
        tid = record["transaction_id"]
        observation = dict(transaction=tid, occurred_at=clock, kind=record["type"], adds=adds, drops=drops,
                           exact_pick_transfers=transfers)
        if tid in movements and movements[tid] != observation:
            conflicts.add(tid)
        movements.setdefault(tid, observation)
for tid in conflicts:
    movements.pop(tid, None)
result = dict(source="Official Sleeper API", observed_at=datetime.now(timezone.utc).isoformat(),
              original_trade=trade["transaction_id"], observed_buckets=source_buckets,
              original_player_receipts=trade["adds"], exact_pick_identity=pick_id,
              original_exact_pick_receipt=pick["owner_id"], official_current_player_rosters=owners,
              official_current_exact_pick_owners=pick_owners,
              subsequent_completed_movements=sorted(movements.values(), key=lambda row: row["occurred_at"]),
              conflicts=sorted(conflicts), requests=calls)
if resume:
    assert {row["transaction"] for row in earlier["subsequent_completed_movements"]}.isdisjoint(movements)
    result["rosters_observed_at"] = earlier["observed_at"]
    result["observed_buckets"] += earlier["observed_buckets"]
    result["subsequent_completed_movements"] += earlier["subsequent_completed_movements"]
    result["conflicts"] += earlier["conflicts"]
    result["requests"] = earlier["requests"] + result["requests"]
destination.write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps({k: result[k] for k in ("observed_buckets", "official_current_player_rosters",
                                       "official_current_exact_pick_owners", "subsequent_completed_movements", "conflicts")}))
