from study import *
import csv,hashlib,resource
from services.trade_search_policy import SearchFunnel
def key(p):
 return hashlib.sha256(str((i,p['active_roster_id'],p['partner_roster_id'],sorted(p['assets_sent']),sorted(p['assets_received']))).encode()).hexdigest()[:12]
def shrink(row):
 p=row['proposal'];v=row['evaluation'];d=v['dimensions'];s=d['strategic_fit']
 return dict(id=key(p),space=[(v.get('multi_horizon_impact') or {}).get('sides',{}).get(k,{}).get('roster_capacity') for k in ('active','partner')],give=p['assets_sent'],take=p['assets_received'],partner=p['partner_roster_id'],status=row.get('search_result_type'),eligible=v.get('generated_trade_eligible'),grade=v['recommendation'],market=v['values'],execution=v['legality'].get('execution_status'),why=v.get('recommendation_trace',{}).get('rule_reasons'),partner_fit=d['counterparty_plausibility'].get('assessment'),sides=[[v['lineup_impact'][k].get('delta'),s[k]['production_evidence'].get('mean_weekly_delta'),s[k]['reserve_quality'].get('material_loss'),s[k].get('projection_coverage_complete')] for k in ['active','partner']])
orig=SearchFunnel.assessed
def observe(self,row,*args,**kw):
 ok=orig(self,row,*args,**kw);records.append(dict(**shrink(row),passed=ok,filtered=kw.get('filtered',False)));return ok
def short(row):
 return dict(**shrink(row),variants=[shrink(x) for x in row.get('variants',[])])
proc=psutil.Process()
for index in sys.argv[1:]:
 i=int(index);d=load(i);pub=prepare(i,d)
 with patch('services.trade_intelligence._trade_projection_service',return_value=pub),patch.object(SearchFunnel,'assessed',observe):
  for f in csv.DictReader(open('/audit/funnel.csv')):
   k=f['search']
   if not k.startswith(index+'-') or Path(k+'.json').exists():continue
   records=[];args=json.loads(f['active_config']);clock=time.process_time();start=perf_counter()
   s=generate_trade_workflow(d,args);elapsed=perf_counter()-start;ev=s['search_evidence']
   print(k,round(elapsed,3),len(records),s['count'],flush=True)
   if s.get('results') or k in ['0-main-0','0-main-8','0-extra-2','0-full-0','0-full-8']:store(k+'.body',s)
   result=dict(search=k,league=f['league'],config=args,cpu=time.process_time()-clock,sec=elapsed,rss=proc.memory_info().rss,peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,timings=ev.get('timings_seconds'),provider=s.get('provider_requests',ev.get('provider_requests')),counts={a:v for a,v in ev.items() if isinstance(v,(int,bool))},returned=list(map(short,s['results'])),markets=[[short(r) for r in m['returns']] for m in s.get('markets',[])],explore=list(map(short,s.get('exploratory_results',[]))),guidance=s.get('search_guidance'),quiet=s.get('quiet_state'),records=records)
   del s;gc.collect();result['after_gc']=proc.memory_info().rss;store(k+'.json',result)
