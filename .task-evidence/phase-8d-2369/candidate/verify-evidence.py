"""From the extracted folder run python verify-evidence.py. No network access needed."""
import csv
import hashlib
import json
from decimal import Decimal
from pathlib import Path

base = Path(__file__).resolve().parent
manifest = (base / "SHA256SUMS").read_text().splitlines()
for line in manifest:
    digest, name = line.split("  ", 1)
    entry = (base / name).resolve()
    assert entry.parent == base and entry.is_file(), name
    assert hashlib.sha256(entry.read_bytes()).hexdigest() == digest, name


def read_table(name):
    with (base / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def read_json(name):
    return json.loads((base / (name + ".json")).read_text())


source = read_json("source")
receipt = read_json("production-readback")
assert source["candidate"] == receipt["head"] and source["tree"] == receipt["candidate_tree"]
assert source["baseline"] == receipt["main"] and source["baseline_tree"] == receipt["tree"]
assert receipt["ready"]["deployment"]["commit"] == receipt["main"]
assert source["candidate"] != receipt["main"]
for table, length, scoped in [("preservation", 936, 170), ("interactions", 1052, 163)]:
    rows = read_table(table)
    checked = [r for r in rows if r["scope_8c"] == "8D"]
    assert len(rows) == length and len(checked) == scoped
    assert all(row["path_8d"] for row in checked)
for row in read_table("coverage"):
    assert int(row["verified_ppg"]) == int(row["after_2369"])
    assert int(row["week_16_rostered"]) == sum(int(row[key]) for key in
           ("missing_id", "no_verified_game", "no_native_overlap", "verified_ppg"))
    assert int(row["mismatches"]) == 0
sample = read_table("arithmetic")
assert len(sample) == 28
for row in sample:
    pairs = [item.split("=") for item in row["matched_weeks"].split()]
    assert len({week for week, _ in pairs}) == len(pairs) == int(row["games"])
    points = sum(Decimal(v) for _, v in pairs)
    assert points == Decimal(row["points"])
    mean = points / len(pairs)
    assert abs(mean - Decimal(row["independent_ppg"])) <= Decimal("0.00000051")
    assert abs(mean - Decimal(row["displayed_ppg"])) <= Decimal("0.005")
for previous, candidate in zip(read_table("goff-2368"), read_table("goff-2369"), strict=True):
    assert candidate["sha"] == source["candidate"]
    assert all(previous[k] == v for k, v in candidate.items() if k not in ("sha", "build"))
    assert candidate["verdict"] == "HOLD YOUR QB" and candidate["eligible"] == "False"
editor = read_json("ranking-recovery")
assert editor["confirmed"]["revision"] == editor["initial"]["revision"] + 1
assert editor["confirmed"]["coverage"] == editor["initial"]["coverage"] == 5
assert editor["passive_views_unchanged"] and editor["stale_status"] == 409
assert editor["offline_status"] == 503 and not editor["trade_calls"]
assert all(int(row["discovery_or_evaluation_requests"]) == 0 for row in read_table("latency"))
assert not read_json("local-readiness")["local_release_pass"]
print("Checked", len(manifest), "file hashes and internal evidence consistency. This is a candidate, not a release certificate.")
