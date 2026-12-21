"""Independent bounded selection. No DTOS imports or production shortlist."""
import csv,json,itertools,random,sys,statistics,hashlib,collections,os,time
from pathlib import Path
from scipy.optimize import linear_sum_assignment
import numpy as np
base=Path(sys.argv[1])
def optimize(slots,pool):
 elig={'FLEX':{'WR','TE','RB'},'SUPER_FLEX':{'WR','TE','RB','QB'},'WRRB_FLEX':{'WR','RB'},'REC_FLEX':{'WR','TE'}}
 def wk(k):
  index=[pid for pid,a in pool.items() if a['kind']=='player' and a['active'] and a['pts'][k] is not None]
  z=np.array([[pool[x]['pts'][k] if set(pool[x].get('positions') or [pool[x]['role']]) & elig.get(slot,{slot}) else -1e4 for x in index] for slot in slots])
  lookup={x:t for t,x in enumerate(index)}
  def solve(ids,full=False):
   cols=[lookup[x] for x in sorted(ids) if x in lookup]
   f=z[:,cols];ii,jj=linear_sum_assignment(f,maximize=True)
   if len(ii)!=len(slots) or f[ii,jj].min()<-5000:return None
   val=round(float(f[ii,jj].sum()),6)
   return (val,[index[cols[j]] for j in jj]) if full else val
  return solve
 return wk
