"""Public source replay. No login or real transaction, no Market or future scoring."""
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

from services.outlook_structure import league_structures

LEAGUE = "1313066632158924800"
HERE = Path(__file__).resolve().parent
requests = []


def read(path):
    with urlopen("https://api.sleeper.app/v1/" + path, timeout=35) as reply:
        body = reply.read()
        requests.append(dict(path=path, status=reply.status, sha256=sha256(body).hexdigest()))
        return json.loads(body)


league = read(f"league/{LEAGUE}")
rosters = read(f"league/{LEAGUE}/rosters")
users = {u["user_id"]: u.get("metadata", {}).get("team_name") or u["display_name"]
         for u in read(f"league/{LEAGUE}/users")}
transfers = read(f"league/{LEAGUE}/traded_picks")
catalog = read("players/nfl")  # Shared public catalog read once to establish current ages and eligibility.
names = {r["roster_id"]: users[r["owner_id"]] for r in rosters}
rid = next(r for r, name in names.items() if name == "Chase Bank")
year = int(league["season"])
years = range(year+1, year+4)
ownership = {}
for move in transfers:
    key = (int(move["season"]), move["round"], move["roster_id"])
    if key[0] not in years:
        continue
    assert key not in ownership and move["owner_id"] in names
    ownership[key] = move["owner_id"]
ledger = [
    dict(season=y, round=n, original_roster_id=raw["roster_id"],
         current_owner_id=ownership.get((y, n, raw["roster_id"]), raw["roster_id"]))
    for y in years for n in range(1, league["settings"]["draft_rounds"]+1)
    for raw in rosters
]
teams = []
for raw in rosters:
    roster = raw["roster_id"]
    people = []
    starters, reserve, taxi = (set(raw.get(k) or []) for k in ("starters", "reserve", "taxi"))
    assert not reserve & taxi
    for pid in raw["players"]:
        player = catalog.get(pid) or {}
        role = "IR" if pid in reserve else "Taxi" if pid in taxi else "Starter" if pid in starters else "Bench"
        people.append(dict(id=pid, name=player.get("full_name"), position=player.get("position"), roster_slot=role))
    teams.append(dict(roster_id=roster, team_name=names[roster], players=people,
                      picks_owned=[p for p in ledger if p["current_owner_id"]==roster]))
data = dict(league=league, teams=teams, players=catalog, pick_ledger=ledger, traded_picks=transfers)
baseline = league_structures(data, {})
t = next(row for row in teams if row["roster_id"]==rid)
own_before = baseline[rid]
firsts = [p for p in t["picks_owned"] if p["round"]==1 and p["season"] in {year+1,year+2}]
price = min(firsts or [p for p in t["picks_owned"] if p["season"] in {year+1,year+2}],
            key=lambda p:(p["round"],p["season"],p["original_roster_id"]))
# A fixture proposal with a verified player identity. Recipient plausibility,
# package evaluation, cap, future timing and availability are outside this exercise.
sources = [(peer["roster_id"], person, catalog[person["id"]]["birth_date"])
           for peer in teams if peer["roster_id"]!=rid
           for person in peer["players"] if person["position"]=="QB" and person["roster_slot"]=="Starter"
           and (catalog.get(person["id"]) or {}).get("birth_date")]
seller, veteran, dob = min(sources, key=lambda record: record[2])
new = {**data, "teams": deepcopy(teams), "pick_ledger": deepcopy(ledger), "traded_picks": deepcopy(transfers)}
accept = next(row for row in new["teams"] if row["roster_id"]==rid)
peer = next(row for row in new["teams"] if row["roster_id"]==seller)
peer["players"] = [p for p in peer["players"] if p["id"]!=veteran["id"]]
accept["players"].append({**veteran, "roster_slot":"Bench"})
outgoing = next(row for row in new["pick_ledger"] if row==price)
outgoing["current_owner_id"]=seller
accept["picks_owned"]=[p for p in accept["picks_owned"] if p!=price]
peer["picks_owned"].append(outgoing)
key=(price["season"],price["round"],price["original_roster_id"])
new["traded_picks"]=[p for p in new["traded_picks"]
                     if (int(p["season"]),p["round"],p["roster_id"])!=key]
if seller!=price["original_roster_id"]:
    new["traded_picks"].append(dict(season=price["season"],round=price["round"],roster_id=price["original_roster_id"],owner_id=seller))
after = league_structures(new,{})[rid]
before_count = Counter(p["season"] for p in firsts)
if price["round"] == 1:
    assert after["capital"][str(price["season"])]["firsts"] == before_count[price["season"]] - 1
assert all(m["year"]==year for m in baseline.values())
report = dict(observed_at=datetime.now(timezone.utc).isoformat(), source="Public official Sleeper",
    current_franchise=t["team_name"], current_role_coverage=own_before,
    league_comparison={str(i):dict(status=m["status"], covered=m["covered"], capital=m["capital"]) for i,m in baseline.items()},
    unexecuted_scenario=dict(acquire=veteran["name"], position=veteran["position"], born=dob,
                            send=dict(season=price["season"],round=price["round"],original=names[price["original_roster_id"]]),
                            after=after, keep=own_before["capital"]),
    independent_firsts_by_year=dict(before_count),
    notes=["Offline roster evidence. No production account or saved preferences were used.",
           "Coverage uses current eligibility and roster designations, not guaranteed availability.",
           "The exchange is only an ownership exercise and is not a valuation, timing or qualification decision."],
    requests=requests)
(HERE/"day-traders-structure.json").write_text(json.dumps(report,indent=2)+"\n")
print(json.dumps(dict(current=own_before["status"], covered=own_before["covered"], capital=own_before["capital"],
                      acquire=veteran["name"], before=own_before["capital"], after=after["capital"]),indent=2))
