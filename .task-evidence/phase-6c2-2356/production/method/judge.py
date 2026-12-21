from study import *
import csv,hashlib
from services.trade_search_policy import classify
from services.trade_intelligence import build_trade_evidence_context
def run(i,file):
 d=load(i);pub=prepare(i,d);current=None;ctr=Counter();start=perf_counter()
 with patch('services.trade_intelligence._trade_projection_service',return_value=pub):
  for line in open(file):
   r=json.loads(line)
   a,b,g,h=r['a'],r['b'],r['give'],r['take']
   if current!=a:
    ws=build_trade_workspace(d,a);current=a
    evidence=build_trade_evidence_context(d,(asset for pool in ws['pools'].values() for asset in pool))
   p=dict(active_roster_id=a,partner_roster_id=b,assets_sent=g,assets_received=h,strategy='WIN NOW')
   v=evaluate_trade_request(d,p,workspace=ws,evidence_context=evidence,projection_reader=pub)['evaluation']
   s=v['dimensions']['strategic_fit']
   ctr[classify(v)]+=1
   detail=dict(status=classify(v),values=v['values'],grade=v['recommendation'],legality=v['legality']['execution_status'],why=v['recommendation_trace']['rule_reasons'],fit=v['dimensions']['counterparty_plausibility']['assessment'],changes=[[v['lineup_impact'][k]['delta'],s[k]['production_evidence']['mean_weekly_delta'],s[k]['reserve_quality'].get('material_loss'),s[k].get('projection_coverage_complete')] for k in ['active','partner']])
   print(json.dumps(dict(r,**detail)),flush=True)
   if classify(v)=='CREDIBLE RECOMMENDATION':store(r['key']+'.full',v)
 print(i,dict(ctr),round(perf_counter()-start,2),file=sys.stderr,flush=True)
if __name__=='__main__':run(int(sys.argv[1]),sys.argv[2])