def canonical(i,a,b,g,h):return hashlib.sha256(str((i,a,b,sorted(g),sorted(h))).encode()).hexdigest()[:12]
def select(i):
 x=json.load(open(base/f'pool{i}.json'));n=len(x['weeks']); teams={int(k):v for k,v in x['teams'].items()};allp={p['id']:p for team in teams.values() for p in team}
 slots=[s for s in x['slots'] if s!='BN']; wk=optimize(slots,allp);weights=[wk(k) for k in range(n)]
 rosters={k:{p['id'] for p in team if p['active']} for k,team in teams.items()}
 for k in teams:
  assert len(rosters[k])==sum(p['active'] for p in teams[k])
 baseline={k:[w(r) for w in weights] for k,r in rosters.items()}
 targs=[r for r in csv.DictReader(open('trade/funnel.csv')) if r['search'].startswith(str(i)+'-')]
 a0=int(next(r['club'] for r in targs if r['strategy']=='WIN NOW'))
 other=next(a for a in teams if a not in {int(r['club']) for r in targs} and len(rosters[a])==x['cap'])
 targets=set(r['target_id'] for r in targs if r['strategy']=='WIN NOW' and r['target_id'])
 for a in [a0,other]:
  for b in teams:
   if a==b:continue
   rng=random.Random(6171+10000*i+100*a+b)
   def items(r,k):
    return sorted([p['id'] for p in teams[r] if p['value']!=None and p['kind']==k and (k=='pick' or p['active'])])
   ap,bp=items(a,'player'),items(b,'player'); ca,cb=items(a,'pick'),items(b,'pick')
   classes=collections.defaultdict(list)
   def val(g):return sum(allp[p]['value'] for p in g)
   def twos(players):return list(itertools.combinations(players,2))
   def ones(players):return [(v,) for v in players]
   def fits(g,h):
    delta=sum(allp[v]['active'] for v in h)-sum(allp[v]['active'] for v in g)
    return len(rosters[a])+delta<=x['cap'] and len(rosters[b])-delta<=x['cap']
   def score(g,h):
    ds=[]
    for r,t,f in [(a,g,h),(b,h,g)]:
     new=rosters[r].difference(t).union(f)
     change=[round(u-v,5) if u!=None and v!=None else None for w,v in zip(weights,baseline[r]) for u in [w(new)]]
     ds.append(change)
    return ds
   def add(fam,g,h):
    if not fits(g,h):return
    ds=score(g,h);delta=val(h)-val(g)
    def means(z):return statistics.fmean(q for q in z if q!=None) if any(v!=None for v in z) else -1000
    u,v=map(means,ds)
    item=(g,h,ds,delta)
    classes[fam].append((min(u,v),u+v,-abs(delta),g,h,item))
    if fam!='mini' and a==a0 and targets.intersection(g+h):
     classes['anchored'].append((u+min(0,v),u,-abs(delta),g,h,item))
   for g,h in itertools.product(ones(rng.sample(ap,2)),ones(rng.sample(bp,2))):add('mini',g,h)
   def matched(fam,pairs,others,limit):
    # Exhaust price pairing within independent drawn strata first. Then sample evenly.
    candidates=set()
    for g in pairs:
     for h in others:
      if abs(val(g)-val(h))<=max(25,0.06*max(val(g),val(h))):candidates.add((g,h))
    for g,h in rng.sample(sorted(candidates),min(limit,len(candidates))):add(fam,g,h)
   def sub(z,n):return rng.sample(z,min(n,len(z)))
   matched('same_count',ones(ap),ones(bp),42)
   matched('multiple',sub(twos(ap),110),sub(twos(bp),110),90)
   matched('consolidate',twos(ap),ones(bp),24)
   matched('expand',ones(ap),twos(bp),24)
   matched('buy',[(p,c) for p in ap for c in ca],ones(bp),35)
   matched('sell',ones(ap),[(p,c) for p in bp for c in cb],35)
   matched('capital',ones(ap),ones(cb),15)
   matched('pick',ones(ca),ones(bp),15)
   # Two-for-two with exact future compensation. Deliberately include every QB swap.
   for side,aa,bb,capital in [(0,ap,bp,ca),(1,bp,ap,cb)]:
    if not capital:continue
    pairs=[]
    for g,h in itertools.product(sub(twos(aa),100),sub(twos(bb),100)):
     gap=val(h)-val(g)
     if gap>0:pairs.append((g,h,gap))
    q=[]
    for qa in [p for p in aa if allp[p]['role']=='QB']:
     for qb in [p for p in bb if allp[p]['role']=='QB']:
      for l,m in itertools.product(aa,bb):
       if 'QB' in (allp[l]['role'],allp[m]['role']): continue
       g,h=(qa,l),(qb,m);gap=val(h)-val(g)
       if gap>0:q.append((g,h,gap))
    for family,pairlist in [('plus_pick',pairs),('qb_swap',q)]:
     choices=set()
     for g,h,gap in pairlist:
      pick=min(capital,key=lambda c:(abs(gap-val([c])),c))
      if abs(gap-val([pick]))<=max(18,val(h)*.025):choices.add((tuple(sorted(g+(pick,))),tuple(sorted(h))))
     for g,h in sub(sorted(choices),110):
      if side:g,h=h,g
      add(family,g,h)
   merged={}
   for family,rows in classes.items():
    rows.sort(reverse=True)
    retained=rows if family=='mini' else [rows[0],max(rows,key=lambda r:(r[1],r[0],r[2])),rng.choice(rows)]
    if family in ('multiple','qb_swap','plus_pick','anchored'):retained+=sorted(rows,key=lambda r:(r[1]+r[0],r[2]),reverse=True)[:4]
    for *_,(g,h,ds,gap) in retained:
     k=canonical(i,a,b,g,h)
     row=merged.setdefault(k,dict(i=i,a=a,b=b,holdout=a!=a0,key=k,give=g,take=h,deltas=ds,gap=gap,families=[],names=[[allp[p]['label'] for p in ids] for ids in [g,h]]))
     row['families'].append(family)
   print(i,a,b,len(merged),dict((k,len(v)) for k,v in classes.items()),flush=True)
   for row in merged.values():yield row
if __name__=='__main__':
 for i in range(int(os.getenv("FROM_IDX","0")),4):
  with open(f'trade/ref{i}.jsonl','w') as f:
   for row in select(i):print(json.dumps(row),file=f)
