"""Read bounded public source facts. No owner session or retention probes."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
import json
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import URLError, HTTPError

sources={
 'sleeper_league':'https://api.sleeper.app/v1/league/1313066632158924800',
 'sleeper_picks':'https://api.sleeper.app/v1/league/1313066632158924800/traded_picks',
 'fantasycalc':'https://api.fantasycalc.com/values/current?isDynasty=true&numQbs=2&numTeams=12&ppr=1',
}
def read(source):
 key,url=source
 record={'source':url, 'retrieved_utc':datetime.now(timezone.utc).isoformat()}
 try:
  with urlopen(Request(url, headers={'Accept':'application/json'}),timeout=12) as response:
   record['status']=response.status
   record['source_http_date']=response.headers.get('Date')
   raw=response.read(950001)
   assert len(raw)<=950000,'Bounded public response truncated'
   value=json.loads(raw)
  if key=='sleeper_league':
   record['evidence']={k:value.get(k) for k in ('league_id','name','season','status','total_rosters','roster_positions')}
   record['evidence'].update({k:(value.get('settings') or {}).get(k) for k in ('last_scored_leg','leg')})
  elif key=='sleeper_picks':
   record['exact_rows']=[{k:row.get(k) for k in ('season','round','roster_id','previous_owner_id','owner_id')}
                         for row in value if str(row.get('season'))=='2027' and row.get('round')==1 and row.get('roster_id')==1]
  elif key=='fantasycalc':
   record['scale']='FantasyCalc native units; not DTOS Market points'
   record['exact_rows']=[{'player':r['player']['name'], 'sleeper_id':r['player']['sleeperId'],
                           'raw_current_quote':r.get('value'),'raw_provider_30_day_summary':r.get('trend30Day'),
                           'provider_explicit_quote_date':r.get('updatedAt') or r.get('timestamp')}
                         for r in value if str((r.get('player') or {}).get('sleeperId'))=='4984']
 except HTTPError as error: record.update(status=error.code)
 except URLError as error: record.update(transport_error=type(error.reason).__name__)
 except (AssertionError,ValueError,TypeError,KeyError) as error: record.update(read_error=type(error).__name__)
 return key,record
with ThreadPoolExecutor(max_workers=3) as pool:
 result=dict(pool.map(read,sources.items()))
Path('/workspace/2308-pick-market/release/task-evidence/public-source-original-facts.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
