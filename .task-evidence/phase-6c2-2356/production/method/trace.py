from study import *
from instrument import reset,meta
import csv
from services.trade_search_policy import SearchFunnel
orig=SearchFunnel.assessed
def assessed(self,row,*a,**kw):
 p=row['proposal'];rows.append([p['partner_roster_id'],sorted(p['assets_sent']),sorted(p['assets_received'])])
 return orig(self,row,*a,**kw)
for i in [0,3]:
 d=load(i);pub=prepare(i,d)
 with patch('services.trade_intelligence._trade_projection_service',return_value=pub),patch.object(SearchFunnel,'assessed',assessed):
  for r in csv.DictReader(open('/audit/funnel.csv')):
   k=r['search']
   if k not in ('0-main-6','0-main-8','3-main-9') or int(k[0])!=i:continue
   reset();rows=[];s=generate_trade_workflow(d,json.loads(r['active_config']))
   print(k,len(rows),s['count'],len(meta['batches']),flush=True)
   store(k+'.trace',dict(meta,ordered=rows,evidence=s['search_evidence']))
