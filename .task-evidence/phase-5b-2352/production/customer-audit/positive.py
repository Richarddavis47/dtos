from probe import case,patch,elapsed,save
from tests.test_trade_endorsement_integrity import EndorsementIntegrityTests,generate_trade_workflow
def show(v):
 return dict(values=v['values'],active=v['lineup_impact']['active']['delta'],partner=v['lineup_impact']['partner']['delta'],decision=v['recommendation'],eligible=v['generated_trade_eligible'])
rows=[]
with case(EndorsementIntegrityTests) as t:
 for cost,gain,delta,strategy in [(995,75,.01,'REBUILD'),(400,400,4,'RETOOL'),(500,400,8,'WIN NOW')]:
  t.configure(sent=cost,received=gain,delta=delta,spare_qb=strategy!='RETOOL')
  r=show(t.evaluate(strategy=strategy))
  assert r['values']['sent']==cost and r['values']['received']==gain
  assert (r['decision']=='WORTH PURSUING') == (cost!=995)
  if strategy=='RETOOL':assert (r['active'],r['partner'])==(4,8)
  scans=[]
  with patch('services.trade_intelligence._trade_projection_service',return_value=t.publisher.reader):
   for wf,pid in [('trade_for','2w'),('shop','1q'),('recommended',None)]:
    dt,s=elapsed(lambda:generate_trade_workflow(t.data,dict(workflow=wf,active_roster_id=1,asset_id=pid,strategy=strategy)))
    offers=[]
    for item in s['results']:
     p=item['proposal'];v=item['evaluation']
     manual=show(t.evaluate(**p,strategy=strategy))
     assert manual==show(v)
     if item['search_result_type']=='CREDIBLE RECOMMENDATION':
      assert manual['eligible'] and manual['decision'] in ('WORTH PURSUING','SMASH ACCEPT')
     else:
      assert item['search_result_type']=='OPTIONAL / LOWER-RANKED TRADE'
      assert manual['decision']=='FAIR / OPTIONAL' and not manual['eligible']
     offers.append(dict(classification=item["search_result_type"],sent=p['assets_sent'],received=p['assets_received'],evaluation=manual))
    scans.append(dict(mode=wf,ms=dt,full=s['search_evidence']['full_evaluations'],offers=offers))
  rows.append(dict(strategy=strategy,control=r,results=scans))
  print(strategy,r,[(r['mode'],len(r['offers'])) for r in scans])
save('comparison-searches',rows)
