"""Read-only four-format replay. Provider retrieval and application execution are separate."""
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter, process_time
from unittest.mock import patch
import asyncio
import csv
import hashlib
import json
import os
import resource
import sys
import tempfile

import httpx

ARCHIVE = Path("/archive/.task-evidence/phase-6d-2357/production")
FROZEN = Path("/freeze")
OUT = Path("/output")
HEAD = os.environ.get("DTOS_BENCH_HEAD", "")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data, sort_keys=True, default=str) + "\n", encoding="utf-8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def configs():
    with (ARCHIVE / "method/funnel.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 56
    assert sum(r["strategy"] == "WIN NOW" for r in rows) == 24
    return rows


def views():
    return [read(ARCHIVE / f"inputs/occupancy{i}.json") for i in range(4)]


async def capture():
    # Existing public provider clients. This is the only network-enabled step.
    from src.core.data_platform.provider_activation import refresh_public_market
    from src.core.projection_intelligence.sleeper_provider import SleeperProjectionClient

    clubs = views()
    owned = {pid for rs in teams.values() for r in rs for pid in r["players"]}
    existing = read(ARCHIVE / "inputs/configurations.json")
    season, = {int(x["season"]) for x in existing}
    minimum_week = min(x["settings"]["trade_deadline"] for x in existing)
    FROZEN.mkdir(exist_ok=True)
    calls = Counter()
    failure = {}
    at = datetime.now(timezone.utc).isoformat()
    async with httpx.AsyncClient(timeout=35, follow_redirects=False, event_hooks={
        "request": [lambda _: count(calls)]}) as client:
        response = await client.get("https://api.sleeper.app/v1/players/nfl")
        response.raise_for_status()
        all_players = response.json()
        players = {i: all_players[i] for i in sorted(owned) if i in all_players}
        # Exclude private sleeper resources. Retain only fields used by DTOS.
        keys = {"first_name", "last_name", "full_name", "position", "fantasy_positions", "team",
                "age", "status", "injury_status", "years_exp", "player_id"}
        players = {i: {k: p[k] for k in keys if k in p} for i, p in players.items()}
        source = SleeperProjectionClient()
        rows = {}
        for week in range(minimum_week, 19):
            try:
                payload, _, _ = await source.fetch(client, season=season, week=week)
                if not isinstance(payload, list):
                    raise ValueError("Expected Sleeper's bulk row array")
                rows[week] = [r for r in payload if isinstance(r, dict) and str(r.get("player_id")) in owned]
            except (httpx.HTTPError, RuntimeError, ValueError) as exc:
                failure[week] = type(exc).__name__
        market = await refresh_public_market(client)
    # Canonical normalization needs the provider's entire cohort. The full
    # feed lives only in runner scratch and is never published as evidence.
    coverage = {p: sum(str(k) in owned for k in quote_rows)
                for p, quote_rows in market.get("providers", {}).items()}
    # Require genuinely usable live evidence. Empty payloads cannot prove 56 conclusions.
    receipt = dict(captured_at=at, season=season, source="Sleeper observations and fresh public feeds",
        owned=len(owned), players_matched=len(players), week_rows={w: len(r) for w, r in rows.items()},
        misses=failure, prices=coverage, provider_population={p: len(r) for p, r in market["providers"].items()}, provider_requests=sum(calls.values()),
        caveats=["deadline counterfactual using current roster, injuries and standings"])
    write(OUT / "capture.json", receipt)
    print("CAPTURE " + json.dumps(receipt), flush=True)
    assert len(players) and any(rows.values()) and any(market["providers"].values()), "Capture lacks usable evidence"
    for name, value in (("players", players), ("weeks", rows), ("market", market)):
        write(FROZEN / (name + ".json"), value)
    receipt["sha256"] = {p.name: digest(p) for p in sorted(FROZEN.glob("*.json"))}
    write(OUT / "capture.json", receipt)


async def count(calls):
    calls["http"] += 1


def evidence_path(root):
    for key in ("CACHE", "PROJECTION_DB", "METADATA_DB", "INTELLIGENCE_CHECKPOINT",
                "FOIS_DB", "HISTORY_DB", "ACCOUNT_DB"):
        name = key + (".json" if key == "CACHE" else ".sqlite3")
        os.environ[f"DTOS_{key}_FILE"] = str(root / name)
    os.environ.update(DTOS_DURABLE_HISTORY_REQUIRED="0", SLEEPER_BASE_URL="http://127.0.0.1:9/v1",
                      DTOS_FIXTURE_ROOT=str(root), DTOS_HISTORY_STORAGE_ROOT=str(root),
                      DTOS_SLEEPER_SEASON_CACHE_ROOT=str(root / "seasons"))


import json,re,time,os,hashlib,urllib.request,urllib.error
from pathlib import Path
def get(path):
 for attempt in range(3):
  try:
   with urllib.request.urlopen('https://api.sleeper.app/v1/'+path,timeout=18) as r:
    return json.load(r)
  except (OSError,ValueError) as e:
   if attempt==2: print("upstream error",type(e).__name__,getattr(e,'code',''));return None
   time.sleep(1)
def ids():
 files=['tests/test_reserve_quality_browser.py','tests/test_current_production_coverage.py','tools/validation/audit_batch4_second_league.py']
 return sorted({i for f in files for i in re.findall(r"\b131\d{16}\b",Path("/app",f).read_text())})
names=['Day Traders','Granite Gridiron','Arkham Asylum','Dynasty Best Ball']
def which(d):
 s=(d.get("name") or "").lower().strip()
 return next((i for i,n in enumerate(names) if n.lower() in s or (i==2 and 'arkham' in s) or (i==3 and 'best ball' in s)),None)
def resolve():
 leagues={}
 cfg=json.load(open("/archive/.task-evidence/phase-6d-2357/production/inputs/configurations.json"))
 for lid in ids():
  d=get('league/'+lid)
  if not d:continue
  i=which(d)
  if i is None and d['settings'].get('best_ball')==1:i=3
  print("SOURCE",i,d['season'],d['total_rosters'],d['settings'].get('best_ball'),flush=True)
  if i is not None and d['season']=='2026' and d['scoring_settings']==cfg[i]['scoring'] and d['roster_positions']==cfg[i]['slots']:leagues[i]=d
 return leagues
def resolve_all():
 leagues=resolve()
 roster={i:get("league/"+d["league_id"]+"/rosters") for i,d in leagues.items()}
 if 3 not in leagues:
    common=set.intersection(*({r["owner_id"] for r in rs if r.get("owner_id")} for rs in roster.values()))
    print('COMMON',len(common))
    cfg=json.load(open("/archive/.task-evidence/phase-6d-2357/production/inputs/configurations.json"))[3]
    old=json.load(open("/archive/.task-evidence/phase-6d-2357/production/inputs/occupancy3.json"))["teams"]
    for uid in sorted(common)[:3]:
     for d in (get('user/'+uid+'/leagues/nfl/2026') or []):
      if d["settings"].get("best_ball")!=1 or d["total_rosters"]!=10:continue
      if d["scoring_settings"]!=cfg["scoring"] or d["roster_positions"]!=cfg["slots"]:continue
      rs=get("league/"+d["league_id"]+"/rosters")
      overlap=sum(len(set(t["players"])&set(old[str(t["roster_id"])])) for t in rs)
      print("BEST",overlap,sum(len(v) for v in old.values()))
      if overlap>=sum(len(v) for v in old.values())*.95:
       leagues[3]=d;roster[3]=rs;break
     if 3 in leagues: break
 return leagues,roster
def collect():
 global teams
 leagues,teams=resolve_all()
 assert len(leagues)==4
 from concurrent.futures import ThreadPoolExecutor
 for i,d in sorted(leagues.items()):
    parent="league/"+d["league_id"]+"/"
    paths=["traded_picks","winners_bracket"]+[f"{k}/{w}" for k in ("matchups","transactions") for w in range(1,16)]
    with ThreadPoolExecutor(4) as pool: a=dict(zip(paths,pool.map(get,[parent+p for p in paths])))
    assert isinstance(a['traded_picks'],list)
    tx=[r for k,v in a.items() if k.startswith("transactions") for r in v or [] if r.get("status")=="complete"]
    weeks={str(w):a["matchups/"+str(w)] for w in range(1,16)}
    old=views()[i]["teams"]
    trades=[dict(week=t.get("leg"),adds=sorted((t.get("adds") or {}).items()),picks=[(x.get("season"),x.get("round"),x.get("roster_id"),x.get("owner_id")) for x in t.get("draft_picks") or []]) for t in tx if t['type']=='trade']
    info=dict(teams=len(teams[i]),transfers=len(a['traded_picks']),bracket=len(a['winners_bracket'] or []),shared=sum(len(set(t["players"])&set(old[str(t["roster_id"])])) for t in teams[i]),players=sum(len(t["players"]) for t in teams[i]),settings={k:d["settings"].get(k) for k in ("leg","playoff_week_start","playoff_teams","draft_rounds","taxi_slots","reserve_slots","trade_deadline","best_ball")},matchups={w:len(v or []) for w,v in weeks.items()},missing=[k for k,v in a.items() if v is None],transactions=Counter(r["type"] for r in tx))
    print("LEAGUE",i,info)
    write(OUT/f"source{i}.json",dict(**info,trades=trades))
    for k,v in dict(league=d,rosters=teams[i],picks=a['traded_picks'],weeks=weeks).items():write(FROZEN/f"{i}{k}",v)
 asyncio.run(capture())
 for k in ("market","players"):write(FROZEN/k,read(FROZEN/(k+".json")))
 for w,rs in read(FROZEN/"weeks.json").items():write(FROZEN/("proj"+w),rs)
 write(OUT/"freeze.json",{f.name:digest(f) for f in sorted(FROZEN.iterdir())})
def assembled(i):
 import study
 from services.matchup_season import METHOD,matchup_calendar,compact_week
 d=study.load(i)
 d['season_matchups']=dict(league_id=f'offline-{i}',season='2026',methodology=METHOD,calendar_reference=matchup_calendar(d['league'],d['week'],None)['reference'],weeks={w:dict(availability='available' if rs else 'unavailable',rows=compact_week(rs) or []) for w,rs in study.get(f'{i}weeks').items()})
 return d

def prior(i):
 import study
 d=assembled(i); rules=d["scoring_settings"];w=d["week"];players=d["players"]
 slots=[p for p in d['roster_positions'] if p!='BN']
 flex={'FLEX':'WR RB TE','WRRB_FLEX':'WR RB','REC_FLEX':'TE WR','SUPER_FLEX':'QB RB WR TE'}
 def points(r):
    p=players[r['player_id']];pos=p['position']
    if (p.get("injury_status") or "").lower() in ("out","ir","pup","suspended","doubtful"):return None
    s=r.get('stats') or {}
    if not any(k in s and rules.get(k) and isinstance(s[k],(int,float)) for k in rules):return None
    return round(sum((s.get(k) or 0)*v for k,v in rules.items() if k not in ("bonus_rec_rb","bonus_rec_te","bonus_rec_wr"))+rules.get("bonus_rec_"+pos.lower(),0)*(s.get("rec") or 0),5)
 pts={r['player_id']:points(r) for r in study.get("proj"+str(w)) if r['player_id'] in players}
 def lineup(ids):
    taken={}
    def assign(pid,seen):
        for j,s in enumerate(slots):
            if j in seen or not set(players[pid].get('fantasy_positions') or [players[pid]['position']]).intersection(flex.get(s,s).split()):continue
            seen.add(j)
            if j not in taken or assign(taken[j],seen):
                taken[j]=pid;return True
        return False
    for pid in sorted((k for k in ids if pts.get(k)!=None),key=lambda k:(-pts[k],k)):
        assign(pid,set())
        if len(taken)==len(slots):break
    return round(sum(pts[k] for k in taken.values()),4),len(taken),[taken.get(j) for j in range(len(slots))]
 active={};rank=[];allrows={};trades=[]
 for t in d["teams"]:
    a=t['roster_id'];active[a]=[p['id'] for p in t["players"] if p["roster_slot"] in ('Starter','Bench')]
    l=lineup(active[a]);rank.append((t['points_for'],a))
    q=[k for k in active[a] if players[k]['position']=='QB' and pts.get(k)!=None]
    picks=[(p['season'],p['round'],p['original_roster_id']) for p in t["picks_owned"]]
    allrows[a]=dict(club=a,wins=t['wins'],losses=t['losses'],pf=t['points_for'],active=len(active[a]),supported=sum(pts.get(k)!=None for k in active[a]),lineup=l,slots=len(slots),submitted=[p['id'] for p in sorted((p for p in t["players"] if p["starter"]),key=lambda p:p['starter_index'])],qbs=len(q),firsts=sum(p[1]==1 for p in picks),picks=picks,age=[players[k].get('age') for k in l[2] if k],priority="check missing slots" if l[1]!=len(slots) else "protect QB depth" if len(q)<=slots.count('QB')+slots.count('SUPER_FLEX') else "preserve options" if not any(p[1]==1 and p[0]==2027 for p in picks) else "seek starting upgrade")
 for n,(_,a) in enumerate(sorted(rank,reverse=True)):
    allrows[a]['pf_rank']=n+1
    allrows[a]['stance']='protect production' if n<3 else 'compare future value' if n>=len(rank)-3 else 'preserve near-term flexibility'
    for b in active:
        if b<=a:continue
        opts=[]
        for u in sorted([k for k in active[a] if pts.get(k)!=None],key=lambda k:-pts[k])[:15]:
          for v in sorted([k for k in active[b] if pts.get(k)!=None],key=lambda k:-pts[k])[:15]:
            if players[u]['position']==players[v]['position']:continue
            x=lineup((set(active[a])-{u})|{v});y=lineup((set(active[b])-{v})|{u})
            if min(x[1],y[1],allrows[a]['lineup'][1],allrows[b]['lineup'][1])<len(slots):continue
            dx=x[0]-allrows[a]['lineup'][0];dy=y[0]-allrows[b]['lineup'][0]
            if min(dx,dy)>.05:opts.append([round(min(dx,dy),4),u,v,round(dx,4),round(dy,4)])
        if opts:trades.append([a,b,max(opts)])
 write(OUT/f'prior{i}.json',dict(teams=allrows,screen=trades,points=pts,names={k:[v.get('full_name') or k,v.get('position'),v.get('injury_status')] for k,v in players.items()},slots=slots))
 print("PREFLIGHT",i,len(trades),len(d['pick_ledger']),sum(x['supported'] for x in allrows.values()))

def extra(i,d,pub):
 from services.trade_intelligence import evaluate_trade_request,build_trade_workspace
 import itertools
 pools=build_trade_workspace(d,1)['pools']
 info=read(OUT/f'prior{i}.json')
 P={str(a):{p.asset_id:p for p in rows} for a,rows in pools.items()}
 def val(p):return p.trade_value or 0
 assets={a:{k:[p.position,p.trade_value,p.kind] for k,p in ps.items()} for a,ps in P.items()}
 write(OUT/f'{HEAD}-pools{i}.json',assets)
 todo=[]
 for a,b,(_,u,v,da,db) in info["screen"]:
    todo.append(('both',a,b,[u],[v],"WIN NOW",[da,db]))
 def by(a,pos=None):
    return sorted([p for p in P[str(a)].values() if p.kind=="player" and val(p)>0 and (not pos or p.position in pos)],key=lambda p:(-val(p),p.asset_id))
 for a in sorted(pools):
    b=a%len(pools)+1
    A=by(a);B=by(b);q=by(a,['QB']);r=by(b,['QB']);wide=by(b,['WR','TE','RB'])
    if not A or not B:continue
    def add(tag,U,V,goal='WIN NOW'):
        if len(set(p.asset_id for p in U+V))==len(U+V):todo.append((tag,a,b,[p.asset_id for p in U],[p.asset_id for p in V],goal,None))
    add("control",[A[0]],[B[-1]],"REBUILD")
    if q and r and wide:
        if val(q[0])>val(r[0]):add('tier',[q[0]],[r[0],min(wide,key=lambda x:abs(val(x)+val(r[0])-val(q[0])))])
        if len(q)>1 and len(r)>1:
            add("two",[q[1],A[0]],[r[1],wide[0]],'RETOOL')
    u,v=min(itertools.combinations(A[:10],2),key=lambda z:abs(sum(map(val,z))-val(B[0])))
    add('consolidate',[u,v],[B[0]])
    V=[p for p in A if (d["players"].get(p.asset_id,{}).get('age') or 0)>=28]
    for year in (2027,2029):
        picks=[p for p in P[str(b)].values() if p.kind!='player' and str(p.asset_id).startswith(str(year)) and val(p)]
        if V and picks:
            x,y=min(itertools.product(B[:14],picks),key=lambda z:abs(sum(map(val,z))-val(V[0])))
            add('sale'+str(year),[V[0]],[x,y],'REBUILD')
 # Blind rotational pairings, sampled before asking discovery. Each side
 # uses one exact declared pick. Exercise different stages and timelines.
 for a in sorted(pools):
    b=(a+2)%len(pools)+1
    A=by(a); B=by(b)
    pts=info['points']
    starters=set(info['teams'][str(a)]['lineup'][2])
    other=set(info['teams'][str(b)]['lineup'][2])
    for goal,buyer,seller,clubs,sign in [('WIN NOW',A,B,(a,b),1),('RETOOL',A,B,(a,b),1),('REBUILD',B,A,(b,a),-1)]:
        own,away=clubs
        eligible=[p for p in buyer if pts.get(p.asset_id) is not None and p.asset_id not in (starters if sign==1 else other)]
        targets=[p for p in seller if pts.get(p.asset_id) is not None and p.asset_id in (other if sign==1 else starters)]
        picks=[p for p in P[str(own)].values() if p.kind=='pick' and val(p)>0]
        for rnd in (1,2,3):
            choices=[]
            for x,y,z in itertools.product(eligible,targets,[p for p in picks if p.round==rnd]):
                if x.position==y.position or val(x)>=val(y):continue
                choices.append((abs(val(x)+val(z)-val(y)), -pts[y.asset_id], x.asset_id, z.asset_id, y.asset_id))
            if choices:
                _,_,x,z,y=min(choices)
                u,v=([x,z],[y]) if sign==1 else ([y],[x,z])
                todo.append(('blind'+str(rnd),a,b,u,v,goal,None))
 out=[]
 for tag,a,b,u,v,goal,screen in todo:
    req=dict(active_roster_id=a,partner_roster_id=b,strategy=goal,assets_sent=u,assets_received=v)
    try:o=serialize_offer(evaluate_trade_request(d,req,projection_reader=pub))
    except (ValueError,TypeError,KeyError,RuntimeError) as e:o=dict(error=type(e).__name__,request=req)
    out.append(dict(tag=tag,screen=screen,goal=goal,**o))
 write(OUT/f'{HEAD}-independent{i}.json',out)
 print('EXTRA',i,len(out),Counter(x.get('cls') for x in out))
def serialize_offer(row):
    e = row.get("evaluation") or {}
    p = row.get("proposal") or {}
    d = e.get("dimensions") or {}
    from services.trade_search_policy import classify
    s=d.get("strategic_fit") or {}
    return dict(eid=(e.get('provenance') or {}).get('evaluation_id'), headline=((e.get('decision_context') or {}).get('final_decision') or {}).get('headline'), legal=e.get('legal'), execution=(e.get('legality') or {}).get('execution_status'), terms=row.get('offer_comparison'),plan=e.get("franchise_decision"),price=e.get("market_evidence",{}).get("availability"),cls=classify(e),weekly=[((s.get(k) or {}).get("production_evidence") or {}).get("mean_weekly_delta") for k in ('active','partner')],
        reserve=[((s.get(k) or {}).get("reserve_quality") or {}).get("material_loss") for k in ('active','partner')],
        playoff=[(((((e.get("multi_horizon_impact") or {}).get("sides") or {}).get(k) or {}).get("horizons") or {}).get("playoff_window") or {}).get("delta") for k in ("active","partner")],
        identity=[p.get("active_roster_id"), p.get("partner_roster_id"),
                  sorted(p.get("assets_sent") or []), sorted(p.get("assets_received") or [])],
        strategy=(e.get("decision_depth") or {}).get("strategy"), status=row.get("search_result_type"), capacity=[(s.get(k) or {}).get("roster_capacity") for k in ("active","partner")],
        verdict=e.get("recommendation"), eligible=e.get("generated_trade_eligible"),
        partner=(d.get("counterparty_plausibility") or {}).get("assessment"), values=e.get("values"),
        effects={s: (x or {}).get("delta") for s, x in (e.get("lineup_impact") or {}).items()
                 if s in ("active", "partner")},
        why=(e.get("recommendation_trace") or {}).get("rule_reasons"),
        variants=[serialize_offer(x) for x in row.get("variants") or []])


def run():
    from copy import deepcopy
    memory = Path("/sys/fs/cgroup")
    assert (memory / "memory.max").read_text().strip() == "2147483648"
    assert (memory / "memory.swap.max").read_text().strip() == "0"
    # Private throw-away state per application checkout. Never reuse persisted preferences.
    with tempfile.TemporaryDirectory() as tmp:
        evidence_path(Path(tmp))
        from services.trade_intelligence import generate_trade_workflow, evaluate_trade_request
        from services.trade_search_policy import SearchFunnel

        match = configs()
        archived_names = ["Day Traders", "Granite Gridiron", "Arkham Asylum", "Dynasty Best Ball"]
        config = read(ARCHIVE / "inputs/configurations.json")
        cases = read(ARCHIVE / "method/targets.json")
        rosters = views()
        players = read(FROZEN / "players.json")
        weekly = read(FROZEN / "weeks.json")
        raw_market = read(FROZEN / "market.json")
        assert (memory / "cpu.max").read_text().split() == ["200000","100000"]
        cap_events = (memory / "memory.events").read_text()
        published = {}
        paths = []
        errors = []
        cpu, start = process_time(), perf_counter()
        for index, name in enumerate(archived_names):
            prepared_cpu, prepared_start = process_time(), perf_counter()
            import study
            data=assembled(index);pub=study.prepare(index,data)
            published[name] = {"wall": perf_counter()-prepared_start, "cpu": process_time()-prepared_cpu,
                "input_players": len(data["players"]), "known_picks": len(data["pick_ledger"])}
            records = []
            original_assessed = SearchFunnel.assessed
            def observed(self, row, *args, **kwargs):
                result = original_assessed(self, row, *args, **kwargs)
                records.append(serialize_offer(row))
                return result

            call_count = 0
            async def no_http(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                raise AssertionError("prepared evaluation attempted a provider call")
            def no_sync(*args, **kwargs):
                nonlocal call_count
                call_count += 1
                raise AssertionError("prepared evaluation attempted a provider call")
            def search(key, request):
                records.clear()
                t, c = perf_counter(), process_time()
                out = generate_trade_workflow(data, request)
                result = dict(search=key, league=name, stages=[(t['partner_id'],t['type'],t['send']['asset_id'],t['receive']['asset_id'],t.get('complement_id')) for t in (out.get('discovery') or {}).get('theses',[])], request=request, elapsed=perf_counter()-t,
                    cpu=process_time()-c, peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
                    assessment_records=list(records), funnel=out.get("search_evidence", {}),
                    returned=[dict(**serialize_offer(x),depth=(x.get("evaluation") or {}).get("decision_depth")) for x in out.get("results") or []],
                    markets=[[serialize_offer(x) for x in a.get("returns") or []] for a in out.get("markets") or []],
                    exploratory=[serialize_offer(x) for x in out.get("exploratory_results") or []],
                    count=out.get("count"), quiet=out.get("quiet_state"), provider_calls=call_count)
                path = OUT / f"{HEAD}-{key}.json"
                write(path, result)
                paths.append(path.name)
                print("SEARCH " + json.dumps(dict(search=key, count=result["count"], seconds=result["elapsed"],
                    evaluated=len(records), provider_calls=call_count)), flush=True)

            with patch("services.trade_intelligence._trade_projection_service", return_value=pub), \
                 patch.object(SearchFunnel, "assessed", observed), \
                 patch.object(httpx.AsyncClient, "send", no_http), patch.object(httpx.Client, "send", no_sync):
                for row in match:
                    key = row["search"]
                    if not key.startswith(f"{index}-"):
                        continue
                    try:
                        search(key, json.loads(row["active_config"]))
                    except (ValueError, RuntimeError, KeyError, TypeError) as exc:
                        errors.append(dict(search=key, error=type(exc).__name__, reason=str(exc)[:180]))
                        print("SEARCH ERROR " + json.dumps(errors[-1]), flush=True)
                key = f"{index}-main-8"
                args = next(json.loads(row["active_config"]) for row in match if row["search"] == key)
                search(f"{key}-repeat", args)
                for goal in ("WIN NOW", "RETOOL", "REBUILD"):
                    request = dict(args, strategy=goal)
                    search(f"{index}-goal-{goal.lower().replace(' ', '-')}", request)
                extra(index,data,pub)
                fixed=[]
                for filename in ('review-65.csv','independent-282.csv'):
                    review=filename.startswith('review')
                    for item in csv.DictReader(open('/bench/'+filename)):
                        if (item.get('league') != name if review else int(item['i'])!=index):continue
                        req=dict(active_roster_id=int(item['club' if review else 'a']),partner_roster_id=int(item['partner' if review else 'b']),
                             strategy=item['strategy' if review else 'goal'],assets_sent=json.loads(item['sent_ids' if review else 'send']),
                             assets_received=json.loads(item['received_ids' if review else 'take']))
                        entry=dict(key=item.get('card') or item['id'],id=item['id'],sample=filename,req=req)
                        try:
                            rr=evaluate_trade_request(data,req,projection_reader=pub)
                            entry.update(serialize_offer(rr),depth=rr['evaluation'].get('decision_depth'))
                            if item['id']=='765bbcbc8f62':
                                print('GOFF',HEAD,json.dumps(entry),flush=True)
                                write(OUT/(HEAD+'-goff.json'),dict(**entry,strategic=rr['evaluation']['dimensions']['strategic_fit']))
                        except (ValueError,RuntimeError,TypeError,KeyError) as ex:
                            entry.update(error=type(ex).__name__,reason=str(ex)[:120])
                        fixed.append(entry)
                write(OUT/f'{HEAD}-fixed-{index}.json',fixed)
                missing=set(range(1,len(data['teams'])+1))-{int(row['club']) for row in match if row['search'].startswith(f"{index}-")}
                for a in sorted(missing):
                    search(f"{index}-club-{a}",dict(active_roster_id=a,workflow="recommended",strategy="WIN NOW"))
                for case in cases:
                    if case["i"] != index:
                        continue
                    request = dict(active_roster_id=case["a"], partner_roster_id=case["b"],
                        strategy=case["strategy"], assets_sent=case["give"], assets_received=case["take"])
                    try:
                        result = evaluate_trade_request(data, request, projection_reader=pub)
                        write(OUT / f"{HEAD}-case-{case['key']}.json",dict(**serialize_offer(result),depth=result["evaluation"].get("decision_depth"),horizon=result["evaluation"].get("multi_horizon_impact"),strategic=result["evaluation"]["dimensions"].get("strategic_fit")))
                    except (ValueError, RuntimeError, KeyError, TypeError) as exc:
                        errors.append(dict(case=case["key"], error=type(exc).__name__, reason=str(exc)[:180]))
                        print("CASE ERROR " + json.dumps(errors[-1]), flush=True)
            assert not call_count, "prepared request called a provider"
        receipt = dict(head=HEAD, elapsed=perf_counter()-start, cpu=process_time()-cpu,
            peak=int((memory/"memory.peak").read_text()), memory_max=2147483648, swap_max=0,
            events_before=cap_events, events_after=(memory/"memory.events").read_text(), files=paths,
            errors=errors, preparation=published, input_sha={p.name:digest(p) for p in sorted(FROZEN.glob("*.json"))})
        write(OUT / f"{HEAD}-summary.json", receipt)
        assert all(x.split()[1]=="0" for x in receipt["events_after"].splitlines() if x.startswith("oom"))
        print("REPLAY " + json.dumps(receipt), flush=True)



if sys.argv[1]=="capture":
 collect()
 for i in range(4):prior(i)
else:run()
