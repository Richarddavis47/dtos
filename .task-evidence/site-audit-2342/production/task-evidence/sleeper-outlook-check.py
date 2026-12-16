"""Read-only chronological baseline comparison. Export no Sleeper owner identifiers."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from urllib.request import Request, urlopen


HERE = Path(__file__).resolve().parent
CURRENT = "1313066632158924800"
observations = []


def get(path):
    headers = dict(Accept="application/json", **{"User-Agent": "DTOS franchise outlook acceptance"})
    with urlopen(Request("https://api.sleeper.app/v1/" + path, headers=headers), timeout=15) as response:
        body = response.read()
        observations.append(dict(path=path, status=response.status, bytes=len(body), sha256=sha256(body).hexdigest()))
        return json.loads(body)


def score(row):
    raw = row.get("custom_points")
    value = Decimal(str(row["points"] if raw is None else raw))
    assert value.is_finite()
    return value


def summarize(league):
    lid = league["league_id"]
    teams = get(f"league/{lid}/rosters")
    owner = {r["roster_id"]: r.get("owner_id") for r in teams}
    settings = league["settings"]
    first = settings.get("start_week", 1)
    last = settings["playoff_week_start"] - 1
    assert settings["last_scored_leg"] >= last
    weeks = list(range(first, last+1))
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(lambda w: get(f"league/{lid}/matchups/{w}"), weeks))
    assert len(owner) == len(teams) == settings["num_teams"]
    summary = {rid: dict(points=Decimal(0), wins=0, ties=0, losses=0,
                         official=Decimal(row["settings"]["wins"] * 2 + row["settings"]["ties"])
                         / (2 * sum(row["settings"][key] for key in ("wins", "losses", "ties"))))
               for rid, row in ((r["roster_id"], r) for r in teams)}
    for bucket in rows:
        assert len(bucket) == len(teams) and {r["roster_id"] for r in bucket} == owner.keys()
        by_team = {r["roster_id"]: score(r) for r in bucket}
        for rid, value in by_team.items():
            t = summary[rid]
            t["points"] += value
            for other, result in by_team.items():
                if other != rid:
                    t["wins" if value > result else "ties" if value == result else "losses"] += 1
    for t in summary.values():
        t["all_play"] = Decimal(t["wins"] * 2 + t["ties"]) / (2 * (t["wins"] + t["ties"] + t["losses"]))
    return weeks, summary, owner, teams


def test(earlier, later):
    ls, old_results, old_owners, _ = results[earlier]
    rs, new_results, new_owners, _ = results[later]
    retained = {rid for rid, person in old_owners.items() if person and new_owners.get(rid) == person}
    same_rules = (leagues[earlier]["roster_positions"] == leagues[later]["roster_positions"]
                  and leagues[earlier]["scoring_settings"] == leagues[later]["scoring_settings"])
    output = dict(earlier=earlier, later=later, prior_weeks=ls, outcome_weeks=rs,
                  compatible_rules=same_rules, matched_seats_with_same_recorded_owner=len(retained))
    if not same_rules:
        return output
    for baseline in ("official", "all_play"):
        agree = disagree = source_tie = outcome_tie = 0
        for a, b in combinations(sorted(retained), 2):
            # Only completed prior-season results may enter a baseline.
            pred = old_results[a][baseline] - old_results[b][baseline]
            seen = new_results[a]["all_play"] - new_results[b]["all_play"]
            if pred == 0:
                source_tie += 1
            elif seen == 0:
                outcome_tie += 1
            elif pred * seen > 0:
                agree += 1
            else:
                disagree += 1
        output[baseline] = dict(agreement=agree, disagreement=disagree, baseline_ties=source_tie,
                                outcome_ties=outcome_tie, fraction=round(agree/(agree+disagree), 4) if agree+disagree else None)
    return output


leagues = {}
lid = CURRENT
for _ in range(3):
    league = get(f"league/{lid}")
    leagues[int(league["season"])] = league
    lid = league["previous_league_id"]
assert sorted(leagues) == [2024, 2025, 2026]
results = {year: summarize(league) for year, league in leagues.items()}
last, teams, owners, rosters = results[2026]
users = get(f"league/{CURRENT}/users")
owner = next(u["user_id"] for u in users if u.get("metadata", {}).get("team_name") == "Chase Bank")
rid = next(rid for rid, who in owners.items() if who == owner)
roster = next(r for r in rosters if r["roster_id"] == rid)
picks = get(f"league/{CURRENT}/traded_picks")
original_first = [k for k in picks if str(k["season"]) == "2027" and k["round"] == 1 and k["roster_id"] == rid]
assert len(original_first) == 1
holder = next(u.get("metadata", {}).get("team_name") for u in users if u["user_id"] == owners[original_first[0]["owner_id"]])
assert holder
raw = roster["settings"]
day = dict(season=2026, franchise="Chase Bank", league_size=len(owners), slots=leagues[2026]["roster_positions"],
           points=float(teams[rid]["points"]), all_play={k: teams[rid][k] for k in ("wins", "losses", "ties")},
           official_record={k: raw[k] for k in ("wins", "losses", "ties")},
           max_pf=raw["ppts"] + raw["ppts_decimal"]/100, original_2027_first_holder=holder)
report = dict(observed_at=datetime.now(timezone.utc).isoformat(), source="Official Sleeper API",
              descriptive= test(2024, 2025), chronological_holdout=test(2025, 2026), day_traders=day,
              limitations=["One league lineage. Franchise pairs share teams and matchups and are not independent.",
                           "Official data was retrieved after both seasons. Source correction times do not establish a point-in-time roster.",
                           "Regular-season results only. No archived pre-season projected roster input or comparable full career cohort.",
                           "This is a baseline test, not an accuracy estimate for structural roster scenarios."],
              source_reads=sorted(observations, key=lambda row: row["path"]))
(HERE/"sleeper-outlook-replay.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps({key: report[key] for key in ("descriptive", "chronological_holdout", "day_traders")}, indent=2))
