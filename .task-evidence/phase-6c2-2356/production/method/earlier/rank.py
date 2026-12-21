from study import *
from itertools import combinations
from src.core.trade_intelligence.engine.trade_generator import _diverse_shortlist
i=0;d=load(i);pub=prepare(i,d)
with patch('services.trade_intelligence._trade_projection_service',return_value=pub):
 ws=build_trade_workspace(d,2)
 p=dict(active_roster_id=2,partner_roster_id=6,assets_sent=['2029-R2-2','4984','7694'],assets_received=['7523','7547'],strategy='WIN NOW')
 ev=evaluate_trade_request(d,p,workspace=ws,projection_reader=pub)['evaluation']
 fits=ev['dimensions']['strategic_fit']
 print('basis',ev['dimensions']['counterparty_plausibility'].get('reasons'),flush=True)
 print('partner production',json.dumps(fits['partner']['production_evidence'],default=str),flush=True)
 t=next(x for x in ws['pools'][6] if x.asset_id=='7523')
 for lim in (12,18,24):
  a=_diverse_shortlist(ws['pools'][2],t,lim);b=(t,*_diverse_shortlist([x for x in ws['pools'][6] if x!=t],t,lim-1))
  pairs=[]
  def val(g):return sum(s.trade_value for s in g)
  for g in combinations(a,3):
   for h in combinations(b,2):
    if t not in h:continue
    pairs.append((abs(val(g)-val(h)),val(g),val(h),[s.asset_id for s in g],[s.asset_id for s in h]))
  matches=[z for z in pairs if set(z[3])==set(p['assets_sent']) and set(z[4])==set(p['assets_received'])]
  print(lim,'pairs',len(pairs),'match',matches,'strictly closer',sum(z[0]<4 for z in pairs),'equal',sum(z[0]==4 for z in pairs),'perfect',sum(z[0]==0 for z in pairs),'missing',set(p['assets_sent']+p['assets_received'])-set(x.asset_id for x in a+b),flush=True)
