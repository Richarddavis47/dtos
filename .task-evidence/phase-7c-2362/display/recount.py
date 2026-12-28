import json,hashlib,csv,zipfile
from collections import Counter
from pathlib import Path
out=Path("results")
def save(k,data):
 (out/(k+".json")).write_text(json.dumps(data,indent=1,sort_keys=True))
def write(k,rows):
 with open(out/(k+".csv"),"w",newline="") as fp:
    w=csv.DictWriter(fp,fieldnames=list(dict.fromkeys(a for row in rows for a in row)))
    w.writeheader()
    for r in rows:w.writerow({a:json.dumps(v,ensure_ascii=False,separators=(',',':')) if isinstance(v,(dict,list)) else v for a,v in r.items()})
def read(p):return json.loads(p.read_bytes())
def ident(i,x):return hashlib.sha256(str((int(i),*x['identity'])).encode()).hexdigest()[:12]
def names(i,arr):return ' + '.join(pri[i]['names'].get(x,[x])[0] for x in arr)
def enumerate_rendered(m):
    groups=m['markets'] if m['request']['workflow']=='shop' else [m['returned']]
    for g,rows in enumerate(groups,1):
        listed={str(r['identity']) for r in rows}
        for j,r in enumerate(rows,1):
            yield r,(g,j,0)
            for n,v in enumerate(r['variants'],1):
                key=str(v['identity'])
                if key in listed:continue
                listed.add(key)
                yield v,(g,j,n)
def information(tag,root,head):
    resp={p.stem.split('-',1)[1]:read(p) for p in root.glob(head+'-?-*.json')}
    assert len(resp)==102
    ret={}
    for k,m in sorted(resp.items()):
        i=int(k[0])
        for x,pos in enumerate_rendered(m):
            aid=ident(i,x)
            assert (k,aid) not in ret
            a,b,u,v=x['identity']
            assert x['cls'] in {'CREDIBLE RECOMMENDATION','OPTIONAL / LOWER-RANKED TRADE'}
            ret[k,aid]=dict(key=k,id=aid,mode=m['request']['workflow'],goal=m['request']['strategy'],customer=a,partner=b,
                send=names(i,u),receive=names(i,v),out_ids=u,in_ids=v,position=pos,grade=x['cls'],label=x['verdict'],rationale=x['terms'],partner_view=x['partner'],
                **{n:x.get(n) for n in ('effects','weekly','playoff','reserve','values','headline','execution')})
    return resp,ret
pri=[read(Path('raw',f'prior{i}.json')) for i in range(4)]
history,legacy=information("historical",Path("hist"),"candidate")
before,old=information("baseline",Path("raw"),"baseline")
after,new=information("candidate",Path("raw"),"candidate")
assert sorted(before)==sorted(history)==sorted(after)
print("EXTENDED",len(legacy),len(old),len(new))
def placed(row):
    if not row:return None
    return list(row['position'])
def movement(a,b):
    if a is None:return 'added'
    if b is None:return 'removed'
    if a['position']!=b['position']:return 'moved'
    if any(a[n]!=b[n] for n in ('rationale','grade','label','headline','partner_view')):return 'advice'
    return 'same'
def assessed(m,p):
    return next((x for x in m['assessment_records'] if ident(m['search'][0],x)==p),{})
def state(s):
    entries=[]
    for group in s['markets'] or [s['returned']]:
        entries.extend(group)
    return [(ident(s['search'][0],x),x.get('cls')) for x in entries]
delta=[]
for k,id in sorted(old.keys()|new.keys()):
    a=old.get((k,id));b=new.get((k,id))
    detail=(b or a).copy()
    detail.pop("position")
    detail.update(before=placed(a),after=placed(b),status=movement(a,b),
      assessed_before=assessed(before[k],id).get('cls'),assessed_after=assessed(after[k],id).get('cls'),
      previous_advice=(a or {}).get('rationale'),new_advice=(b or {}).get('rationale'))
    delta.append(detail)
