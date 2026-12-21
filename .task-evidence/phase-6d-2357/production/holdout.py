import csv,json,statistics
from pathlib import Path
I=Path(__file__).resolve().parent/'inputs'
D=I.parent/'results'
rows=[]
for i in range(4):
 o,n=[json.load(open(I/f'blind-{k}-{i}.study')) for k in ['old','new']]
 assert o['a']==n['a'] and o['calls']==n['calls']==0
 prior,new=[{v['id']:v for v in side['rows']} for side in [o,n]]
 assert all(prior[k]==new[k] for k in prior.keys()&new.keys())
 a,b=[set(v['id'] for v in x['rows'] if v['status']=='CREDIBLE RECOMMENDATION') for x in [o,n]]
 rows.append(dict(league=i,owner=o['a'],old_full=len(prior),new_full=len(new),old_primary=o['count'],new_primary=n['count'],old_credible=len(a),new_credible=len(b),added=' '.join(sorted(b-a)),lost=' '.join(sorted(a-b)),old_s=o['sec'],new_s=n['sec'],old_providers=o['calls'],new_providers=n['calls']))
with open(D/'blind.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
