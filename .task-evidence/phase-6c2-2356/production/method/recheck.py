"""Additional stratified replacement study, offline only."""
from reference import *
def investigate(i):
 x=json.load(open(base/f'pool{i}.json'));teams={int(k):v for k,v in x['teams'].items()}
 tab={p['id']:p for pp in teams.values() for p in pp}
 for p in tab.values():
  if p.get('unavailable_now'):p['pts'][0]=None
 slots=[s for s in x['slots'] if s!='BN']; solve=optimize(slots,tab)
 weights=[solve(k) for k in range(len(x['weeks']))]
 pool={a:set(p['id'] for p in t if p['active']) for a,t in teams.items()}
 starts={a:[w(r,True) for w in weights] for a,r in pool.items()}
 count={p:sum(p in v[1] for v in starts[a] if v) for a,t in pool.items() for p in t}
 def change(a,g,h):
  team=(pool[a]-set(g))|set(h)
  return [round(t-v[0],6) if v and t!=None else None for w,v in zip(weights,starts[a]) for t in [w(team)]]
 def price(p):return tab[p]['value']
 def role(p):return tab[p]['role']
 def ordered(r):return sorted(p for p in pool[r] if price(p)!=None)
 def roletop(r):
  ret=[]
  for k in sorted(set(role(z) for z in ordered(r))):
   ret.extend(sorted((z for z in ordered(r) if role(z)==k and any(v!=None for v in tab[z]['pts'])),key=lambda z:(-count[z],-price(z),z))[:2])
  return ret
 def mean(z):return round(sum(z)/len(z),6) if None not in z else None
 sources=[r for r in csv.DictReader(open('trade/funnel.csv')) if r['search'].startswith(str(i)+'-')]
 a0=int(next(r['club'] for r in sources if r['strategy']=='WIN NOW'))
 held=next(a for a in teams if a not in {int(r['club']) for r in sources} and len(pool[a])==x['cap'])
 for a in [a0,held]:
  picks=sorted(p['id'] for p in teams[a] if p['kind']=='pick' and p['value']!=None)
  if not picks:continue
  for b in teams:
   if a==b or len(pool[b])>x['cap']:continue
   kept={};examined=0;opportunities=0
   def add(g,h,pricegap,kind):
    nonlocal opportunities
    u,v=change(a,g,h),change(b,h,g)
    if mean(u)==None or mean(v)==None:return
    opportunities+=1
    merits=[('net',mean(u)+mean(v)),('owner',mean(u)+min(mean(v),0)),('cushion',min(mean(u),mean(v)+3))]
    for method,weight in merits:
     key=(kind,method);s=(weight,mean(u),-abs(pricegap),g,h)
     if key not in kept or kept[key][0]<s:kept[key]=(s,u,v)
   for t in ordered(b):
    for give in ordered(a):
     pick=min(picks,key=lambda k:(abs(price(give)+price(k)-price(t)),k))
     gap=price(t)-price(give)-price(pick)
     examined+=len(picks)
     if abs(gap)<=max(25,price(t)*.04):add((give,pick),(t,),gap,'buy')
   for anchor in roletop(a):
    for back in roletop(b):
     if role(anchor)!=role(back) or price(anchor)<=price(back):continue
     for upgrade in roletop(b):
      if role(back)==role(upgrade) or not count[upgrade]:continue
      rest=price(back)+price(upgrade)-price(anchor)
      if rest<=0:continue
      options=[]
      for other in ordered(a):
       if count[other] or role(other)==role(anchor):continue
       for pick in picks:
        gap=rest-price(other)-price(pick)
        options.append((abs(gap),other,pick,gap));examined+=1
      for distance,other,pick,gap in sorted(options)[:2]:
       if distance<=max(30,(price(back)+price(upgrade))*.035):
        add((anchor,other,pick),(back,upgrade),gap,'replace_'+role(anchor))
   out={}
   for k,((w,mm,ng,g,h),u,v) in kept.items():
    key=canonical(i,a,b,g,h)
    r=out.setdefault(key,dict(i=i,a=a,b=b,holdout=a!=a0,key=key,give=g,take=h,deltas=[u,v],families=[],names=[[tab[p]['label'] for p in side] for side in [g,h]]))
    r['families'].append('/'.join(k))
   print(i,a,b,examined,opportunities,len(out),flush=True)
   yield from out.values()
for i in range(4):
 with open(f'trade/complete{i}.jsonl','w') as f:
  for row in investigate(i):print(json.dumps(row),file=f)
