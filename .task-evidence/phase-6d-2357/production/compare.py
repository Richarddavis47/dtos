"""Regenerate the comparison offline from the compact evaluation ledgers."""
from collections import Counter,defaultdict
from pathlib import Path
import csv,json,gzip,statistics,hashlib
base=Path(__file__).resolve().parent
I=base/'inputs'
D=base/'results';D.mkdir(exist_ok=True)
def load(name):return json.loads((I/name).read_text())
def lines(name):
 with gzip.open(I/name,'rt') as f:
  return [json.loads(l) for l in f]
def save(f,rows):
 with open(D/f,'w',newline='') as fp:
  out=csv.DictWriter(fp,fieldnames=list(rows[0]) if rows else ['search','id','change','partner','give','take','classification','reason','structure']);out.writeheader();out.writerows(rows)
def games(x):
 return {row['id']:row for main in x['returned']+sum(x['markets'],[]) for row in [main]+main.get('variants',[])}
def key(i,a,b,g,h):return hashlib.sha256(str((i,a,b,sorted(g),sorted(h))).encode()).hexdigest()[:12]
def label(row,side):
 return ' + '.join(names[str(i)].get(x,x) for x in row[side])
def fam(row):
 def side(k):return '+'.join(sorted('pick' if '-R' in x else positions[str(i)].get(x,'?') for x in row[k]))
 return side('give')+' for '+side('take')
def count(r):return len({e['id'] for e in r})
prior={x['search']:x for x in csv.DictReader(open(I/'prior.csv'))}
names,positions=load('names.json')
paired=[{x['search']:x for x in lines(v+'.jsonl.gz')} for v in ['before','after']]
assert set(prior)==set(paired[0])==set(paired[1]) and len(prior)==56
archive={v['search']:v for v in lines('archive.jsonl.gz')}
out=[];detail=[];visible=[];summary={};hit=defaultdict(set); main=set(); fams=[]; resultIDs=defaultdict(set)
credible='CREDIBLE RECOMMENDATION'
def pid(records):return {r['id']:r for r in records}
order=[]
for k,t in prior.items():
 i=int(k[0]);l,r=(d[k] for d in paired)
 assert l['config']==r['config']
 cfg=l['config'];club=cfg['active_roster_id']
 if cfg.get('strategy')=='WIN NOW':main.add((i,club))
 row={n:t[n] for n in ['search','league','club','workflow','target','goal','archive_full','archive_rows','phase6b_full','phase6b_rows']}
 original=archive[k]
 assert original['config']==cfg
 row['archive_2356_full']=len(original['records'])
 row['archive_2356_primary']=len(original['returned'])
 row['archive_2356_eligible']=original['counts']['eligible']
 row['archive_2356_hard']=original['counts']['hard_invalid']
 row['archive_2356_leading']=' | '.join(f"{a['reason']} ({a['count']})" for a in (original.get('guidance') or {}).get('limits',[])[:2])
 row['prior_2355_full']=t['after_full'];row['prior_2355_rows']=t['after_rows']
 x,y=[pid(q['records']) for q in (l,r)]
 assert l['records']==r['records'], k
 def flattened(m):
  return {p:{a:b for a,b in u.items() if a!='variants'} for p,u in games(m).items()}
 assert flattened(l)==flattened(r), k
 for field in ['returned','explore','markets','guidance']:
  if l[field]!=r[field]:order.append(dict(search=k,field=field,before=l[field],after=r[field]))
 assert l['counts']==r['counts'],k
 for stage,q in [('old',l),('new',r)]:
  z=q['counts'];allrows=games(q);records=pid(q['records']);g=q['guidance'] or {}
  assert len(records)==z['evaluated']==len(q['records']) and z['evaluated']<=z['evaluation_budget'] and not z['provider_requests']
  for rid,v in records.items():
   assert rid==key(i,club,v['partner'],v['give'],v['take'])
   if cfg.get('strategy')=='WIN NOW':hit[stage].add(rid)
   resultIDs[stage].add(rid)
  details=dict(cpu_s=q['cpu'],roster_blocks=sum(v['execution']=='REQUIRES ROSTER RESOLUTION' for v in q['records']),generated=z['constructions_generated'],constructed=z.get('packages_constructed',z.get('proposals_considered')),evaluated=z['evaluated'],budget=z['evaluation_budget'],at_limit=int(z['budget_reached']),qualified=sum(v['status']==credible for v in records.values()),primary=len(q['returned']),visible=len(allrows),credible_visible=sum(v['status']==credible for v in allrows.values()),optional_visible=sum('OPTIONAL' in str(v['status']) for v in allrows.values()),alternatives=len(set(allrows)-set(pid(q['returned']))),exploratory=count(q['explore']),partners=len({e['partner'] for e in records.values()}),structures=len({fam(e) for e in records.values()}),status=g.get('status','results' if q['returned'] else 'no result'),hold=(g.get('hold') or {}).get('count',0),leading=' | '.join(f"{a['reason']} ({a['count']})" for a in g.get('limits',[])[:2]),action=g.get('action',''),generation_s=(q.get('timings') or {}).get('candidate_generation'),seconds=q['sec'],peak_process_bytes=q['peak'],rss_after_gc=q['after_gc'],provider=z['provider_requests'])
  for field in ['hard_invalid','missing_evidence','analysis_goal_required','counterparty_limited','strategically_rejected','filtered','eligible']:details[field]=z[field]
  assert sum(details[f] for f in list(details)[-7:])==len(records)
  row.update({stage+'_'+n:v for n,v in details.items()})
  for oid,v in allrows.items():
   sides=v['sides']
   visible.append(dict(search=k,stage=stage,id=oid,first=oid in pid(q['returned']),changed=oid not in games(r if stage=='old' else l),owner=club,partner=v['partner'],give=label(v,'give'),take=label(v,'take'),sent=v['market']['sent'],received=v['market']['received'],owner_week=sides[0][0],partner_week=sides[1][0],owner_mean=sides[0][1],partner_mean=sides[1][1],classification=v['status'],grade=v['grade'],other=v['partner_fit'],reason=' '.join(v['why'] or [])))
 row.update(added=len(y.keys()-x.keys()),displaced=len(x.keys()-y.keys()),added_structures=' | '.join(sorted({fam(e) for e in y.values()}-{fam(e) for e in x.values()})),added_visible=' '.join(sorted(games(r).keys()-games(l).keys())),lost_visible=' '.join(sorted(games(l).keys()-games(r).keys())))
 out.append(row)
 for v in sorted(y.keys()^x.keys()):
  e=x.get(v) or y[v]
  detail.append(dict(search=k,id=v,change='added' if v in y else 'displaced',partner=e['partner'],give=label(e,'give'),take=label(e,'take'),classification=e['status'],reason=' '.join(e['why'] or []),structure=fam(e)))
