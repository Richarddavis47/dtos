"""Disposable benchmark. Bounded chart reads and restart with prepared canonical prices."""
from tests.test_franchise_value import fixture, store, fv, MinimalMetadataStore, pick_fixture
from components.franchise_value import render_value
from pathlib import Path
from datetime import datetime, timezone, timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch
from statistics import median
import os, gc, json, time, resource
def rss():
 return int(Path('/proc/self/statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE')
def now():
 return time.perf_counter()
def stats(samples):
 return dict(median_ms=round(median(samples),3),max_ms=round(max(samples),3),n=len(samples))
def study(n, dbfile):
 data=fixture(n)
 lid=data["league"]["league_id"]=f"benchmark-{n}"
 data['league']['settings']['draft_rounds']=4
 db=MinimalMetadataStore(dbfile)
 market=data['market_data']
 prices=market.setdefault('providers',{}).setdefault('FantasyCalc',{})
 start=datetime.now(timezone.utc)-timedelta(days=67)
 pos=['QB','RB','RB','TE','WR','WR','WR','LB','DL','DB']+(['K','DEF'] if n==12 else [])
 for team in data['teams']:
  owner=team['roster_id']
  team['players']=[]
  for j in range(30):
   pid=str(100000+owner*100+j)
   team['players'].append(dict(id=pid,name=f"Player {owner} number {j}",position=pos[j%len(pos)],roster_slot="Starter" if j<10 else ("IR" if j==28 else "Taxi" if j==29 else "Bench")))
   prices[pid]=dict(value=(j+1)*160+owner*120,confidence=80)
  for year in range(2027,2030):
   for r in range(1,5):
    data['pick_ledger'].append(dict(league_id=lid,season=year,round=r,original_roster_id=owner,current_owner_id=owner))
 # An unquoted pick is intentional. Exercise price gaps and partial displays.
 begin=rss()
 samples=[]
 for i in range(65):
  at=(start+timedelta(days=i)).isoformat()
  for price in prices.values(): price['updated_at']=at
  prices['100100']['value']=1000+i*12
  market['generation']=str(i)
  tm=now()
  store.prepare(data,at,db)
  samples.append((now()-tm)*1000)
 rows=store.history(lid,2026,db)
 assert len(rows)==64 and rows[0]['at']==start.isoformat()
 tip=store.detail(rows[-1],db)
 assert len(tip['teams']['1']['assets'])==42
 assert tip['teams']['1']['groups']['Players'][1]==30
 for i in range(1,11):
  store.prepare(data,(start+timedelta(days=64,minutes=i)).isoformat(),db)
 assert rows==store.history(lid,2026,db)
 ns=store.scope(lid,2026)
 with db.connection() as c:
  payload=c.execute('SELECT sum(length(value)) FROM metadata WHERE namespace=?',(ns,)).fetchone()[0]
 after=rss()
 read=[];views={}
 for i in range(5):
  tm=now()
  restored=MinimalMetadataStore(dbfile)
  assert store.current(data,restored)[-1]==tip
  read.append((now()-tm)*1000)
 with patch.object(store,'storage',return_value=restored):
  for kind in ['value','dynasty']:
   durations=[]
   for i in range(12):
    tm=now()
    html=render_value(data,1,dict(view=kind),None,None)
    assert len(html)>2000 and 'data-franchise-planning' in html
    durations.append((now()-tm)*1000)
   views[kind]=dict(bytes=len(html.encode()),**stats(durations))
 return dict(league_teams=n,players=30,picks=12,observations=len(rows),suppressed_duplicates=10,compressed_payload=payload,sqlite_bytes=dbfile.stat().st_size,avg_per_franchise_point=round(payload/(n*64)),three_seasons_payload=payload*3,ten_seasons_payload=payload*10,rss_start=begin,rss_after_prepare=after,rss_after_reads=rss(),prepare=stats(samples),restore=stats(read),render=views)
out=dict(disposable=True,production=False,scope="Prepared player quotes plus unpriced future picks. Cost includes SQLite writes, bounded chart reads and component rendering. Growth excludes filesystem and index overhead.",limit=int(Path('/sys/fs/cgroup/memory.max').read_text()),runs=[])
assert out['limit']==2147483648
with TemporaryDirectory() as temp:
 for n in (10,12):
  result=study(n,Path(temp)/f'{n}.db')
  gc.collect()
  result["after_cleanup"]=rss()
  out['runs'].append(result)
out['rss_peak']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
out['group_peak']=int(Path('/sys/fs/cgroup/memory.peak').read_text())
out['events']=dict(x.split() for x in Path('/sys/fs/cgroup/memory.events').read_text().splitlines())
assert out['events']['oom']=='0' and out['events']['oom_kill']=='0'
Path('/evidence/task-evidence/value-study.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out))
