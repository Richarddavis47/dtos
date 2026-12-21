import time, pathlib
while not pathlib.Path("/results/analysis-ready").exists():time.sleep(3)
from study import *
import csv,resource,hashlib
i=0;d=load(i);pub=prepare(i,d)
cfg=json.loads(next(r['active_config'] for r in csv.DictReader(open('/audit/funnel.csv')) if r['search']=='0-main-6'))
proc=psutil.Process()
with patch('services.trade_intelligence._trade_projection_service',return_value=pub):
 for n in range(4):
  start=perf_counter();result=generate_trade_workflow(d,cfg);elapsed=perf_counter()-start
  e=result['search_evidence']
  record={'n':n+1,'sec':elapsed,'phases':e.get('timings_seconds'),'evaluations':e['evaluated'],'provider_calls':e['provider_requests'],'results':result['count'],'rss':proc.memory_info().rss,'peak':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
  if n==0:store('0-main-6.body',result)
  del result,e
  gc.collect();record['after_gc']=proc.memory_info().rss
  print(json.dumps(record),flush=True)
