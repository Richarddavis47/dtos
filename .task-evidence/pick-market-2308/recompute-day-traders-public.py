"""Independent public Sleeper standings control. Retain no private account data."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from decimal import Decimal
import json
from pathlib import Path
from urllib.request import urlopen

base='https://api.sleeper.app/v1/league/1313066632158924800'
def get(path):
    with urlopen(base+path,timeout=12) as f:
        return json.loads(f.read(2_000_000),parse_float=Decimal)
league=get('')
settings=league['settings']
n=league['total_rosters']
done=settings['last_scored_leg']
assert league['season']=='2026' and 2<=done<settings['playoff_week_start']<=18 and n == 10
assert settings.get('league_average_match') in (0,1)
with ThreadPoolExecutor(max_workers=4) as pool:
    paths=['/rosters','/users','/traded_picks']+[f'/matchups/{week}' for week in range(1,done+1)]
    rosters,users,picks,*weeks = list(pool.map(get, paths))
identities={r['roster_id'] for r in rosters}
assert len(identities)==len(rosters)==n
names={u['user_id']: (u.get('metadata') or {}).get('team_name') or u.get('display_name') for u in users}
teams={r['roster_id']:names.get(r['owner_id']) for r in rosters}
records={rid:[0,0,0,Decimal(0)] for rid in identities}
pick=next(p for p in picks if p['season']=='2027' and p['round']==1 and p['roster_id']==1)
assert pick['owner_id']==4
def places(rows):
    assert len({sum(row[:3]) for row in rows.values()})==len({row[2] for row in rows.values()})==1
    return {rid:(1+sum((other[0],other[3])>(values[0],values[3]) for other in rows.values()),
                 sum((other[0],other[3])>=(values[0],values[3]) for other in rows.values()))
            for rid,values in rows.items()}
def score_update(rid, a, b):
    records[rid][0 if a>b else 1 if a<b else 2]+=1
def tier(place):
    def one(rank):
        return 'Late' if rank<=n//3 else 'Early' if rank>n-n//3 else 'Mid'
    return one(place[0]) if one(place[0])==one(place[1]) else 'Undetermined (unresolved tie across tiers)'
coverage={}
qualifications={}
current=None
for week,rows in enumerate(weeks,1):
    coverage[str(week)] = len(rows)
    assert {row['roster_id'] for row in rows}==identities and len(rows)==n
    pairs=defaultdict(list)
    for row in rows:
        points=Decimal(row['custom_points'] if row.get('custom_points') is not None else row['points'])
        pairs[row['matchup_id']].append((row['roster_id'],points))
        records[row['roster_id']][3]+=points
    assert None not in pairs and all(len(pair)==2 for pair in pairs.values())
    for (rid,a),(other,b) in pairs.values():
        score_update(rid,a,b)
        score_update(other,b,a)
    if settings['league_average_match']:
        values=sorted(points for pairs in pairs.values() for _,points in pairs)
        median=(values[n//2-1]+values[n//2])/2
        for pair in pairs.values():
            for rid,points in pair:
                score_update(rid,points,median)
    if week >= done-1:
        place=places(records)[1]
        qualifications[str(week)]={'placements':place,'tier':tier(place),'record':records[1][:3],
                                   'summed_scoring':str(records[1][3])}
owned={r['roster_id']:[r['settings'][k] for k in ('wins','losses','ties')]+[
       Decimal(r['settings']['fpts'])+Decimal(r['settings'].get('fpts_decimal') or 0)/100] for r in rosters}
reconciled=all(records[rid][:3]==owned[rid][:3] for rid in identities) and places(records)==places(owned)
result={'scope':'Native public Sleeper reconciliation; independent source check without signed-in DTOS acceptance',
        'observed_utc':datetime.now(timezone.utc).isoformat(),'league_id':league['league_id'],'league':league['name'],
        'last_completed':done,'median_scoring':settings['league_average_match'],'rows_per_week':coverage,
        'original_franchise':teams[1],'holder':teams[4],'pick':{k:pick[k] for k in ('season','round','roster_id','owner_id')},
        'all_franchise_records_and_placements_reconcile':reconciled,
        'exact_pick_standings_basis':qualifications if reconciled else {}}
p=Path('/workspace/2308-pick-market/release/task-evidence/day-traders-public-standings.json')
p.write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
