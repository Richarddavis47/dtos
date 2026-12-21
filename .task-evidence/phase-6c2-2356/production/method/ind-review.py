import sys,json,statistics,collections
from pathlib import Path
w=Path('/dev/shm/2356/out')
sys.argv=[sys.argv[0],str(w)]
sys.path.insert(0,'trade')
from reference import optimize
from availability import available
def assess(i,a,b,g,h,eid):
 x=json.load(open(w/f'pool{i}.json'))
 info={};slots=[t for t in x['slots'] if t!='BN']
 assets={z['id']:z for t in x['teams'].values() for z in t}
 available(assets);mk=optimize(slots,assets)
 def nm(x):return assets[x]['label']
 for r,give,take in [(a,g,h),(b,h,g)]:
  before={p['id'] for p in x['teams'][str(r)] if p['active']}
  after=(before-set(give))|{p for p in take if assets[p]['kind']=='player'}
  assert set(give)<={p['id'] for p in x['teams'][str(r)]}
  weeks=[]
  for j,week in enumerate(x['weeks']):
   solve=mk(j)
   pre,post=solve(before,True),solve(after,True)
   if not pre or not post:weeks.append({'week':week,'delta':None});continue
   weeks.append(dict(week=week,pre=pre[0],post=post[0],delta=round(post[0]-pre[0],5),lost=sorted(nm(p) for p in set(pre[1])-set(post[1])),added=sorted(nm(p) for p in set(post[1])-set(pre[1]))))
  info['owner' if a==r else 'partner']=dict(club=r,capacity=[len(before),len(after),x['cap']],price=sum(assets[p]['value'] for p in give),send=[[p,nm(p),assets[p]['value'],assets[p].get('status')] for p in give],weeks=weeks,mean=round(statistics.fmean(t['delta'] for t in weeks),6) if all(t['delta']!=None for t in weeks) else None)
 return info
import gzip
out={}
for line in gzip.open('evidence/inputs/reference.jsonl.gz'):
 r=json.loads(line);k=r['key']
 if r['status']!='CREDIBLE RECOMMENDATION' or k in out:continue
 out[k]=assess(r['i'],r['a'],r['b'],r['give'],r['take'],k)
 out[k]['reported']=r['changes']
 print(k,[(out[k][s]['mean'],round(v[1],6)) for s,v in zip(['owner','partner'],r['changes'])])
for v in ('08fc7204b618',):
 r=next(json.loads(l) for l in open('probe3.jsonl') if json.loads(l)['key']==v)
 out[v]=assess(3,2,6,r['give'],r['take'],v)
for f in (w/'after').glob('*.json'):
 b=json.load(open(w/'before'/f.name));a=json.load(open(f));seen={r['id'] for r in b['records']}
 for r in a['records']:
  if r['id'] not in seen and r['passed']:
   out[r['id']]=assess(int(f.name[0]),a['config']['active_roster_id'],r['partner'],r['give'],r['take'],r['id']);out[r['id']]['reported']=r['sides']
json.dump(out,open('evidence/inputs/independent-effects.json','w'),indent=2)