win=[r for r in out if r['goal']=='WIN NOW']
assert len(win)==24
for tag,part in [('all',out),('win_now',win)]:
 for stage in ['old','new']:
  s={n:sum(r[stage+'_'+n] for r in part) for n in ['generated','constructed','evaluated','at_limit','qualified','primary','visible','credible_visible','optional_visible','alternatives','exploratory','partners','structures','provider','hard_invalid','missing_evidence','analysis_goal_required','counterparty_limited','strategically_rejected','filtered','eligible']}
  s.update(distinct=len(hit[stage] if tag=='win_now' else resultIDs[stage]),empty=sum(not r[stage+'_primary'] for r in part),seconds=sum(r[stage+'_seconds'] for r in part),memory=max(r[stage+'_peak_process_bytes'] for r in part),median=statistics.median(r[stage+'_seconds'] for r in part),generation_s=sum(r[stage+'_generation_s'] or 0 for r in part))
  summary[tag+'_'+stage]=s
save('all-56.csv',out);save('win-now-24.csv',win);save('changed.csv',detail);save('visible.csv',visible)
ref=lines('reference.jsonl.gz');refs={}
for d in ref:
 rid=d['key']
 assert key(d['i'],d['a'],d['b'],d['give'],d['take'])==rid
 if rid in refs:
  assert refs[rid]['status']==d['status']
  refs[rid]['families']+=d['families']
 else:refs[rid]=d
for hold in (False,True):
 universe=[r for r in refs.values() if r['holdout']==hold]; info={'unique':len(universe),'verdict':dict(Counter(x['status'] for x in universe)),'partners':len({(r['i'],r['a'],r['b']) for r in universe})}
 for s in ['old','new']:
  match=[r for r in universe if r['key'] in hit[s]]
  info[s]=dict(intersection=len(match),classification=dict(Counter(x['status'] for x in match)),credible_only_reference=[x['key'] for x in universe if x['key'] not in hit[s] and x['status']==credible])
 summary['archived_holdout_overlap' if hold else 'archived_reference_overlap']=info
save('reference.csv',[dict(id=v['key'],league_index=v['i'],owner=v['a'],other=v['b'],holdout=v['holdout'],send=' + '.join(v['names'][0]),receive=' + '.join(v['names'][1]),families=' '.join(sorted(set(v['families']))),status=v['status'],before=v['key'] in hit['old'],after=v['key'] in hit['new'],why=' '.join(v.get('why') or [])) for v in refs.values()])
(D/'totals.json').write_text(json.dumps(summary,indent=2)+'\n')
print('Verified all paired searches and shared assessments.')

(D/'order.json').write_text(json.dumps(order,indent=2)+'\n')
