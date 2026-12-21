"""Isolated IR sensitivity, no private preferences or change to real rosters."""
from study import *
from services.trade_search_policy import classify
from services.trade_intelligence import build_trade_evidence_context
from collections import defaultdict
for i in [1,2]:
 d=load(i)
 eligibility=json.load(open('checks'+str(i)))
 groups=defaultdict(dict)
 for p in sorted(Path('before').glob(f'{i}-*.json')):
  x=json.load(open(p));c=x['config'];a=c['active_roster_id']
  if c.get('strategy')!='WIN NOW':continue
  for r in x['records']:
   if r['execution']!='REQUIRES ROSTER RESOLUTION':continue
   b=r['partner']
   moves=[]
   for j,(club,sent) in enumerate([(a,r['give']),(b,r['take'])]):
    n=r['space'][j]['additional_spots_to_resolve']
    if n:
     f=eligibility[str(club)]
     used,limit=f['cap']['reserves']['IR']
     available=sorted(pid for pid,s in f['status']['IR'].items() if s=='eligible' and pid not in sent)
     if min(len(available),limit-used)<n:break
     moves.extend((club,pid) for pid in available[:n])
   else:
    if moves:groups[tuple(moves)][r['id']]=(a,b,r)
 print('planned',i,len(groups),sum(map(len,groups.values())),flush=True)
 pub=prepare(i,d)
 with patch('services.trade_intelligence._trade_projection_service',return_value=pub):
  for moves,items in groups.items():
   revised=deepcopy(d)
   revised.pop('team_strength',None)
   for club,pid in moves:
    pl=next(p for p in revised['teams'][club-1]['players'] if p['id']==pid)
    assert pl['roster_slot']=='Bench'
    pl['roster_slot']='IR'
   with patch('services.global_evidence.retained_global_evidence',return_value=None):prepare_for_data(pub,revised)
   active=None
   for rid,(a,b,r) in items.items():
    if active!=a:
     ws=build_trade_workspace(revised,a);active=a
     evidence=build_trade_evidence_context(revised,(asset for pool in ws['pools'].values() for asset in pool))
    payload=dict(active_roster_id=a,partner_roster_id=b,assets_sent=r['give'],assets_received=r['take'],strategy='WIN NOW')
    ev=evaluate_trade_request(revised,payload,workspace=ws,evidence_context=evidence,projection_reader=pub)['evaluation']
    sides=ev['multi_horizon_impact']['sides']
    print(json.dumps(dict(id=rid,i=i,moves=moves,reason=ev['recommendation_trace']['rule_reasons'],status=classify(ev),execution=ev['legality']['execution_status'],original=r['sides'],revised=[[ev['lineup_impact'][who].get('delta'),ev['dimensions']['strategic_fit'][who]['production_evidence'].get('mean_weekly_delta')] for who in ('active','partner')],space=[sides[who]['roster_capacity'] for who in ('active','partner')])),flush=True)
