import asyncio,httpx,json,time,os,hashlib,sys
from datetime import datetime,timezone
from pathlib import Path
from src.core.data_platform.provider_activation import refresh_public_market
from src.core.projection_intelligence.sleeper_provider import *
from concurrent.futures import ThreadPoolExecutor
p=Path('/dev/shm/2357/feed')
def save(k,d): (p/k).write_text(json.dumps(d))
def log(k,d):print(k,d,flush=True)
async def mkt():
 async with httpx.AsyncClient(timeout=30) as c:
  m=await refresh_public_market(c);save('market',m)
  log('market',{k:len(v) for k,v in m['providers'].items()})
def fetch(args):
 k,path=args
 try:
  r=httpx.get('https://api.sleeper.app/'+path,timeout=35);r.raise_for_status();d=r.json()
  save(k,d);log(k,(len(d),r.headers.get('date'),hashlib.sha256(r.content).hexdigest()))
  return d
 except Exception as e:log(k,type(e).__name__);return None
if __name__=='__main__':
 log('start',datetime.now(timezone.utc))
 names=json.loads(os.environ['LEAGUES'])
 params='?season_type=regular&'+'&'.join('position%5B%5D='+x for x in 'QB RB WR TE FLEX K DEF'.split())
 todo=[('nfl','v1/state/nfl'),('players','v1/players/nfl')]+[(str(i)+k,'v1/league/'+lid+path) for i,lid in enumerate(names) for k,path in [('league',''),('rosters','/rosters'),('picks','/traded_picks')]]
 with ThreadPoolExecutor(max_workers=3) as ex:
  fut=ex.submit(asyncio.run,mkt())
  list(ex.map(fetch,todo))
  fut.result()
