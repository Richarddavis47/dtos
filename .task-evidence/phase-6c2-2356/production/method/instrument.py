import sys,json,os,hashlib,collections
from pathlib import Path
from services.trade_search_policy import SearchFunnel
from services import trade_intelligence as ti
from services import shop_asset_search as shop
batch=SearchFunnel.construction
meta={}
def reset():
 meta.clear();meta.update(batches=[],ranking=[])
def con(self,partner,proposals,diagnostics=None):
 f=sys._getframe(1).f_locals
 props=[[sorted(a.asset_id for a in p.assets_sent),sorted(a.asset_id for a in p.assets_received)] for p in proposals]
 meta['batches'].append(dict(partner=partner,phase=f['phase'],thesis=f.get('thesis'),diagnostics=diagnostics,proposals=props))
 if 'discoveries' in f:meta['discoveries']=f['discoveries']
 if f.get('shop_discovery'):meta['buyers']=f['shop_discovery']
 return batch(self,partner,proposals,diagnostics)
SearchFunnel.construction=con
rank=shop.rank_returns
def ranked(*a,**k):
 result=list(rank(*a,**k))
 meta['ranking']=[(r['proposal'],s) for r,s in result]
 return result
shop.rank_returns=ranked
def smallmore(v):
 dim=v['dimensions']
 def side(k):
  s=dim['strategic_fit'][k]
  return dict(coverage=s['projection_coverage_complete'],production=s['production_evidence'],reserve=s['reserve_quality'],slots=s['reserve_slot_changes'],reasons=s['reason_codes'],periods={k:[h.get('delta'),h.get('weeks_requested'),h.get('comparable_weeks')] for k,h in s['horizons'].items()},package=dim['package_quality'][k].get('reason_codes'),adjust=(v.get('package_adjustment',{}).get(k) or {}).get('blocks_recommendation'))
 return dict(legality=v['legality'].get('execution_status'),market=v.get('market_evidence',{}).get('availability'),generated=v.get('generated_trade_eligible'),confidence=dim['confidence'].get('assessment'),counter=dim['counterparty_plausibility'].get('reason_codes'),active=side('active'),partner_data=side('partner'))
