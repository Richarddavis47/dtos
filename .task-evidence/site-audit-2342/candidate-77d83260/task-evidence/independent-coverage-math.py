"""Independent exhaustive slot accounting and Sleeper exact pick arithmetic."""
from itertools import combinations, permutations
from pathlib import Path
from hashlib import sha256
from datetime import datetime, timezone
from urllib.request import urlopen
import json

root = Path(__file__).resolve().parent
original = json.loads((root / "day-traders-structure.json").read_text())
reqs = []


def get(path):
    with urlopen("https://api.sleeper.app/v1/" + path, timeout=20) as response:
        body = response.read()
        reqs.append({"path": path, "http": response.status, "sha256": sha256(body).hexdigest()})
        return json.loads(body)


league_id = "1313066632158924800"
league = get(f"league/{league_id}")
rosters = get(f"league/{league_id}/rosters")
users = get(f"league/{league_id}/users")
moves = get(f"league/{league_id}/traded_picks")
year = int(league["season"])
owners = {u["user_id"]: (u.get("metadata") or {}).get("team_name") or u["display_name"] for u in users}
original_rosters = {row["roster_id"]: owners[row["owner_id"]] for row in rosters}
team_name = original["current_franchise"]
roster_id = next(i for i, name in original_rosters.items() if name == team_name)

future_years = {year + 1, year + 2}
seasons = {}
for season in sorted(future_years):
    assets = {(n, team): team for n in range(1, league["settings"]["draft_rounds"] + 1)
              for team in original_rosters}
    if len({(m["round"], m["roster_id"]) for m in moves if int(m["season"]) == season}) != sum(
        1 for m in moves if int(m["season"]) == season
    ):
        raise AssertionError("Ambiguous future pick transfer")
    for move in moves:
        if int(move["season"]) != season:
            continue
        key = move["round"], move["roster_id"]
        assert key in assets
        assert move["owner_id"] in original_rosters
        assets[key] = move["owner_id"]
    picks = sorted((n, owner) for (n, owner), holder in assets.items() if holder == roster_id)
    seasons[str(season)] = {"count": len(picks), "first_round": sum(n == 1 for n, _ in picks),
                            "exact_owned": [{"round": n, "original_franchise": original_rosters[o]} for n, o in picks]}

assert all(row["count"] == original["current_role_coverage"]["capital"][season]["picks"]
           and row["first_round"] == original["current_role_coverage"]["capital"][season]["firsts"]
           for season, row in seasons.items())
example = original["unexecuted_scenario"]["send"]
tracked = seasons[str(example["season"])]
assert {"round": example["round"], "original_franchise": example["original"]} in tracked["exact_owned"]

slots = ({"QB"}, {"QB", "RB", "WR", "TE"}, {"RB", "WR", "TE"})
pool = {"q": {"QB"}, "r": {"RB"}, "w": {"WR"}, "dual": {"RB", "WR"}}


def exhaustive(removed):
    live = sorted(set(pool) - set(removed))
    for size in range(len(slots), 0, -1):
        for used in combinations(slots, size):
            for lineup in permutations(live, size):
                if all(eligible & pool[pid] for eligible, pid in zip(used, lineup)):
                    return size
    return 0


fit = {"no_removals": exhaustive([]), "remove_r": exhaustive(["r"]), "remove_r_and_q": exhaustive(["r", "q"])}
assert list(fit.values()) == [3, 3, 2]
out = {"observed_at": datetime.now(timezone.utc).isoformat(), "source": reqs,
       "stages": fit, "slot_categories": [sorted(slot) for slot in slots], "future_holdings": seasons,
       "subtract_one_exact_pick": {"year": example["season"], "original_franchise": example["original"],
                                   "round": example["round"], "from": tracked["count"], "to": tracked["count"] - 1},
       "limit": "Exhaustive synthetic slot control independent of production matching. Official read for draft ownership only."}
(root / "independent-coverage-math.json").write_text(json.dumps(out, indent=2) + "\n")
print(json.dumps(out, indent=2))
