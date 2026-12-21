import sys,os
from pathlib import Path
sys.path.insert(0,'trade')
import reference as ref
import json
def correct(s,t):
 for p in t.values():
  if p.get('unavailable_now'):p['pts'][0]=None
 return normal(s,t)
normal=ref.optimize
ref.optimize=correct
for i in range(4):
 known={json.loads(l)['key'] for f in [f'trade/{z}{i}.jsonl' for z in ('ref','marginal','diff')] for l in open(f)}
 with open(f'trade/correct{i}.jsonl','w') as f:
  for row in ref.select(i):
   if row['key'] not in known:print(json.dumps(row),file=f)
