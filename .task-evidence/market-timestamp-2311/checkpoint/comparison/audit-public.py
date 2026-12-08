"""Bounded public sources and read-only inspection availability, no secrets saved."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import HTTPError

league='1313066632158924800'
sleeper='https://api.sleeper.app/v1/league/'+league
fc='https://api.fantasycalc.com/values/current?isDynasty=true&numQbs=2&numTeams=12&ppr=1'

def read(url, *, headers=None):
    try:
        with urlopen(Request(url,headers=headers or {}), timeout=15) as r:
            return r.status, {k:r.headers[k] for k in ('Date','Age','Last-Modified','ETag') if k in r.headers}, json.load(r)
    except HTTPError as exc:
        return exc.code, {}, None

with ThreadPoolExecutor(max_workers=8) as pool:
    urls=[fc,sleeper,sleeper+'/rosters',sleeper+'/users',*[sleeper+'/transactions/'+str(x) for x in (11,12,13,14)]]
    fetched=dict(zip(urls,pool.map(read, urls)))
now=datetime.now(timezone.utc).isoformat()
quotes=[]
rows=fetched[fc][2] or []
for row in rows:
    p=row.get('player') or {}
    if p.get('sleeperId') in {'4984','9509'}:
        quotes.append(dict(player=p.get('name'),sleeper_id=p.get('sleeperId'),provider_id=p.get('id'),
                           native_value=row.get('value'),native_30_day_field=row.get('trend30Day'),
                           top_level_fields=sorted(row)))
ls=fetched[sleeper][2] or {}
names={}
for u in fetched[sleeper+'/users'][2] or []:
    names[u['user_id']]=((u.get('metadata') or {}).get('team_name') or u.get('display_name') or '').casefold()
ids={r['roster_id']:names.get(r['owner_id']) for r in fetched[sleeper+'/rosters'][2] or []}
needle={rid for rid,name in ids.items() if name and any(term in name for term in ('markgus','connecticut clam'))}
trades=[]
for wk in (11,12,13,14):
    url=sleeper+'/transactions/'+str(wk)
    for row in fetched[url][2] or []:
        if row.get('type')=='trade' and row.get('status')=='complete' and len(needle)==2 and needle <= set(row.get('roster_ids') or []):
            trades.append(dict(week=wk,**{k:row.get(k) for k in ('transaction_id','status','status_updated','roster_ids','adds','drops','draft_picks')}))
auth=os.environ.get('DTOS_CLOUD_INSPECTION_AUTH')
inspect_url='https://dtos.onrender.com/api/inspect/live/health'
inspection=read(inspect_url,headers={'X-DTOS-Inspection-Auth':auth} if auth else {})
out=dict(observed_at=now, fantasycalc=dict(url=fc, status=fetched[fc][0], headers=fetched[fc][1],
    player_quotes=quotes, observed_source_update=None, headers_are_http_transport_observations=True),
    sleeper=dict(league_id=league, season=ls.get('season'),num_teams=ls.get('total_rosters'),
        superflex='SUPER_FLEX' in (ls.get('roster_positions') or []),ppr=(ls.get('scoring_settings') or {}).get('rec'),
        requested_weeks=[11,12,13,14],matched_completed_trades=trades),
    inspection=dict(url=inspect_url,status=inspection[0],credential_available=bool(auth)))
Path('public-sources-original.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
