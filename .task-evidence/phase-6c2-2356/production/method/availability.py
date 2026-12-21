import json
from pathlib import Path
from collections import Counter
def available(x):
 for p in x.values():
  if p.get('unavailable_now'):p['pts'][0]=None
if __name__=='__main__':
 d=Path('/dev/shm/2356'); players=json.load(open(d/'feed/players'))
 for i in range(4):
  p=d/f'out/pool{i}.json';x=json.load(open(p))
  for team in x['teams'].values():
   for a in team:
    if a['kind']!='player':continue
    stat=players[a['id']];states={str(stat.get(k)).lower() for k in ['status','injury_status']}
    a['unavailable_now']=bool(states&{'inactive','retired','out','o','ir','sus','pup','suspended'})
    a['status']=stat.get('injury_status') or stat.get('status')
  p.write_text(json.dumps(x))
