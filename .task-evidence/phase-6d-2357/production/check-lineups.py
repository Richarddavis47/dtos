"""Independent binary assignment via SciPy. No DTOS imports or roster-count substitutions."""
import sys, json,csv,statistics
from pathlib import Path
import numpy as np
from scipy.optimize import linear_sum_assignment
root=Path(__file__).resolve().parent
I=root/'inputs';D=root/'results'
elig={'FLEX':{'RB','TE','WR'},'WRRB_FLEX':{'WR','RB'},'REC_FLEX':{'TE','WR'},'SUPER_FLEX':{'RB','TE','WR','QB'}}
def solve(slots,rows,ids):
 cols=sorted(ids)
 raw=np.array([[rows[p]['canonical_projection'] if set(rows[p]['fantasy_positions'] or [rows[p]['position']])&elig.get(slot,{slot}) else -1e6 for p in cols] for slot in slots])
 r,c=linear_sum_assignment(raw,maximize=True)
 if len(r)!=len(slots) or raw[r,c].min()<-1e5:return None,[]
 return round(float(raw[r,c].sum()),5),[cols[i] for i in c]
def read(fn):return json.load(open(fn))
if len(sys.argv)>1:
 W=Path(sys.argv[1]);records={}
 for item in read(I/'targets.json'):
  k=item['key'];v=read(W/(k+'.dto'))
  context=v['lineup_detail_context']
  ctx={a:context[a] for a in ('required_slots','identities','rosters')}
  ctx['weeks']={w:q['players'] for w,q in context['weeks'].items()}
  sides={}
  for side,s in v['multi_horizon_impact']['sides'].items():
   out={}
   for w,ph in s['weekly'].items():
    out[w]={}
    for label in ('pre','post'):
     m=ph[label];o=m['optimal'];rc=m['reserve_capacity']
     out[w][label]=dict(optimal=o['projected_points'],starters=[a['asset_id'] for a in o['entries']],reserves=[e['asset_id'] for e in rc['entries']],excluded=m['coverage']['excluded_player_ids'],byes=m.get('known_bye_player_ids',[]))
   sides[side]=dict(weeks=out,space=s['roster_capacity'],playoff=s['horizons']['playoff_window']['delta'])
  records[k]=dict(ctx=ctx,sides=sides,customer=v.get('decision_depth'),eligible=v['generated_trade_eligible'],grade=v['recommendation'],market=v['values'],why=v['recommendation_trace']['rule_reasons'])
 (I/'qualifiers.json').write_text(json.dumps(records,separators=(',',':')))
historic=read(I/'independent-effects.json')
records=read(I/'qualifiers.json')
ledger=[];rollup=[];validated=0
for k,v in records.items():
 c=v['ctx']; names=c['identities'];slots=c['required_slots']
 record=dict(id=k,eligible=v['eligible'],grade=v['grade'],market_out=v['market']['sent'],market_in=v['market']['received'])
 for side,d in v['sides'].items():
  changes=[];lost=[];uncovered=[]
  for w,ph in d['weeks'].items():
   pool=c['weeks'][w]
   results={}
   for phase,p in ph.items():
    ids=set(c['rosters'][side][phase])-set(p['byes'])-set(p['excluded'])
    active={pid for pid in ids if pid in pool and pool[pid]['compatible'] and pool[pid]['canonical_projection'] is not None}
    total,assigned=solve(slots,pool,active)
    assert total is not None and abs(total-p['optimal'])<.0001,(k,side,w,phase,total,p['optimal'])
    validated+=1
    starters=set(p['starters']);bench={pid for pid in active-starters if pool[pid]['availability']=='active'}
    assert len(starters)==len(slots) and starters<=active and abs(sum(pool[pid]['canonical_projection'] for pid in starters)-total)<.0001
    assert not starters.intersection(p['reserves'])
    qbs=lambda ids:sorted(pid for pid in ids if pool[pid]['position']=='QB')
    label=lambda ids:' + '.join(names[j] or j for j in sorted(ids))
    sensitive={}
    for pid in sorted(starters):
     new,chosen=solve(slots,pool,starters.union(bench)-{pid})
     sensitive[names[pid] or pid]=[None,None] if new is None else [round(new-total,4),label(set(chosen)-starters)]
    results[phase]=(total,len(qbs(bench)),len(p['reserves']),starters)
    ledger.append(dict(id=k,side=side,week=w,phase=phase,points=total,qb_starters=label(qbs(starters)),active_projected_qb_bench=label(qbs(bench)),coverage=len(p['reserves']),status_dependent=label(j for j in starters if pool[j]['availability']!='active'),absent_player_to_delta_and_entrant=json.dumps(sensitive,sort_keys=True)))
   a,b=results.values()
   if a[1] and not b[1]:uncovered.append(w)
   if b[2]<a[2]:lost.append(w)
   changes.append(round(b[0]-a[0],5))
   ledger[-1]['entered']=label(b[3]-a[3]);ledger[-1]['left']=label(a[3]-b[3])
  orig=historic[k]['owner' if side=='active' else 'partner']
  record.update({side+'_'+j:z for j,z in dict(send=' + '.join(row[1] for row in orig['send']),archive_mean=orig['mean'],archive_week=orig['weeks'][0]['delta'],week=changes[0],avg=round(statistics.fmean(changes),5),weekly=' '.join(map(str,changes)),playoffs=d['playoff'],lost_backup_weeks=' '.join(lost),lost_final_bench_qb_weeks=' '.join(uncovered),post=d['space']['post_active_players'],cap=d['space']['configured_active_slots'],needed=d['space']['additional_spots_to_resolve']).items()})
 rollup.append(record)
for k,rows in [('lineups',ledger),('review',rollup)]:
 with open(D/(k+'.csv'),'w') as f:
  writer=csv.DictWriter(f,fieldnames=list(rows[-1]));writer.writeheader();writer.writerows(rows)
print(len(records),'exchanges',validated,'phase/team/week optimal totals match,',len(ledger),'coverage observations')
