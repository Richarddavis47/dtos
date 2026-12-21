import json,itertools,collections
from pathlib import Path
from itertools import combinations
I=Path('evidence/inputs')
w=Path('/dev/shm/2356/out')
def get(k):return json.loads((w/k).read_text())
def save(k,z):(I/k).write_text(json.dumps(z,indent=2))
d=get('pool0.json')
names={};positions={}
for i in range(4):
 teams=get(f'pool{i}.json')['teams']
 names[i]={p['id']:p['label'] for t in teams.values() for p in t}
 positions[i]={p['id']:p['role'] for t in teams.values() for p in t}
save('names.json',[names,positions])
g={'4984','7694','2029-R2-2'}; h={'7523','7547'}
p={e['id']:e for t in d['teams'].values() for e in t}
val=lambda z:sum(p[x]['value'] for x in z)
gap=abs(val(g)-val(h))
summary={}
for name in ['0-main-6','0-main-8']:
 a=get(name+'.trace');st=[]
 for row in a['batches']:
  if row['partner']!=6:continue
  diag=row['diagnostics'];x=diag['shortlisted_asset_ids'];t=row['thesis']; sg=t['send']['asset_id'] if t else None;th=t['receive']['asset_id'] if t else '7523'
  missing=sorted(g-set(x['sent'])| (h-set(x['received'])))
  eligible=not missing and (sg is None or sg in g) and th in h
  counts=collections.Counter()
  if eligible:
   for give in combinations(x['sent'],3):
    if sg and sg not in give:continue
    for take in combinations(x['received'],2):
     if th not in take:continue
     counts['pairs']+=1
     if t and (sum(p[v]['active'] for v in give)<sum(p[z]['kind']=='player' for z in take) or sum(p[v]['active'] for v in take)<sum(p[z]['kind']=='player' for z in give)):continue
     counts['admissible']+=1;v=abs(val(give)-val(take))
     counts['closer']+=v<gap;counts['equal']+=v==gap;counts['exact']+=v==0
  st.append(dict(phase=row['phase'],seed=[sg,th],out=x['sent'],incoming=x['received'],missing=missing,anchors_and_pool=eligible,counts=counts,shape_slots=diag['per_shape_limit'],batch=row['proposals']))
 summary[name]=dict(partner=6,market_gap=gap,stages=st,full=len(a['ordered']),exact_evaluated=any(set(r[1])==g and set(r[2])==h for r in a['ordered']))
 print(name,[(s['phase'],s['counts']) for s in st if s['anchors_and_pool']])
z=get('3-main-9.trace')
summary['3-main-9']=[dict(phase=n,priority=[(v['send']['asset_id'],v['receive']['asset_id']) for v in d['theses'] if v['partner_id']==10],supply={v['send']['asset_id']:[len(v['send']['weeks']),sum(not r['donor_optimal_starter'] for r in v['send']['weeks'])] for v in d['theses']+d['omitted_theses'] if v['partner_id']==10 and v['send']['weeks']}) for n,d in enumerate(z['discoveries'])]
save('construction-traces.json',summary)
print(summary['3-main-9'])
previous=json.load(open('../release2355/source-hashes.json'))['matched'];matched=json.load(open('hashes.json')); dif={'previous':previous,'matched':matched}
Path('source-hashes.json').write_text(json.dumps(dif,indent=2));save('source-hashes.json',dif)
print('matched',sorted(k for k in previous if matched.get(k)==previous[k]))
