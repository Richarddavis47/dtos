from study import *
from services.trade_candidate_admission import admit_workspace
from src.core.intelligence.team_strength import compatible_profile
for i in range(1,4):
 d=load(i); pub=prepare(i,d)
 with patch('services.trade_intelligence._trade_projection_service',return_value=pub):
  prof=compatible_profile(d,pub.snapshot()); ws=admit_workspace(d,build_trade_workspace(d,2),pub.snapshot())
  ad=ws['candidate_admission']
  print(i,ad.capacity_supported,ad.capacity,{r:len(v) for r,v in ad.active.items()})
  print(prof.keys(),list(prof['teams']['2']['weekly']))
  ids=sorted(set(int(x) for x in prof['teams']['2']['weekly']))
  w={k:pub.week_snapshot(k,generation_snapshot=pub.snapshot())['players'] for k in ids}
  tab={}
  for r,pool in ws['pools'].items():
   tab[r]=[dict(id=a.asset_id,kind=a.kind,age=a.age,role=a.position,value=a.trade_value,label=a.label if a.kind=='player' else a.asset_id,active=a.asset_id in ad.active.get(r,set()),pts=[week.get(a.asset_id,{}).get('canonical_projection') for week in w.values()]) for a in pool]
  for r,row in enumerate(d["teams"],1):
   for p in row["players"]:
    k=p["id"]
    if k in ad.active[r] and k not in {a["id"] for a in tab[r]}:tab[r].append(dict(id=k,kind="player",age=p["age"],role=p["position"],value=None,label=p["name"],active=True,pts=[week.get(k,{}).get("canonical_projection") for week in w.values()]))
   assert sum(z["active"] for z in tab[r])==len(ad.active[r])
  store('pool'+str(i)+'.json',dict(teams=tab,cap=ad.capacity,slots=d['roster_positions'],weeks=ids,profile=prof['teams']))
