from study import *
import csv
from experiment import set_variant,r
from services.trade_search_policy import SearchFunnel,classify
import hashlib
out=Path.cwd()
base=SearchFunnel.assessed
def obs(self,row,**kw):
 answer=base(self,row,**kw)
 p=row['proposal'];v=row['evaluation']
 g,h=sorted(p['assets_sent']),sorted(p['assets_received']); b=p['partner_roster_id']
 key=hashlib.sha256(str((i,a,b,g,h)).encode()).hexdigest()[:12]
 results.append(dict(id=key,b=b,sent=g,received=h,status=classify(v),market=v['values'],effects=[(v['lineup_impact'][who]['delta'],v['dimensions']['strategic_fit'][who]['production_evidence']['mean_weekly_delta']) for who in ['active','partner']]))
 return answer
for i in [3,0,1,2]:
 d=load(i);pub=prepare(i,d)
 with patch('services.trade_intelligence._trade_projection_service',return_value=pub),patch.object(SearchFunnel,'assessed',obs):
  args=json.loads(next(r['active_config'] for r in csv.DictReader(open('/audit/funnel.csv')) if r['search']==str(i)+'-main-8'))
  a=args['active_roster_id']=next(json.loads(row)['a'] for row in open(f'/audit/ref{i}.jsonl') if json.loads(row)['holdout'])
  for key in sys.argv[1:]:
   results=[];before=perf_counter();original=set_variant(key)
   s=generate_trade_workflow(d,args);r.discover=original
   print(i,key,s['count'],len(results),[(q['b'],q['sent'],q['received']) for q in results if q['status']=='CREDIBLE RECOMMENDATION'][:10],flush=True)
   store(f'h-{key}-{i}.study',dict(rows=results,sec=perf_counter()-before))
