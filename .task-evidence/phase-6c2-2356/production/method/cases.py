from study import *
from services.trade_search_policy import classify
i=3;d=load(i);pub=prepare(i,d)
with patch('services.trade_intelligence._trade_projection_service',return_value=pub):
 ws=build_trade_workspace(d,6)
 for pick in ('2029-R1-10','2027-R2-3','2028-R2-10'):
  p=dict(active_roster_id=6,partner_roster_id=10,assets_sent=['1166'],assets_received=['10231',pick],strategy='REBUILD')
  ev=evaluate_trade_request(d,p,workspace=ws,projection_reader=pub)['evaluation']
  print(pick, ev['values'],ev['generated_trade_eligible'],classify(ev),ev['recommendation_trace']['rule_reasons'],ev['dimensions']['counterparty_plausibility']['reason_codes'],[(ev['lineup_impact'][s]['delta'],ev['dimensions']['strategic_fit'][s]['production_evidence']['mean_weekly_delta']) for s in ['active','partner']])
  store(pick+'.case',ev)
