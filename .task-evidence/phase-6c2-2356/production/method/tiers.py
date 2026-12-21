from study import *
from services.trade_search_policy import classify
i=0;d=load(i);pub=prepare(i,d)
with patch('services.trade_intelligence._trade_projection_service',return_value=pub):
 ws=build_trade_workspace(d,2)
 for send in [('4984','12469','2028-R4-2'), ('4984','7694','2029-R2-2'),('4984','11435','2029-R2-2'),('6770','11631','2029-R2-2'),('4984','5001','2029-R2-2')]:
  p=dict(active_roster_id=2,partner_roster_id=6,assets_sent=list(send),assets_received=['7523','7547'],strategy='WIN NOW')
  ev=evaluate_trade_request(d,p,workspace=ws,projection_reader=pub)['evaluation']
  print(send,ev['values'],classify(ev),ev['recommendation_trace']['rule_reasons'],ev['dimensions']['counterparty_plausibility']['reason_codes'],[(ev['lineup_impact'][s]['delta'],ev['dimensions']['strategic_fit'][s]['production_evidence']['mean_weekly_delta']) for s in ['active','partner']])
