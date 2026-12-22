"""Audit released observations only. Run with the pinned bench and final directories and a clean output directory."""
import csv,json,sys,math,hashlib,collections,itertools
from pathlib import Path
bench,final,out=map(Path,sys.argv[1:4])
out.mkdir(exist_ok=True)
csv.field_size_limit(16*1024**2)
def read(p):
    with p.open(encoding='utf-8-sig',newline='') as fh:
        return list(csv.DictReader(fh))
def dump(name,rows):
    with (out/name).open('w',encoding='utf8',newline='') as fh:
        wr=csv.DictWriter(fh,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        wr.writeheader()
        wr.writerows(rows)
def check(d):
    for line in (d/'SHA256SUMS').read_text().splitlines():
        digest,path=line.split(maxsplit=1)
        assert hashlib.sha256((d/path.lstrip('*')).read_bytes()).hexdigest()==digest,path
for d in (bench,final):check(d)
rows=[r for r in read(bench/'decisions.csv') if r['build']=='2360']
assert len(rows)==14927 and len({r['id'] for r in rows})==11739
assert len({(r['key'],r['id']) for r in rows})==len(rows)
eligible=[r for r in rows if r['cls'] in ('CREDIBLE RECOMMENDATION','OPTIONAL / LOWER-RANKED TRADE')]
classes=collections.Counter(r['cls'] for r in rows)
assert classes['CREDIBLE RECOMMENDATION']==110 and len(eligible)==112
searches=read(final/'all-searches.csv')
look={r['key']:r for r in searches}
assert len(look)==len(searches)==102 and len(set(r['key'] for r in rows))==102
for a in searches:
    assert sum(b['key']==a['key'] for b in rows)==int(a['after_evaluated'])
    assert a['after_calls']=='0'
    assert a['after_distinct']==a['after_evaluated']
    assert sum(b['key']==a['key'] for b in eligible)==int(a['after_credible'])+int(a['after_optional'])
def release(s):
    return {(k.removeprefix('after_') if k.startswith('after_') else k):v for k,v in s.items() if k in ('key','scope','league','workflow','goal','club','target') or k.startswith('after_')}
current=[release(s) for s in searches]
win=[r for r in current if r['goal']=='WIN NOW' and r['scope'] in ('main','holdout')]
assert len(win)==54
dump('build-2360-searches.csv',current)
dump('build-2360-win-now.csv',win)
dump('build-2360-eligible.csv',eligible)
dump('build-2360-coverage.csv',read(bench/'coverage.csv'))
reviews=read(final/'visible-review.csv')
notes=json.loads((Path(__file__).parent/'independent.json').read_text())
assert len(notes)==len(reviews)==66
status={'N':'Negotiate specific terms','H':'Hold existing assets','P':'Pursue as offered','I':'Insufficient evidence','W':'Wait'}
depth={r['id']:r['depth'] for r in read(bench/'reviewed-recheck.csv')}
def annotate(r):
    code,why=notes[r['id']+'-'+r['key']].split('|',1)
    return {**{k:v for k,v in r.items() if k not in ('interpretation','management_reason')},
            'independent_7b':status[code],'reason_7b':why,
            'exact_id_depth_recheck':depth.get(r['id'],'unavailable in 65 fixed rechecks')}
vis=[annotate(r) for r in reviews if r['position_after']]
assert len(vis)==65
dump('build-2360-individual-review.csv',vis)
dump('withdrawn-2359.csv',[annotate(r) for r in reviews if not r['position_after']])
ids={(r['key'],r['id']):r['review_no'] for r in vis}
assert len(ids)==65 and set(ids)<={(r['key'],r['id']) for r in eligible}
def vals(r):
    v=json.loads(r['values'])
    return v['sent'],v['received']
def price(r):return vals(r)[0]
def vector(r,i):
    return [json.loads(r['effects'])[['active','partner'][i]],json.loads(r['weekly'])[i],json.loads(r['playoff'])[i]]
def ge(x,y):
    return all(a is not None and b is not None and math.isfinite(a) and math.isfinite(b) and a+1e-8>=b for a,b in zip(x,y,strict=True))
def eq(x,y):return ge(x,y) and ge(y,x)
def sides(r):return [set(json.loads(r[k])) for k in ['send','take']]
def players(r):return [{v for v in t if '-R' not in v} for t in sides(r)]
pairs=[]
for a,b in itertools.combinations(eligible,2):
    if a['key']!=b['key']:continue
    l,h=sorted((a,b),key=lambda x:(price(x),x['id']))
    partner=l['buyer']==h['buyer']
    assert l['seller']==h['seller']==l['club']
    (ls,lt),(hs,ht)=sides(l),sides(h)
    c,p=vector(l,0),vector(l,1)
    cc,pp=vector(h,0),vector(h,1)
    family=('same return' if lt==ht else 'same outgoing' if ls==hs else 'common core' if ls&hs and lt&ht else 'shared asset' if ls&hs or lt&ht else 'separate')
    gap=price(h)-price(l)
    screen=(partner and lt==ht and gap>0 and ge(c,cc) and ge(p,pp) and l['price']==h['price']=='full'
            and all(l[k]==h[k] for k in ['cls','verdict','reserve','partner']))
    pairs.append(dict(key=l['key'],league=l['league'],goal=l['goal'],family=family,same_partner=partner,
          low=l['id'],high=h['id'],visible_low=ids.get((l['key'],l['id']),''),visible_high=ids.get((h['key'],h['id']),''),
          low_give=l['give'],low_receive=l['receive'],high_give=h['give'],high_receive=h['receive'],
          low_counterparty=l['buyer'],high_counterparty=h['buyer'],lower_send=price(l),higher_send=price(h),gross_gap=gap,
          same_players=players(l)==players(h),customer_equal=eq(c,cc),customer_at_least=ge(c,cc),
          partner_at_least=ge(p,pp) if partner else '',low_customer=c,high_customer=cc,low_partner=p,high_partner=pp,
          price_and_production_screen=screen))
dump('all-within-search-pairs.csv',pairs)
selected=[p for p in pairs if p['price_and_production_screen']]
dump('price-and-production-screen.csv',selected)
summary=dict(evaluations=len(rows),classifications=classes,distinct_packages=len({r['id'] for r in rows}),
  unique_in_search=len({(r['key'],r['id']) for r in rows}),primary=sum(int(s['primary']) for s in current),
  visible=len(vis),display_choices_by_review=collections.Counter(r['independent_7b'] for r in vis),
  empty=sum(int(s['visible'])==0 for s in current),win_now=len(win),empty_win_now=sum(int(s['visible'])==0 for s in win),
  pairs=collections.Counter(p['family'] for p in pairs),comparisons=len(pairs),flagged=len(selected),
  flagged_equal_customer=sum(p['customer_equal'] for p in selected),distinct_higher=len({p['high'] for p in selected}),
  searches_affected=len({p['key'] for p in selected}),visible_higher=sorted({int(p['visible_high']) for p in selected if p['visible_high']}),
  depth_overlap=sum(r['id'] in depth for r in vis))
assert (len(pairs),len(selected),summary['distinct_higher'],summary['visible_higher'])==(740,27,15,[7,21,36,43,44,46,55])
print(json.dumps(summary))
(out/'recount.json').write_text(json.dumps(summary,indent=2)+'\n')
