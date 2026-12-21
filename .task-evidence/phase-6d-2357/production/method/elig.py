from study import *
from services.roster_space_planner import reserve_eligibility,prepared_capacity
for i in range(4):
 d=load(i);d['players_fetched_at']='2026-12-21T01:33:14+00:00'
 a={}
 for team in d['teams']:
  cap=prepared_capacity(d['league'],team)
  bench=[p['id'] for p in team['players'] if p['roster_slot']=='Bench']
  eligible={k:{p:reserve_eligibility(d,p,k)[0] for p in bench} for k in ['IR','Taxi']}
  a[team['roster_id']]=dict(cap=cap,status=eligible)
  print(i,team['roster_id'],cap['room'],cap['reserves'],[p for p,s in eligible['IR'].items() if s=='eligible'])
 store('checks'+str(i),a)
