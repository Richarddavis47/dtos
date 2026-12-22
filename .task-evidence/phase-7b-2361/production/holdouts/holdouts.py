"""Invented clubs only. Pre-registered football considerations are independent of the DTOS result."""
from pathlib import Path
import os, json, time, csv
import tempfile
from unittest.mock import patch
from tests.test_capital_strategy_reconciliation import CapitalStrategyTests
from services.trade_search_policy import classify
from services.trade_intelligence import _trade_for_eligible
from tools.validation.public_demo_fixture import generate
import httpx
from contextlib import ExitStack

fixtures=[
 ("managed sale","protect",{}),
 ("two mandatory QBs","protect",dict(two=True)),
 ("best ball","protect",dict(auto=True)),
 ("near premium","price and verify succession",dict(round=1,year=2027)),
 ("distant premium","compare earlier alternative",dict(round=1,year=2029)),
 ("healthy reserve","consider if cover retained",dict(cover=True)),
 ("single QB","avoid multi-slot veto",dict(one=True)),
 ("projected successor","compare production with successor",dict(quality=25)),
 ("inactive prospect","no immediate credit",dict(out=True)),
 ("win now","do not endorse material weekly loss",dict(strategy="WIN NOW")),
 ("retool","protect readiness",dict(strategy="RETOOL")),
 ("extra veteran cover","consider with retained cover",dict(cover=True,round=2)),
 ("permitted planning","no immediate timing promise",dict(closed=True)),
 ("missing projection","do not invent replacement points",dict(missing=True)),
 ("price loss","reject",dict(expensive=True)),
 ("new starter plus second","review as a credible long-term reset",dict(round=2,quality=22)),
 ("limited incumbent role","do not pay for name",dict(quality=5,round=2)),
]
block=0
def blocked(*a,**kw):
    global block
    block+=1
    raise RuntimeError("Unexpected request")
def run(name,expect,opt):
    f=CapitalStrategyTests()
    f.setUp()
    try:
        data=f.data
        slots=['QB','BN' if opt.get('one') else 'QB' if opt.get('two') else 'SUPER_FLEX','BN','BN','BN']
        data['league'].update(status="in_season", roster_positions=slots)
        data['league']['settings'].update(trade_deadline=1 if opt.get('closed') else 7,disable_trades=0,best_ball=int(bool(opt.get("auto"))))
        f.points.update(a=28,b=21,e=9,c=opt.get('quality',14),d=18,f=12)
        if opt.get('cover'):
            data['players']['z']=dict(data['players']['b'],full_name="Backup", age=26)
            data['teams'][0]['players'].append(dict(id="z",position="QB",name="Backup",roster_slot="Bench"))
            f.points['z']=11
        for p in data["players"].values():p["status"]="Active"
        if opt.get('out'):data['players']['c']['injury_status']='Out'
        rd=opt.get('round',3);year=opt.get('year',2027)
        f.prices(a=965 if opt.get('expensive') else (450 if rd==1 else 300),e=50)
        idx=0 if rd==1 else 1
        data['teams'][1]['picks_owned'][idx].update(year=year,round=rd)
        data['market_data']['pick_quotes']['FantasyCalc'][idx].update(year=year,round=rd)
        if opt.get("missing"): del f.points["c"]
        f.publish()
        start=time.perf_counter()
        r=f.evaluate(["a","e"],["c",f"{year}-R{rd}-4"],intent=opt.get("strategy","REBUILD"))
        elapsed=time.perf_counter()-start
        fit=r['dimensions']['strategic_fit']['active']
        return dict(case=name,expectation=expect,inputs=opt,slots=slots,prices=r["values"],legal=r["legal"],
              effects=[r['lineup_impact'][s].get("delta") for s in ('active','partner')],
              weekly=fit.get("production_evidence",{}).get("mean_weekly_delta"), 
              class_label=classify(r),trade_for=_trade_for_eligible(r),verdict=r['recommendation'],
              headline=(r.get('decision_context') or {}).get('verdict'),plan=r.get('franchise_decision'),
              depth=(r.get('decision_depth') or {}).get('active'),elapsed=elapsed)
    finally:f.doCleanups()
with patch.object(httpx.Client,"send",blocked),patch.object(httpx.AsyncClient,"send",blocked):
    rows=[]
    for item in fixtures:
        try: row=run(*item)
        except (ValueError,RuntimeError) as exc:
            row=dict(case=item[0],inputs=item[2],expectation=item[1],error=str(exc)[:200])
        rows.append(row)
        print(item[0],row.get("effects"),row.get("class_label"),row.get("verdict"),row.get("error"))
    public=generate()["trade"]
assert block==0
base=Path('/output')
k=Path('/sys/fs/cgroup')
resource={x:(k/x).read_text().strip() for x in ('memory.peak','cpu.max','memory.events','memory.max','memory.swap.max')}
assert resource['memory.max']=='2147483648' and resource['memory.swap.max']=='0' and resource['cpu.max']=='200000 100000'
assert 'oom 0' in resource['memory.events'] and 'oom_kill 0' in resource['memory.events']
(base/(os.environ['TAG']+'-holdout.json')).write_text(json.dumps(dict(items=rows,example=public,resource=resource,blocked=block),indent=2))

