"""Recount exact ownership and capacity. IR statuses belong to the new capture only."""
from pathlib import Path
import csv,collections,json,gzip
I=Path(__file__).resolve().parent/'inputs'; D=I.parent/'results'
get=lambda n:json.load(open(I/(n+'.json')))
sources=get('source-hashes')
if not all(sources['prior'][f'{i}{kind}']==sources['matched'][f'{i}{kind}'] for i in range(4) for kind in ('rosters','picks')):raise ValueError('different membership')
occ=[get('occupancy'+str(i)) for i in range(4)]; verified=[get('checks'+str(i)) for i in range(4)]
revised={r['id']:r for r in map(json.loads,open(I/'ir.jsonl'))} if (I/'ir.jsonl').exists() else {}
for sample in ('archive','before','after'):
 if not (I/(sample+'.jsonl.gz')).exists():continue
 out=[]
 counts=collections.Counter()
 for x in map(json.loads,gzip.open(I/(sample+'.jsonl.gz'))):
  i=int(x['search'][0]);settings=occ[i];cap=len(settings['slots'])
  cfg=x['config'];a=str(cfg['active_roster_id'])
  for r in x['records']:
   b=str(r['partner'])
   row=dict(search=x['search'],strategy=cfg.get('strategy'),id=r['id'],owner=a,other=b,capacity=cap)
   shortage=[];can=True;unknown=False
   for j,(side,club,send,take) in enumerate([('owner',a,r['give'],r['take']),('partner',b,r['take'],r['give'])]):
    roster=settings['teams'][club]
    players=[pid for pid in send if '-R' not in pid]
    incoming=[pid for pid in take if '-R' not in pid]
    assert all(pid in roster for pid in players) and not set(incoming)&set(roster)
    reserves=[pid for pid in players if roster[pid] in ('Taxi','IR')]
    active=[pid for pid in players if pid not in reserves]
    pre=sum(v in ('Starter','Bench') for v in roster.values());post=pre+len(incoming)-len(active);need=max(0,post-cap)
    if sample!='archive':
     detail=r['space'][j]
     assert (cap,pre,post,need)==tuple(detail[k] for k in ('configured_active_slots','pre_active_players','post_active_players','additional_spots_to_resolve')),(x['search'],r['id'],side,detail,post)
    if need:shortage.append(side)
    claims=verified[i][club];used,limit=claims['cap']['reserves']['IR']
    ir=[pid for pid,v in claims['status']['IR'].items() if v=='eligible' and pid not in players]
    possible=min(limit-used,len(ir))
    if possible<need:can=False
    if need and limit>used and 'unknown' in claims['status']['IR'].values():unknown=True
    assert not any(v=='eligible' for v in claims['status']['Taxi'].values())
    row.update({side+'_'+k:v for k,v in dict(occupied=pre,post=post,need=need,active_out=' '.join(active),reserve_out=' '.join(reserves),active_in=' '.join(incoming),ir_open=limit-used,ir_options_now=' '.join(ir) if limit>used else '',possible_ir=possible).items()})
   assert bool(shortage)==(r['execution']=='REQUIRES ROSTER RESOLUTION'),(x['search'],r)
   if not shortage:continue
   alt=[v for v in x['records'] if v['partner']==r['partner'] and v['execution']=='NO IDENTIFIED OWNERSHIP OR CAPACITY BLOCKER' and set(v['give'])&set(r['give']) and set(v['take'])&set(r['take'])]
   alt.sort(key=lambda v:(not v['eligible'],-len(set(v['take'])&set(r['take']))-len(set(v['give'])&set(r['give'])),v['id']))
   retry=revised.get(r['id']) if sample!='archive' and cfg.get('strategy')=='WIN NOW' else None
   if retry:assert can
   category='B' if can else 'F'
   if retry:
    if retry['status'] in ('COUNTERPARTY LIMITED','STRATEGICALLY POOR'):category='D'
    elif retry['status']=='CREDIBLE RECOMMENDATION' and all(o[:2]==n for o,n in zip(retry['original'],retry['revised'])):category='E'
   row.update(side='+'.join(shortage),status=r['status'],category=category,ir_recheck=retry['status'] if retry else '',partial_ir_data=unknown,other_shape=alt[0]['id'] if alt else '',other_shape_status=alt[0]['status'] if alt else '',release_cost='no drop assumption')
   out.append(row)
 for group in [out,[v for v in out if v['strategy']=='WIN NOW']]:
  print(sample,len(group),len({v['id'] for v in group}),collections.Counter(v['side'] for v in group),collections.Counter(v['category'] for v in group),'other shape',sum(bool(v['other_shape']) for v in group),collections.Counter(v['ir_recheck'] for v in group))
 with open(D/(sample+'-capacity.csv'),'w') as f:
  w=csv.DictWriter(f,fieldnames=list(out[0]));w.writeheader();w.writerows(out)
