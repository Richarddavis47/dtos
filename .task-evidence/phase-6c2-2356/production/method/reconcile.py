import json,sys,collections
from pathlib import Path
base=Path('/dev/shm/2356/out')
players=json.load(open(base.parent/'feed/players'))
for f in base.glob('pool?.json'):
 x=json.load(open(f))
 for team in x['teams'].values():
  for p in team:
   if p['kind']=='player':
    p['positions']=players[p['id']].get('fantasy_positions') or [p['role']]
 f.write_text(json.dumps(x))
