"""Reproduce from repo root using PYTHONPATH=. and the matching receipt directory."""
from pathlib import Path
import itertools, collections, json, re, subprocess
from src.core.trade_intelligence.lineup import optimal_legal_lineup
out=Path(__file__).resolve().parent
meta=json.loads((out.parent/'source.json').read_text())
assert subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()==meta['candidate']
def save(k,data):
 (out/(k+'.json')).write_text(json.dumps(dict(source=meta,results=data),indent=2)+'\n')
leagues=json.loads((out.parent/'sleeper-source-replay.json').read_text())['leagues']
# Independent oracle uses combinations of athletes and a bipartite augmenting path for each set.
flex={'SUPER_FLEX':('QB','RB','WR','TE'),'FLEX':('RB','WR','TE'),'REC_FLEX':('WR','TE'),'WRRB_FLEX':('WR','RB')}
projections={'QB':[25,21,18],'RB':[17,13,10,0],'WR':[19,14,11,9],'TE':[16,8],'K':[7],'DEF':[6]}
pool=[dict(id=k+str(i),position=k,projection=v) for k,vs in projections.items() for i,v in enumerate(vs)]
pool[-3]['fantasy_positions']=['WR','TE']
def legal(slots,combo):
 match={}
 def assign(s,seen):
  for p in combo:
   k=p['id']
   if k in seen or not set(p.get('fantasy_positions',[p['position']])).intersection(flex.get(slots[s],[slots[s]])):continue
   seen.add(k)
   if k not in match or assign(match[k],seen):
    match[k]=s;return True
  return False
 return all(assign(s,set()) for s in range(len(slots)))
observed=[]
for lg in leagues:
 slots=lg['scoring_slots']; before=None
 for variant in ['intact','reserve','bye','incomplete']:
  players=[dict(p) for p in pool]
  if variant=='reserve':players[0]['roster_slot']='IR'
  if variant=='bye':players[0]['bye_week']=15
  if variant=='incomplete':
   for p in players:
    if p['position']=='QB':p['projection']=None
  dtos=optimal_legal_lineup(players,slots,week=15)
  used=[p.asset_id for p in dtos.entries]
  assert len(set(used))==len(used)
  if variant=='incomplete':
   assert not dtos.available and dtos.projected_points is None and 'QB' in dtos.unsupported_slots and len(dtos.missing_player_ids)==3
   oracle=None
  else:
   subset=players if variant=='intact' else players[1:]
   oracle=max(sum(p['projection'] for p in combo) for combo in itertools.combinations(subset,len(slots)) if legal(slots,combo))
   assert oracle==dtos.projected_points and legal(slots,[p for p in subset if p['id'] in used])
  if variant=='intact':before=oracle
  observed.append(dict(league_settings=lg['league'],scenario=variant,oracle=oracle,dtos=dtos.projected_points,change=oracle-before if oracle is not None else None,filled=len(used),slots=len(slots),known_subtotal=dtos.known_starters_subtotal,assignments=[(e.slot,e.asset_id) for e in dtos.entries]))
save('independent-lineups',dict(coverage='Public Sleeper starting requirements with illustrative player projections. No live player or owner projection claim.',pool=pool,cases=observed))
tokens=re.compile(r'\b(?:unavailable|unknown|missing|pending|n/a|null|undefined|beta|pre-?release)\b',re.I)
names=subprocess.check_output(['git','ls-files','--','src','routes','services','components','static/js','templates'],text=True).splitlines()
hits=[]; files=collections.Counter(); freq=collections.Counter()
for n in names:
 if not n.endswith(('.py','.js','.html')): continue
 scope='presentation and routes' if n.startswith(('src/ui/','components/','templates/','routes/','static/js/')) else 'services and backend'
 files[scope]+=1
 for i,line in enumerate(Path(n).read_text().splitlines(),1):
  for m in tokens.finditer(line):
   token=m.group().lower()
   freq[(scope,token)]+=1
   hits.append([n,i,token])
save('marker-register',dict(method='Lexical match counts including comments, logic, data literals and diagnostics. Review against rendered states. No assertion that a hit is a customer defect.',files=files,counts={s:{t:n for (a,t),n in freq.items() if a==s} for s in files},locations=hits))
