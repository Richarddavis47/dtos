from study import *
from services.trade_candidate_admission import admit_workspace
from src.core.intelligence.team_strength import compatible_profile
from src.core.trade_intelligence.engine.trade_generator import _diverse_shortlist
from services.trade_search_policy import classify
from pathways import tier_down
import csv
for i in range(4):
 d=load(i);pub=prepare(i,d)
 with patch('services.trade_intelligence._trade_projection_service',return_value=pub):
  for r in csv.DictReader(open('/audit/funnel.csv')):
   if not (int(r['search'][0])==i and r['strategy']=='WIN NOW' and r['workflow']=='trade_for'): continue
   a=int(r['club']);ws=admit_workspace(d,build_trade_workspace(d,a),pub.snapshot());prof=compatible_profile(d,pub.snapshot());b,t=next((k,p) for k,x in ws['pools'].items() for p in x if p.asset_id==r['target_id'])
   x=_diverse_shortlist(ws['pools'][a],t,24);y=_diverse_shortlist([p for p in ws['pools'][b] if p!=t],t,23)
   for p in tier_down(a,b,x,y,t,prof,ws['candidate_admission']):
    v=evaluate_trade_request(d,dict(strategy='WIN NOW',active_roster_id=a,partner_roster_id=b,assets_sent=[z.asset_id for z in p.assets_sent],assets_received=[z.asset_id for z in p.assets_received]),workspace=ws,projection_reader=pub)['evaluation']
    print(r['search'],[z.asset_id for z in p.assets_sent],[z.asset_id for z in p.assets_received], classify(v),flush=True)
