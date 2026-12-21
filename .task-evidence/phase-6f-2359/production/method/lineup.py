import json,sys,csv
from pathlib import Path
sys.path.insert(0,'candidate')
from src.core.trade_intelligence.lineup import optimal_legal_lineup
from itertools import product
import random
random.seed(2359)
rows=[]
for i in range(4):
  archive=Path('archive/.task-evidence/phase-6d-2357/production/inputs')
  a=json.loads((archive/f'occupancy{i}.json').read_text())['teams']
  pr=json.loads(Path(f'raw/prior{i}.json').read_text())
  for rid,t in pr['teams'].items():
    valid=[k for k,slot in a[rid].items() if slot not in ('IR','Taxi') and k in pr['names']]
    data=[dict(id=k,projected_points=pr['points'].get(k),position=pr['names'][k][1]) for k in valid]
    z=optimal_legal_lineup(data,pr['slots'])
    expected=t['lineup'];observed=round(sum(e.projected_points for e in z.entries),4)
    ids={e.asset_id for e in z.entries}
    rows.append([i,rid,len(data)==t['active'],expected[1],len(z.entries),z.available,expected[0],observed,abs(expected[0]-observed)<.00011,len(ids)==len(z.entries),len(set(expected[2])-{None}-ids),len(set(t['submitted'])-ids)])
print('OPTIMAL',len(rows),sum(x[8] for x in rows),[r for r in rows if not r[8] or not r[2]][:5])
with open('results/lineup.csv','w') as f:
 c=csv.writer(f);c.writerow('league club sizes_agree reference_coverage dtos_coverage available reference_subtotal dtos_subtotal same no_duplicate changed_from_reference submitted_outside_optimum'.split());c.writerows(rows)
for slots in [['QB','RB','WR','SUPER_FLEX'],['QB','FLEX','REC_FLEX','TE'],['QB','QB','WRRB_FLEX','FLEX'],['K','DEF','WR','TE']]:
 for j in range(60):
    from itertools import permutations
    pl=[dict(id=str(n),position=random.choice(['QB','RB','WR','TE','K','DEF']),projected_points=random.choice([None,-1.4,0,2,4,7.75,14.25])) for n in range(7)]
    if j%2==0:pl[0]['fantasy_positions']=['WR','TE'];pl[0]['position']='WR'
    def fits(k,s):
        p=pl[k]
        return p['projected_points']!=None and bool(set(p.get('fantasy_positions',[p['position']]))&set({'FLEX':'WR RB TE','SUPER_FLEX':'QB WR RB TE','WRRB_FLEX':'WR RB','REC_FLEX':'WR TE'}.get(s,s).split()))
    best=max((sum(k>=0 for k in perm),sum(pl[k]['projected_points'] for k in perm if k>=0)) for perm in product(*[[-1]+[k for k in range(7) if fits(k,s)] for s in slots]) if len(set(perm)-{-1})==sum(k>=0 for k in perm))
    z=optimal_legal_lineup(pl,slots)
    obs=(len(z.entries),round(sum(x.projected_points for x in z.entries),5))
    if obs[0]!=best[0] or abs(obs[1]-best[1])>1e-5:print("MISMATCH",slots,j,best,obs)
print("LEGAL",240)