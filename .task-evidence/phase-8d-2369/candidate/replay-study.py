"""Run with the 2368 or 2369 app on PYTHONPATH, from a separate private workspace.

Provide one output stem argument, the original authorized league and weekly
files in DTOS_AUTHORIZED_INPUTS, and the three catalog files under DTOS_REPLAY_DIR.
Use a fresh directory for each revision. Verify original files against inputs.json.
No customer records are distributed in the evidence packet.
"""

import csv, json, collections, os, pathlib, sys, hashlib
from src.core.historical_memory.providers import normalize_nflverse_row
from src.core.player_value_projection.sleeper_actuals import scoring_identity
from src.core.intelligence.season_calendar import season_calendar
from services import player_evidence as svc
from src.ui.club import game_averages

dir = pathlib.Path(os.environ["DTOS_AUTHORIZED_INPUTS"])
R = pathlib.Path(os.environ["DTOS_REPLAY_DIR"])
p = json.loads((R / "players.json").read_text())
gs = collections.defaultdict(set)
for pid, x in p.items():
    if x.get("gsis_id"):
        gs[x["gsis_id"]].add(pid)
from src.core.data_platform.identity_crosswalk import crosswalk_resolver

resolver, tot = crosswalk_resolver(p, csv.DictReader((R / "map.csv").open()))
all_gsis = set(gs)
gs.clear()
for row in csv.DictReader((R / "map.csv").open()):
    all_gsis.add(row["gsis_id"])
for k in sorted(all_gsis):
    o = resolver.resolve(k, "GSIS") if k else None
    if o:
        gs[k] = {o.dtos_id}
verified = {next(iter(x)) for x in gs.values() if len(x) == 1}
db = collections.defaultdict(list)
gps = {}
for w in range(1, 17):
    for row in json.loads((dir / f"W2026-{w}").read_text()):
        gps[row.get("player_id"), w] = row["stats"].get("gp")
for row in csv.DictReader((R / "nfl26.csv").open()):
    if (
        row["season"] != "2026"
        or row["season_type"] != "REG"
        or not row["game_id"]
        or len(gs[row["player_id"]]) != 1
    ):
        continue
    pid = next(iter(gs[row["player_id"]]))
    n = normalize_nflverse_row(row)
    db[pid].append(
        dict(
            effective_at="2026-12-29T00:00:00Z",
            source_record_id=n["game_id"],
            family="production",
            subject_id="sleeper:" + pid,
            provider="nflverse",
            season=2026,
            week=n["week"],
            fingerprint=str(row["game_id"]),
            knowledge_boundary="2026-12-30T00:00:00Z",
            values=dict(
                n["raw_stats"],
                game_id=n["game_id"],
                position=n["position"],
                team=n["nfl_team"],
                opponent=n["opponent"],
                season_type="REG",
            ),
        )
    )


class Store:
    def source_check(self, *a):
        return None

    def iter_dynasty_production(self, ids, **kwargs):
        for pid in ids:
            yield from db[pid]


svc.retained_global_evidence = lambda path: Store()
result = []
from decimal import Decimal

checks = []
from statistics import mean

for i in range(4):

    def read(s=""):
        return json.loads((dir / f"L{i}-2026{s}").read_text())

    l = read()
    weeks = {
        str(w): dict(availability="available", rows=read(f"-w{w}"))
        for w in range(1, 17)
    }
    ids = {
        pid
        for row in weeks["16"]["rows"]
        for pid in row.get("players") or []
        if pid != "0"
    }
    src = dict(
        methodology="matchup-season-presentation-v1",
        league_id=l["league_id"],
        season=2026,
        calendar_reference=season_calendar(l)["reference"],
        semantic_generation="2026-replay",
        scoring_fingerprint=scoring_identity(l["scoring_settings"]),
        weeks=weeks,
    )
    data = dict(
        league=l,
        players={pid: p.get(pid, {}) for pid in ids},
        nfl_state=json.loads((dir / "state").read_text()),
        week=17,
        season_matchups=src,
    )
    snap = data["canonical_player_production"] = svc.prepare_player_production(
        data, expected_league_id=l["league_id"], as_of="2026-12-30T23:00:00Z"
    )
    old = game_averages(data, [dict(id=pid) for pid in ids])
    from collections import Counter

    missing = Counter()
    counts = Counter()
    counts.update(dict(players=len(ids), display=len(old)))
    for pid in ids:
        a = snap["players"][pid]
        win = next(
            (
                w
                for w in a["non_sleeper_analysis"]["windows"]
                if w["label"] == "Season Average"
            ),
            {},
        )
        if pid not in verified:
            counts["no_gsis"] += 1
        elif not win.get("weeks"):
            counts["no_games"] += 1
        elif win.get("missing_components"):
            counts["incomplete"] += 1
        missing.update(win.get("missing_components", []))
        game = {
            r["week"]: r["points"]
            for r in snap["sleeper_actuals"]["players"].get(pid, [])
            if r["week"] in win.get("weeks", ()) and r["points"] is not None
        }
        evidence = {
            x["week"]
            for x in db[pid]
            if x["week"] <= 16 and gps.get((pid, x["week"])) == 1
        }
        terms = {}
        for w in evidence:
            scores = {
                Decimal(str(r["players_points"][pid]))
                for r in weeks[str(w)]["rows"]
                if pid in (r.get("players_points") or {})
                and r["players_points"][pid] is not None
            }
            if len(scores) == 1:
                terms[w] = scores.pop()
        if terms:
            counts["verified_gp_and_raw_score"] += 1
            counts["independent_observations"] += len(terms)
            expected = mean(terms.values())
            if pid in old:
                if abs(float(expected) - old[pid][0]) > 1e-8:
                    counts["ppg_error"] += 1
                else:
                    counts["independently_equal"] += 1
                if pid in ("8112", "4984", "9509", "3163", "9228", "9221", "12526"):
                    checks.append(
                        dict(
                            league=l["name"],
                            player=p[pid]["full_name"],
                            matched_weeks=" ".join(
                                "W" + str(w) + "=" + str(terms[w])
                                for w in sorted(terms)
                            ),
                            points=str(sum(terms.values())),
                            games=len(terms),
                            independent_ppg=str(round(expected, 6)),
                            displayed_ppg=f"{old[pid][0]:.2f}",
                            error=round(abs(float(expected) - old[pid][0]), 10),
                        )
                    )
        if game:
            counts["matched"] += 1
            counts["partial"] += len(game) < len(win["weeks"])
            counts["games"] += len(game)
            counts["gp"] += sum(gps.get((pid, w)) == 1 for w in game)
            counts["zero"] += sum(v == 0 for v in game.values())
            counts["negative"] += sum(v < 0 for v in game.values())
            if (
                pid in old
                and abs(old[pid][0] - sum(game.values()) / len(game)) > 0.00001
            ):
                counts["diff"] += 1
        elif win.get("weeks"):
            counts["no_overlap"] += 1
    print(l["name"], counts, missing.most_common(8), flush=True)
    result.append({"league": l["name"], **counts, "missing": dict(missing)})
(R / (sys.argv[1] + ".json")).write_text(json.dumps(result))

if checks:
    with open(R / "arithmetic.csv", "w") as f:
        writer = csv.DictWriter(f, fieldnames=checks[0])
        writer.writeheader()
        writer.writerows(checks)
