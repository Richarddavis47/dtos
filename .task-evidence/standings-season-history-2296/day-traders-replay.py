"""Compare build 2295 and the candidate with identical public Sleeper results."""
import asyncio
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import types
from unittest.mock import patch

from services import history
from services.matchup_season import prepare_season_matchups
from services.standings import (completed_regular_results, head_to_head_streak, record_fields,
                                reconstructed_movement, standings_order)
from src.core.history_context.results import standing_points
from src.core.history_context.season_cache import SleeperSeasonCache
from src.core.history_context.store import CanonicalHistoryStore

ROOT = Path(__file__).resolve().parent
SOURCE = json.loads((ROOT/'source-final.json').read_text())

def read(name):
    return json.loads((ROOT/f'{name}.json').read_text())

def baseline(path, name):
    code = subprocess.check_output(['git','show',f'{SOURCE["baseline"]}:{path}'])
    module = types.ModuleType(name)
    exec(compile(code, path, 'exec'), module.__dict__)
    return module

base_order = baseline('services/standings.py', 'services.baseline_standings')
base_ui = baseline('src/ui/standings.py', 'src.ui.baseline_standings')
base_store = baseline('src/core/history_context/store.py', 'src.core.history_context.baseline_store')
league = read('league')
nfl = read('nfl')
week = nfl['week']
source_leg = league['settings']['leg']
closed = league['settings']['last_scored_leg']
assert (closed, week) == (12,13)
league['settings']['leg'] = closed  # Controlled native one-week clock lag.
teams = [
    dict(roster_id=row['roster_id'], **record_fields(row['settings']),
         team_name='Chase Bank' if row['roster_id'] == 1 else f'Roster {row["roster_id"]}',
         points_for=standing_points(row['settings'],'fpts'),
         points_against=standing_points(row['settings'],'fpts_against'))
    for row in read('rosters')
]
async def fetch(path):
    n = int(path.rsplit('/',1)[-1])
    return read(f'week-{n}') if n <= week else []
data = dict(league=league, nfl_state=nfl, week=week, teams=teams, scoring_settings=league['scoring_settings'])
data['season_matchups'] = asyncio.run(prepare_season_matchups(
    league, week, read(f'week-{week}'), fetch, observed_at='recorded public Sleeper replay', nfl_state=nfl))
league_id = league['league_id']
def archive(store, store_module):
    store.update_current(league_id, data)
    with TemporaryDirectory() as scratch, patch.object(history,'historical_store',store), patch.object(
            store_module,'sleeper_season_cache',SleeperSeasonCache(Path(scratch))):
        return history.season_archive(league_id, int(league['season']))
from src.core.history_context import store as live_store
prior, current = base_store.CanonicalHistoryStore(), CanonicalHistoryStore()
old, new = archive(prior, base_store), archive(current, live_store)
order = standings_order(data)
old_ranks = base_order.reconstructed_movement(data, order)
new_ranks = reconstructed_movement(data, order)
assert old['counts']['matchups'] == new['counts']['matchups'] == 60
assert old["counts"]["standings"] == 0 and new["counts"]["standings"] == 10, (old["counts"], new["counts"])
assert not old_ranks['ranks'] and new_ranks['ranks'][1] == order['ranks'][1] == 4
streak = head_to_head_streak(*completed_regular_results(data),1)
assert streak[0] == ['L','L']
out = {
    'scope':'Public native results replay with the league clock set back to the last scored week. No signed-in production inspection.',
    'source': SOURCE, 'public_league_id':league_id, 'season':league['season'],
    'source_league_leg':source_leg, 'controlled_league_leg':closed,
    'nfl_week':week, 'native_inputs':[
        dict(name=f.name, sha256=hashlib.file_digest(f.open('rb'),'sha256').hexdigest(),
             captured_at=datetime.fromtimestamp(f.stat().st_mtime,timezone.utc).isoformat())
        for f in [ROOT/'league.json',ROOT/'rosters.json',ROOT/'nfl.json', *(ROOT/f'week-{w}.json' for w in range(1,14))]
    ],
    'before': {'archive_counts':old['counts'], 'chase_bank_streak':base_ui._streak_evidence(data,1)[0],
               'movement_coverage':len(old_ranks['ranks'])},
    'after': {'archive_counts':new['counts'],'reporting_week':new['standings_week'],
              'chase_bank_streak':streak[0],'chase_bank_rank_now':order['ranks'][1],
              'chase_bank_rank_previous':new_ranks['ranks'][1],'movement_period':new_ranks['period'],
              'teams_with_movement_comparison':len(new_ranks['ranks'])},
}
print(json.dumps(out,indent=2))
