from study import *
from services.trade_search_policy import classify
import csv,hashlib
cases=json.load(open('/audit/controls.json'))
idx={r['league'].casefold():int(r['search'][0]) for r in csv.DictReader(open('/audit/funnel.csv'))}
for i in [0,3,1,2]:
 d=load(i);pub=prepare(i,d);ws={}
 with patch('services.trade_intelligence._trade_projection_service',return_value=pub):
  for r in sorted(cases,key=lambda r:r['owner']):
   if idx[r['league'].casefold()]!=i:continue
   a,b,g,h=r['owner'],r['partner'],r['give'],r['take']
   assert hashlib.sha256(str((i,a,b,sorted(g),sorted(h))).encode()).hexdigest()[:12]==r['key']
   if ws.get('active_roster_id')!=a:ws=build_trade_workspace(d,a)
   p=dict(active_roster_id=a,partner_roster_id=b,assets_sent=g,assets_received=h,strategy=r['goal'])
   owners={asset.asset_id:k for k,pool in ws['pools'].items() for asset in pool}
   if not all(owners.get(x)==a for x in g) or not all(owners.get(y)==b for y in h):
    print(json.dumps(dict(**r,fresh='ownership changed')),flush=True);continue
   ev=evaluate_trade_request(d,p,workspace=ws,projection_reader=pub)['evaluation']
   s=ev['dimensions']['strategic_fit']
   print(json.dumps(dict(**r,fresh=classify(ev),values=ev['values'],why=ev.get('recommendation_trace',{}).get('rule_reasons'),partner_evidence=ev['dimensions']['counterparty_plausibility'].get('assessment'),effects=[[ev['lineup_impact'][k].get('delta'),s[k]['production_evidence'].get('mean_weekly_delta'),s[k]['production_evidence'].get('material_weekly_threshold'),s[k].get('projection_coverage_complete')] for k in ('active','partner')])),flush=True)
