"""Measure the bounded portfolio reducer apart from HTTP and existing optimization."""
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter
from tracemalloc import start, stop, get_traced_memory
from unittest.mock import patch
import json

from services.outlook_structure import league_structures

root = Path(__file__).resolve().parent
source = json.loads((root.parent / "source.json").read_text())


@dataclass(frozen=True)
class LeagueShape:
    teams: int
    assets_per_team: int
    format: str
    slots: tuple


def setup(shape):
    eligible = {"FLEX": "RB", "SUPER_FLEX": "QB"}
    draft_years = (2027, 2028, 2029)
    data = {"league": {"league_id": "reducer-profile", "season": "2026", "roster_positions": shape.slots,
                       "settings": {"draft_rounds": 4, "num_teams": shape.teams}},
            "teams": [], "players": {}, "traded_picks": [], "pick_ledger": []}
    for rid in range(1,shape.teams+1):
        team = {"roster_id": rid, "players": [], "picks_owned": []}
        for i in range(shape.assets_per_team):
            slot = shape.slots[i % len(shape.slots)]
            pid = f"{rid}.{i}"
            position = eligible.get(slot, slot)
            person = {"id": pid, "position": position, "name": f"Prepared {position} {pid}",
                      "fantasy_positions": [position], "birth_date": f"{1990 + i % 15}-08-30",
                      "roster_slot": "Starter" if i < len(shape.slots) else "Bench"}
            team["players"].append(person)
        for year in draft_years:
            for round_number in (1,2,3,4):
                pick = {"season": year, "round": round_number, "original_roster_id": rid, "current_owner_id": rid}
                team["picks_owned"].append(pick)
                data["pick_ledger"].append(pick)
        data["teams"].append(team)
    return data


common = ("QB","RB","RB","WR","WR","WR","TE","FLEX","FLEX","FLEX")
shapes = [
    LeagueShape(10,30,"Superflex",common + ("SUPER_FLEX",)),
    LeagueShape(12,28,"One-QB plus K/DEF",common + ("K","DEF")),
    LeagueShape(32,96,"Configured bounds",common * 3 + ("SUPER_FLEX","K")),
]
results = []
for shape in shapes:
    data = setup(shape)
    samples = []
    def fail_network(_, address):
        raise AssertionError(("Roster reducer attempted a provider connection",address))
    with patch("socket.socket.connect",fail_network):
        for repeat in range(25):
            started = perf_counter()
            result = league_structures(data,{})
            samples.append(1000*(perf_counter()-started))
            assert len(result) == shape.teams
            own = result[1]
            assert own["complete"] and own["covered"] == len(shape.slots)
            assert own["capital"]["2027"]["firsts"] == 1 and own["capital"]["2028"]["picks"] == 4
        start()
        last = league_structures(data,{})
        retained, peak = get_traced_memory()
        stop()
    results.append({"shape":asdict(shape), "first_ms":samples[0], "warm_median_ms":median(samples[1:]),
                    "warm_p95_ms":quantiles(samples[1:],n=20)[18], "reducer_peak_python_bytes":peak,
                    "including_return_python_bytes":retained,
                    "serialized_outlook_bytes":len(json.dumps(last).encode()),
                    "provider_connections":0, "durable_bytes_added":0})
out = {"candidate":source["candidate"], "tree":source["tree"],"scope":"Local synthetic reducer only, excludes HTTP request context and existing strength optimizer.", "records":results}
(root/"outlook-reducer-profile.json").write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps(out,indent=2))
