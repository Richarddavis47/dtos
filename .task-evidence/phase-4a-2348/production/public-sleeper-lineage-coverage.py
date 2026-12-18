"""Read-only public Day Traders observation; store counts and source scope only."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
import json
import time

origin='https://api.sleeper.app/v1'
root='1313066632158924800'; player='11563'

def read(path):
    with urlopen(origin+path,timeout=18) as response:
        return json.load(response)

result={"observed_at":datetime.now(timezone.utc).isoformat(),"scope":"Public provider observation, independent of DTOS publication or account data", "player_id":player, "seasons": []}
base=Path('/workspace/release2348/evidence/public-sleeper-coverage.json')
result=json.loads(base.read_text())
league_id=read(f"/league/{result['seasons'][-1]['league_id']}").get('previous_league_id')
assert league_id and league_id!='0'
for _ in range(1):
    league=read(f'/league/{league_id}'); settings=league['settings']
    latest=settings['leg'] if league['status'] in ('in_season','post_season') else settings['last_scored_leg']
    records=[]; all_completed=set()
    for week in range(0,min(18,latest)+1):
        try:
            time.sleep(.19)
            rows=read(f'/league/{league_id}/transactions/{week}')
            if not isinstance(rows,list):
                records.append({'week':week,'state':'missing'}); continue
            matches=[row for row in rows if player in (row.get('adds') or {}) or player in (row.get('drops') or {})]
            trades={row['transaction_id'] for row in matches if row.get('type')=='trade' and row.get('status') in ('complete','completed') and row.get('transaction_id')}
            all_completed.update(trades)
            records.append(dict(week=week,state='observed',total_records=len(rows),matching_records=len(matches),completed_trades=len(trades)))
        except (OSError,ValueError) as error:
            records.append({'week':week,'state':'unavailable','error_type':type(error).__name__})
    result['seasons'].append(dict(season=league['season'], league_id=league_id, status=league['status'],latest=latest,
        total_rosters=league['total_rosters'], best_ball=settings.get('best_ball'),
        roster_positions=league['roster_positions'], completed_trades=len(all_completed), periods=records,
        completion_id_hashes=sorted(sha256(str(k).encode()).hexdigest() for k in all_completed)))
    league_id=league.get('previous_league_id')
    if not league_id or league_id=='0': break
Path('/workspace/release2348/evidence/public-sleeper-lineage-coverage.json').write_text(json.dumps(result,indent=2)+'\n')
