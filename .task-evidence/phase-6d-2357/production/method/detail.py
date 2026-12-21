from study import *
from services.trade_search_policy import classify
from services.trade_lineup_detail import lineup_detail_view
targets=json.load(open('/audit/targets.json'))
for i in (0,3,1,2):
 d=load(i);pub=prepare(i,d)
 store('occupancy'+str(i),dict(slots=d['roster_positions'],rules={k:d['league_settings'].get(k) for k in ('reserve_slots','taxi_slots','taxi_deadline','taxi_years','taxi_allow_vets','best_ball','trade_deadline')},teams={str(t['roster_id']):{p['id']:p['roster_slot'] for p in t['players']} for t in d['teams']}))
 with patch('services.trade_intelligence._trade_projection_service',return_value=pub):
  for x in targets:
   if x['i']!=i:continue
   k=x['key']
   p=dict(active_roster_id=x['a'],partner_roster_id=x['b'],assets_sent=x['give'],assets_received=x['take'],strategy=x['strategy'])
   ev=evaluate_trade_request(d,p,workspace=build_trade_workspace(d,x['a']),projection_reader=pub)['evaluation']
   print(k,classify(ev),ev.get('decision_depth'),flush=True)
   store(k+'.dto',ev)