save("changes",[r for r in delta if r['status']!='same'])
write('all-renderable',delta)
write('historical-7b-renderable',list(legacy.values()))
write('changed-renderable',[r for r in delta if r['status']!='same'])
spec={r['key']:r for r in csv.DictReader(open('study/compact-102.csv'))}
rows=[]
for k in sorted(before):
    r=spec[k]
    row=dict(key=k,league=r['league'],scope=r['scope'],workflow=r['workflow'],club=r['club'],goal=r['goal'],designated=r['scope'] in ('main','holdout') and r['goal']=='WIN NOW')
    for side,resp,shown in [('published_capture',history,legacy),('baseline',before,old),('candidate',after,new)]:
        m=resp[k];f=m['funnel'];vis=[x for (key,id),x in shown.items() if key==k]
        coded=Counter(x['cls'] for x in m['assessment_records'])
        top=m['returned']
        row.update({side+'_'+name:x for name,x in dict(generated=f.get('packages_constructed',f.get('proposals_considered')),evaluated=len(m['assessment_records']),
           unique=len({ident(k[0],o) for o in m['assessment_records']}),credible=coded['CREDIBLE RECOMMENDATION'],optional=coded['OPTIONAL / LOWER-RANKED TRADE'],
           primary=len(top),primary_credible=sum(o['cls']=='CREDIBLE RECOMMENDATION' for o in top),
           choice_count=len(vis),credible_visible=sum(t['grade']=='CREDIBLE RECOMMENDATION' for t in vis),
           optional_visible=sum(t['grade']=='OPTIONAL / LOWER-RANKED TRADE' for t in vis),
           empty=not vis,ids=[t['id'] for t in vis],seconds=m['elapsed'],cpu=m['cpu'],process_peak=m['peak'],provider_calls=m['provider_calls'],guidance=m.get('quiet')).items()})
    rows.append(row)
write("102-searches",rows)
write("54-win-now",[r for r in rows if r["designated"]])
assert sum(x["designated"] for x in rows)==54
stats=dict(changes=Counter(r['status'] for r in delta),touched=len(set(r['key'] for r in delta if r['status']!='same')),historical_added=len(old.keys()-legacy.keys()),historical_removed=len(legacy.keys()-old.keys()))
for side in ('published_capture','baseline','candidate'):
    stats[side]={}
    for label,subset in [('all',rows),('win',[r for r in rows if r['designated']])]:
        stats[side][label]={key:sum(x[side+'_'+key] or 0 for x in subset) for key in ('generated','evaluated','credible','optional','primary','primary_credible','choice_count','credible_visible','optional_visible','empty','provider_calls')}
save('stats',stats)
print('STATS',stats)
# Record precisely where changes occurred. Never assign an unobserved objection to an unevaluated package.
for side,rs in [('before',before),('after',after)]:
    m=rs["2-club-2"]; found=[]
    for j,o in enumerate(m['assessment_records']):
        if o['identity'][1]==7 and '9228' in o['identity'][3] and len(o['identity'][3])==1:
            found.append(dict(order0=j,**o))
    save(side+'-young-observed',found)
    lookup={}
    for i in range(4):
        for x in read(Path("raw",("baseline" if side=='before' else 'candidate')+f"-fixed-{i}.json")):
            if x['sample']=='review-65.csv':
                lookup[ident(i,x)]=dict(key=x['key'],depth=x.get('depth'),goal=x['req']['strategy'])
    for q,z in (old if side=='before' else new).items():
        v=next(x for x,pos in enumerate_rendered(rs[q[0]]) if ident(q[0][0],x)==q[1])
        if v.get('depth'):lookup[q[1]]=dict(key=q[0],depth=v['depth'],goal=z['goal'])
    save(side+'-detail',lookup)
diffs=[]
for k in sorted(before):
    a,b=before[k],after[k]
    maps=[{ident(k[0],x):x for x in m['assessment_records']} for m in (a,b)]
    for left,right,kind in [(0,1,'left sample'),(1,0,'entered sample')]:
        for did in sorted(maps[left].keys()-maps[right].keys()):
            o=maps[left][did];p=o['identity']
            diffs.append(dict(key=k,id=did,change=kind,mode=a['request']['workflow'],active=p[0],partner=p[1],goal=spec[k]['goal'],
                         send=names(int(k[0]),p[2]),take=names(int(k[0]),p[3]),classed=o['cls'],legal=o['execution'],visible=(k,did) in (old if left==0 else new)))
write("assessed-turnover",diffs)
cnt=Counter((q['mode'],q['change'],q['classed']) for q in diffs)
save("turnover",[list(k)+[v] for k,v in sorted(cnt.items())])
save("qualified-turnover",[q for q in diffs if q["classed"] in ('CREDIBLE RECOMMENDATION','OPTIONAL / LOWER-RANKED TRADE')])
print("TURNOVER",cnt)

