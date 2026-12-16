"""Deterministic trade and planning examples. No private franchise evidence."""

from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import patch

from services import franchise_value as fv, offseason_plan as offseason
from services.scenario_planner import Preview
from tests import test_franchise_value as fixture
from tests import test_franchise_outlook_structure as structure

data = structure.pick_inventory(fixture.fixture())
settings = data["league"]["settings"]
settings.update(last_scored_leg=13, trade_deadline=13)
data["league"]["status"] = "post_season"
data["week"] = 14
for row in data["pick_ledger"]:
    if row["season"] in {2027, 2028} and row["original_roster_id"] == 1:
        row["current_owner_id"] = 2
        data["traded_picks"].append(dict(season=row["season"], round=1, roster_id=1, owner_id=2))
for team in data["teams"]:
    team["picks_owned"] = [dict(row) for row in data["pick_ledger"] if team["roster_id"] == row["current_owner_id"]]
    for person in team["players"]:
        data["players"][person["id"]] = dict(player_id=person["id"], position=person["position"],
                                             fantasy_positions=[person["position"]], birth_date="1999-03-01")
data["players"]["2a"]["birth_date"] = "1988-03-01"
data["players"]["3a"]["birth_date"] = "2003-03-01"
values = {"1a": 100, "2a": 300, "3a": 200}
pick_quote = {"normalized_market_price": 40, "quote": {"provider": "Fixture Market", "retrieved_at": fixture.at()}}
with patch.object(fv, "canonical_pick_market", return_value=pick_quote):
    snapshot = fixture.capture(data, prices=values)
initial = deepcopy(data)
examples = {
    "acquire_exact_first": (2, "player:1a", "pick:2027:1:2", 130),
    "acquire_older_starter": (2, "player:1a", "player:2a", 390),
    "acquire_younger_starter": (3, "player:1a", "player:3a", 290),
}
observations = []
for label, (opponent, outgoing, incoming, expected) in examples.items():
    with patch.object(fv, "snapshot", return_value=deepcopy(snapshot)):
        sim = Preview(data, 1)
    package = dict(kind="trade", other=str(opponent), give=[outgoing], get=[incoming])
    result = sim.plan(label, "WIN NOW", [package])
    base, after = result["first"], result["last"]
    assert base["total"] == 190, base["total"]
    assert not result["steps"][0].get("error"), result["steps"][0]
    assert after["total"] == expected, after["total"]
    assert not base["structure"]["capital"]["2027"]["firsts"]
    if label == "acquire_exact_first":
        assert after["structure"]["capital"]["2027"]["firsts"] == 1
    assert after["lineup"] is None and after["week"] == 14
    assert result["window"][0] == "future"
    observations.append(dict(
        case=label, package=package, neutral_before=base["total"], neutral_after=after["total"],
        firsts_before=base["structure"]["capital"], firsts_after=after["structure"]["capital"],
        active_positions_before=base["positions"], active_positions_after=after["positions"],
        lineup_projection=after["lineup"], next_action=offseason.scenario_priority_effect(base, after),
        transaction_timing=result["window"], received_asset=data["players"].get(incoming.removeprefix("player:")),
    ))
assert data == initial, "A preview mutated the prepared league"
path = Path(__file__).with_name("scenario-offseason-replay-original.json")
path.write_text(json.dumps(dict(scope="Controlled partial Sleeper-style fixture, no owner write; no future points",
                                unchanged_production_data=True, cases=observations),indent=2)+"\n")
