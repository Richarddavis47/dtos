from pathlib import Path
from collections import Counter
from statistics import median
import csv, hashlib, json, shutil
dest=Path('results')
root=Path('raw')
def read(path):
    return json.loads((root/path).read_bytes())
def save(stem,rows):
    with open(dest/(stem+'.csv'),'w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        w.writeheader()
        for r in rows:w.writerow({k:json.dumps(v,ensure_ascii=False,separators=(',',':')) if isinstance(v,(list,dict)) else v for k,v in r.items()})
def js(stem,data):
    (dest/(stem+'.json')).write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
def pk(i,r):
    return hashlib.sha256(str((int(i),*r['identity'])).encode()).hexdigest()[:12]
def offers(r):
    return r['returned'] or [t for market in r['markets'] for t in market]
def visible(r):
    return [(pk(r['search'][0],item),item,group+1,n) for group,top in enumerate(offers(r)) for n,item in enumerate([top]+top['variants'])]
def projected(o):
    if not o:return {}
    return {k:o.get(k) for k in ('values','effects','weekly','playoff','reserve','price')}
def change(before,after):
    if not before or not after:return 'not assessed on both builds'
    assert projected(before)==projected(after), (before,after)
    keys=[k for k in ('cls','verdict','partner','eligible','plan') if before.get(k)!=after.get(k)]
    return ','.join(keys) or 'unchanged'
def name(i,k):
    return pri[i]['names'].get(k,[k])[0]
def describe(i,r):
    if not r or 'identity' not in r:return {}
    a,b,g,t=r['identity']
    return dict(id=pk(i,r),seller=a,buyer=b,give=' + '.join(name(i,x) for x in g),receive=' + '.join(name(i,x) for x in t),send=g,take=t)
def decision(b,a):
    p=(a or {}).get('plan') or {}
    return dict(changed=change(b,a),before=(b or {}).get('verdict'),after=(a or {}).get('verdict'),
          class_before=(b or {}).get('cls'),class_after=(a or {}).get('cls'),partner_before=(b or {}).get('partner'),
          partner_after=(a or {}).get('partner'),action=p.get('headline'),withheld=p.get('withhold'),reason=p.get('reason'),
          next_step=p.get('next_step'),**projected(a or b))
pri=[read(f'prior{i}.json') for i in range(4)]
def searches(tag):return {p.stem.split('-',1)[1]:read(p.name) for p in root.glob(tag+'-?-*.json')}
base,new=map(searches,['baseline','candidate'])
assert base.keys()==new.keys() and len(base)==102
assert read('candidate-summary.json')['input_sha']==read('baseline-summary.json')['input_sha']
hist=list(csv.DictReader(open('old/searches-102.csv')))
assert set(r['q'] for r in hist)==set(base)
out=[];audit=[];allvis=[];affected=[];explore=[];totals={};known={}
eligible={'CREDIBLE RECOMMENDATION','OPTIONAL / LOWER-RANKED TRADE'}
for r in hist:
    k=r['q'];i=int(k[0]);b=base[k];a=new[k]
    assert b['request']==a['request'] and b['provider_calls']==a['provider_calls']==0
    common=dict(key=k,scope=r['scope'],league=b['league'],workflow=b['request']['workflow'],goal=b['request'].get('strategy'),club=b['request']['active_roster_id'],target=b['request'].get('asset_id'))
    rec=common.copy()
    maps=[]
    for tag,m in [('before',b),('after',a)]:
        ps={pk(i,j):j for j in m['assessment_records']}
        maps.append(ps)
        order=visible(m)
        for j in m['exploratory']:
            explore.append(dict(build=tag,**common,**describe(i,j),cls=j['cls'],verdict=j['verdict'],partner=j['partner'],plan=j.get('plan'),**projected(j)))
        rec.update({tag+'_'+k:v for k,v in dict(discussion=len(m["exploratory"]),evaluated=len(m['assessment_records']),distinct=len(ps),primary=len(offers(m)),visible=len(order),visible_ids=[s[0] for s in order],
                    order=[(s[0],s[2],s[3]) for s in order],funnel=m['funnel'],calls=m['provider_calls'],elapsed=m['elapsed'],cpu=m['cpu'],peak=m['peak'],quiet=m.get('quiet')).items()})
        for item in m['assessment_records']:
            known[(tag,pk(i,item),common['goal'])]=item
            audit.append(dict(build=2361 if tag=='before' else 2362,**common,**describe(i,item),**projected(item),
                       cls=item['cls'],eligible=item['eligible'],verdict=item['verdict'],plan=item.get('plan'),partner=item['partner'],eid=item.get('eid'),legal=item.get('legal'),execution=item.get('execution'),headline=item.get('headline'),base_reasons=item['why']))
    out.append(rec)
    oldpos,newpos=[{id:(z,n) for id,_,z,n in visible(t)} for t in (b,a)]
    for id in sorted(maps[0].keys()|maps[1].keys()|oldpos.keys()|newpos.keys()):
        old,now=[d.get(id) for d in maps]
        obj=old or now or next(oi[1] for t in (a,b) for oi in visible(t) if oi[0]==id)
        row=dict(**common,**describe(i,obj),position_before=oldpos.get(id),position_after=newpos.get(id),**decision(old,now))
        if id in oldpos or id in newpos:
            for side,m in [('before',b),('after',a)]:
                seen=next((v for tag,v,_,_ in visible(m) if tag==id),{})
                row[side+'_terms']=seen.get('terms')
                row[side+'_headline']=seen.get('headline')
                if side=='after' and seen.get('terms'):
                    other=(seen['terms'] or {}).get('alternative_id')
                    x=next((x for x in m['assessment_records'] if x.get('eid')==other),None) if other else None
                    if x:row['compared']=dict(**describe(i,x),**projected(x),verdict=x['verdict'],partner=x['partner'],plan=x.get('plan'))
            row['moved']=oldpos.get(id)!=newpos.get(id)
            row['advice']=row['before_terms']!=row['after_terms'] or row['before_headline']!=row['after_headline']
            allvis.append(row)
        if row['changed']!='unchanged' or oldpos.get(id)!=newpos.get(id) or row.get('advice'):affected.append(row)
fixed=[];ind=[];cases=[];coverage=[]
for i in range(4):
    d=pri[i]; s=read(f'source{i}.json')
    pools=read(f'candidate-pools{i}.json')
    assert pools==read(f'baseline-pools{i}.json')
    ledger=[(a,*k) for a,t in d['teams'].items() for k in t['picks']]
    cover=dict(league=i,**{k:v for k,v in s.items() if k!='trades'},
       wins_known=sum(t['wins'] is not None for t in d['teams'].values()),picks=len(ledger),unique_picks=len({k[1:] for k in ledger}),
       exact_in_pool=sum(f'{y}-R{r}-{o}' in pools[a] for a,y,r,o in ledger),rostered=sum(t['active'] for t in d['teams'].values()),
       supported=sum(t['supported'] for t in d['teams'].values()),full_lineups=sum(t['lineup'][1]==t['slots'] for t in d['teams'].values()))
    coverage.append(cover)
    for fam,sink in [('fixed-',fixed),('independent',ind)]:
        pairs=[read(f'{tag}-{fam}{i}.json') for tag in ('baseline','candidate')]
        for x,y in zip(*pairs,strict=True):
            assert x.get('req')==y.get('req')
            assert x.get('identity')==y.get('identity')
            if x.get('identity'):
                for tag,side in [('before',x),('after',y)]:
                    ident=pk(i,side)
                    side['discovered']=[q['key'] for q in allvis if q['id']==ident and q['position_'+tag]]
                    side['assessed']=[q['key'] for q in audit if q['build']==(2361 if tag=='before' else 2362) and q['id']==ident]
            sink.append(dict(league=i,sample=x.get('sample',x.get('tag')),key=x.get('key'),original_id=x.get('id'),goal=(x.get('req') or {}).get('strategy',x.get('goal')),
                reason_missing=y.get("reason"),error_before=x.get('error'),error_after=y.get('error'),**describe(i,x),**decision(x,y),
                found_before=x.get('discovered'),found_after=y.get('discovered'),
                evaluated_before=x.get('assessed'),evaluated_after=y.get('assessed'),depth=y.get('depth'),request=x.get('req',x.get('request')),independent_screen=x.get('screen')))
    js(f'rosters-{i}',d['teams'])
    js(f'player-labels-{i}',d['names'])
    js(f'prices-{i}',pools)
for p in sorted(root.glob('baseline-case-*.json')):
    id=p.stem.split('-')[-1]; old=read(p.name);now=read(p.name.replace('baseline','candidate'))
    cases.append(dict(key=id,identity=old['identity'],**decision(old,now),depth=now.get('depth')))
assert len(fixed)==347
for tag,rs in [('before',base),('after',new)]:
    rows=[r for m in rs.values() for r in m['assessment_records']]
    visibleitems=[r for m in rs.values() for _,r,_,_ in visible(m)]
    totals[tag]=dict(searches=len(rs),evaluations=len(rows),distinct=len({pk(k[0],r) for k,m in rs.items() for r in m['assessment_records']}),classifications=Counter(r['cls'] for r in rows),
      primary=sum(len(offers(m)) for m in rs.values()),visible=len(visibleitems),visible_classes=Counter(r['cls'] for r in visibleitems),empty=sum(not offers(m) for m in rs.values()),
      requests=sum(m['provider_calls'] for m in rs.values()),cpu=sum(m['cpu'] for m in rs.values()),elapsed=sum(m['elapsed'] for m in rs.values()),
      peak_rss=max(m['peak'] for m in rs.values()),median_seconds=median(m['elapsed'] for m in rs.values()),decision=Counter((r.get('plan') or {}).get('headline','none') for r in rows))
    for scope in ['main','goal','holdout','repeat','original']:
        sample=[rs[r['q']] for r in hist if r['scope']==scope and r['strategy']=='WIN NOW']
        if sample:totals[tag][scope+'_WIN_NOW']=dict(n=len(sample),evaluated=sum(len(m['assessment_records']) for m in sample),empty=sum(not offers(m) for m in sample))
totals['added']=[r['id'] for r in allvis if r['position_after'] and not r['position_before']]
totals['removed']=[r['id'] for r in allvis if r['position_before'] and not r['position_after']]
totals['changed']=len(affected)
print('AFFECTED',len(affected))
for d in affected[:15]:print('INSPECT',d['key'],d.get('give'),d.get('receive'),d.get('position_before'),d.get('position_after'),d['action'],d['reason'])
for tag,rs in [('before',base),('after',new)]:
    totals[tag]['new_WIN_NOW']=dict(n=30,empty=sum(not offers(rs[r['q']]) for r in hist if r['scope']=='holdout'))
    totals[tag]['discussion_rows']=sum(len(m['exploratory']) for m in rs.values())
    totals[tag]['repeated']=[dict(base=k,first=rs[k]['elapsed'],warm=rs[k+'-repeat']['elapsed'],
      same=[o[0] for o in visible(rs[k])]==[o[0] for o in visible(rs[k+'-repeat'])],
      assessed_same=[pk(k[0],o) for o in rs[k]['assessment_records']]==[pk(k[0],o) for o in rs[k+'-repeat']['assessment_records']]) for k in [str(i)+'-main-8' for i in range(4)]]
    totals[tag]['scopes']={sc:dict(n=len(ss),mean=round(sum(m['elapsed'] for m in ss)/len(ss),3),empty=sum(not offers(m) for m in ss),primary=sum(len(offers(m)) for m in ss),visible=sum(len(visible(m)) for m in ss),evaluations=sum(len(m['assessment_records']) for m in ss)) for sc in ('main','holdout','goal','repeat') if (ss:=[rs[q['q']] for q in hist if q['scope']==sc])}
for r in cases:
    h=next((a for a in csv.DictReader(open('old/cases-14.csv')) if a['id']==r['key']),{})
    r['sent_label']=h.get('sent')
    r['received_label']=h.get('received')
totals["fixed"]=dict(length=len(fixed),missing=sum(bool(i['error_after']) for i in fixed),changes=Counter(i['changed'] for i in fixed))
totals["new_independent"]=dict(length=len(ind),missing=sum(bool(i['error_after']) for i in ind),changes=Counter(i['changed'] for i in ind))
totals['matched_returned']=dict(moved=sum(x['moved'] for x in allvis),advice=sum(x['advice'] for x in allvis),terms=Counter(x['after_terms']['title'] for x in allvis if x['after_terms']))
js('review',allvis)
js('visible-depth',[dict(key=k,id=id,build=tag,depth=item.get('depth'),strategy=item.get('strategy')) for tag,rs in [('2361',base),('2362',new)] for k,m in rs.items() for id,item,z,n in visible(m)])
stable=Counter()
for k in base:
    before=base[k]['assessment_records']
    after=new[k]['assessment_records']
    stable['same_assessment_order']+=int([pk(k[0],x) for x in before]==[pk(k[0],x) for x in after])
    lookup={pk(k[0],x):x for x in before}
    for item in after:
        old=lookup.get(pk(k[0],item))
        if old:
            stable['common']+=1
            for f in ('values','weekly','playoff','effects','reserve','price','legal','execution','cls','eligible','partner','verdict','headline','plan'):
                stable['changed_'+f]+=int(old.get(f)!=item.get(f))
totals['stable']=stable
js('historical-rechecks',[{k:v for k,v in r.items() if k not in ('depth','request')} for r in fixed if r['sample']=='review-65.csv'])
js('cases-summary',[{k:v for k,v in r.items() if k!='depth'} for r in cases])
js('coverage',coverage)
js('evaluation-changes',[{k:v for k,v in r.items() if k != 'depth'} for r in affected if not r['position_before'] and not r['position_after']])
js('independent-summary',[{k:v for k,v in r.items() if k not in ('depth','request')} for r in ind])
js('input-requests',[dict(key=k,request=base[k]['request']) for k in base])
assert sum(r['scope'] in ('main','holdout') and r['goal']=='WIN NOW' for r in out)==54
assert len(cases)==14
for tag,rs in [('before',base),('after',new)]:
    counts=Counter()
    pairs=[]
    for k,m in sorted(rs.items()):
        rows=m['assessment_records']
        counts['repeat_within_request']+=len(rows)-len({pk(k[0],i) for i in rows})
        for i,x in enumerate(rows):
            if x['cls'] not in eligible:continue
            for y in rows[i+1:]:
                if y['cls'] not in eligible:continue
                comp=x['identity'][1]==y['identity'][1]
                ti=x['identity'][3]==y['identity'][3]
                shared_spend=x['identity'][2]==y['identity'][2]
                a,b=sorted([x,y],key=lambda v:v['values']['sent'])
                z=lambda r:[(r['effects'] or {}).get('active'),r['weekly'][0],r['playoff'][0]]
                same=z(a)==z(b) and all(v is not None for v in z(a))
                gap=b['values']['sent']-a['values']['sent']
                counts['credible_or_optional_pairs']+=1
                counts['same_trade_partner_and_return']+=int(comp and ti)
                counts['identical_outgoing']+=int(shared_spend)
                counts['same_buyer_output_different_spend']+=int(comp and ti and same and gap>0)
                if comp and ti or shared_spend:
                    pairs.append(dict(key=k,left=pk(k[0],a),right=pk(k[0],b),same_partner=comp,same_return=ti,same_spend=shared_spend,customer_periods_equal=same,gap=gap,
                     left_out=a['identity'][2],right_out=b['identity'][2],left_in=a['identity'][3],right_in=b['identity'][3],
                     left_football=projected(a),right_football=projected(b),left_cls=a['cls'],right_cls=b['cls']))
    save('pairs-'+tag,pairs)
    js('equal-output-'+tag,[r for r in pairs if r['same_partner'] and r['same_return'] and r['customer_periods_equal'] and r['gap']])
    totals[tag]['comparisons']=counts
js('summary',totals)
print('SUMMARY',json.dumps(totals))
print('COVERAGE',json.dumps(coverage))
for stem,rows in [('searches-102',out),('win-now',[q for q in out if q['goal']=='WIN NOW']),('cases',cases),('coverage',coverage),
    ('fixed',fixed),('independent',ind),('decisions',audit),('affected',affected),('all-visible',allvis)]:
    save(stem,rows)
    print('ROWS',stem,len(rows))
save('exploratory',explore)
save('fixed-review', [{k:v for k,v in i.items() if k not in ['depth','request']} for i in fixed if i['sample']=='review-65.csv' or i.get('action') or i.get('original_id')=='765bbcbc8f62'])
for q in ('main','holdout','goal','repeat'):save(q+'-searches',[r for r in out if r['scope']==q])
save('win-now-54',[r for r in out if r['scope'] in ('main','holdout') and r['goal']=='WIN NOW'])
save('independent-recheck',[r for r in fixed if r['sample']=='independent-282.csv'])
save('reviewed-recheck',[r for r in fixed if r['sample']=='review-65.csv'])
for p in root.iterdir():
    if p.name in ('freeze.json','capture.json','run.py','study.py','dependencies.txt','image.txt','checkout.txt','baseline.log','candidate.log','preflight.log') or p.name.endswith(('-summary.json','-goff.json')):
        shutil.copy(p,dest/p.name)

def summary_row(k,m):
    rows=m['assessment_records']
    funnel=m['funnel']
    adm=funnel.get('construction_admission') or {}
    outcome=Counter(r['cls'] for r in rows)
    return dict(key=k,league=m['league'],workflow=m['request']['workflow'],club=m['request']['active_roster_id'],goal=m['request'].get('strategy'),
        constructed=sum(t.get('constructed_candidates',0) for t in funnel.get('stages',[])),pairs=funnel.get('constructions_generated',0),
        ownership_screened=adm.get('ownership_rejected_assets'),capacity_screened=adm.get('roster_capacity_rejected_checks'),
        repeated_or_not_assessed=sum(t.get('constructed_candidates',0) for t in funnel.get('stages',[]))-len(rows),
        assessed=len(rows),unique=len(set(pk(k[0],r) for r in rows)),credible=outcome['CREDIBLE RECOMMENDATION'],
        optional=outcome['OPTIONAL / LOWER-RANKED TRADE'],hard=outcome['HARD INVALID'],missing=outcome['MISSING REQUIRED EVIDENCE'],
        space=sum(r.get("execution")=="REQUIRES ROSTER RESOLUTION" for r in rows),
        poor=outcome['STRATEGICALLY POOR'],partner=outcome['COUNTERPARTY LIMITED'],primary=len(offers(m)),visible=len(visible(m)),
        calls=m['provider_calls'],seconds=m['elapsed'],cpu=m['cpu'],rss=m['peak'],empty=int(not offers(m)))
def counts(rows):
    names=['constructed','pairs','repeated_or_not_assessed','assessed','credible','optional','hard','missing','space','poor','partner','primary','visible','calls','empty']
    return {k:sum(r[k] for r in rows) for k in names}
for tag,rs in [('before',base),('after',new)]:
    info=[summary_row(k,m) for k,m in sorted(rs.items())]
    save(tag+'-funnel',info)
    totals[tag]['modes']={mode:counts([r for r in info if r['workflow']==mode]) for mode in ['trade_for','shop','recommended']}
    totals[tag]['designated']=counts([r for r in info if r['goal']=='WIN NOW' and r['key'] in {x['q'] for x in hist if x['scope'] in ('main','holdout')}])
    totals[tag]['kernel']={k:v for k,v in read(('baseline' if tag=='before' else 'candidate')+'-summary.json').items() if k not in ('files','input_sha','preparation')}
    trace=rs['2-club-2']
    js('young-'+tag,dict(request=trace['request'],stages=trace.get('stages'),construction=[t for t in trace['funnel']['stages'] if t.get('partner_id')==7],
        assessed=[o for o in trace['assessment_records'] if o['identity'][1]==7 and '9228' in o['identity'][3]]))
    print('STATS',tag,totals[tag]['modes'])
save('compact-102',[{k:v for k,v in r.items() if not k.endswith('_funnel')} for r in out])
save('designated-54',[{k:v for k,v in r.items() if not k.endswith('_funnel')} for r in out if r['scope'] in ('main','holdout') and r['goal']=='WIN NOW'])
eligible_states={'CREDIBLE RECOMMENDATION','OPTIONAL / LOWER-RANKED TRADE'}
diff=[]
for x in affected:
    if x['class_before'] in eligible_states or x['class_after'] in eligible_states or x['position_before'] or x['position_after']:
        diff.append(x)
save('qualified-changes',diff)
visible_delta=[q for q in allvis if q['moved'] or q['advice'] or q['changed']!='unchanged']
save('changed-visible',visible_delta)
js('changed-condensed',[{k:v for k,v in q.items() if k in ('id','key','goal','club','buyer','give','receive','partner_before','partner_after','values','effects','weekly','playoff','reserve','position_before','position_after','class_before','class_after','action','reason','advice')} for q in visible_delta])
js('choice-list',[{k:v for k,v in q.items() if k in ('id','key','goal','club','buyer','give','receive','partner_before','partner_after','values','effects','weekly','playoff','reserve','position_before','position_after','class_before','class_after','action','reason')} for q in allvis])
for k,items in [('preserved', [x for x in fixed if x['sample']=='independent-282.csv']),('prior_visible',[x for x in fixed if x['sample']=='review-65.csv']),('additional',ind)]:
    info={}
    for tag in ['before','after']:
        subset=[x for x in items if x['class_'+tag]=='CREDIBLE RECOMMENDATION']
        matched=lambda x,q: [key for key in x[q+'_'+tag] or [] if base[key]['request'].get('strategy')==x['goal']]
        def opportunity(x):
            return any(m['request']['active_roster_id']==x['seller'] and int(key[0])==x['league'] and m['request'].get('strategy')==x['goal'] and (m['request']['workflow']=='recommended' or m['request'].get('asset_id') in x['send' if m['request']['workflow']=='shop' else 'take']) for key,m in base.items())
        applicable=[x for x in subset if opportunity(x)]
        info[tag]=dict(sample=len(items),credible=len(subset),in_scope=len(applicable),
             assessed=sum(bool(matched(x,'evaluated')) for x in applicable),visible=sum(bool(matched(x,'found')) for x in applicable))
        for x in subset:
            x['in_scope_'+tag]=opportunity(x)
            x['same_goal_visible_'+tag]=matched(x,'found')
            x['same_goal_assessed_'+tag]=matched(x,'evaluated')
    totals[k+'_reference']=info
    save(k+'-reference',items)
    print('REFERENCE',k,info)
js('summary',totals)
js('candidate-probe-decisions',[{k:v for k,v in r.items() if k not in ('depth','request')} for r in ind+fixed if r['class_after']=='CREDIBLE RECOMMENDATION' and r['sample']!='review-65.csv'])

# Preserve the 7B counting convention and independently account for Shop returns rendered under each market.
def shop_extra(m):
    rendered={it[0] for it in visible(m)}
    return [(pk(m['search'][0],x),x,g+1,n) for g,market in enumerate(m.get('markets',[])) for n,x in enumerate(market) if pk(m['search'][0],x) not in rendered]
extra_rows=[]
timing=[]
bridges=[]
for k,m in sorted(base.items()):
    l=int(k[0])
    for tag,rs in [('before',base),('after',new)]:
        q=rs[k]
        f=q['funnel']
        obs=q['assessment_records']
        vis=visible(q)+shop_extra(q)
        pd={index:o for index,o,_,_ in vis}
        admitted=f.get('construction_admission') or {}
        timing.append(dict(key=k,side=tag,workflow=q['request']['workflow'],league=l,
           goal=q['request'].get('strategy'),time=q['elapsed'],cpu=q['cpu'],rss=q['peak'],
           total_assessed=len(obs),shown=len(vis),held_back=sum(o['cls'] in eligible_states and pk(l,o) not in pd for o in obs),
           eligible_partners=f.get('eligible_partners'),visited=f.get('teams_searched'),
           limit=f.get('evaluation_budget'),exhausted=f.get('budget_reached'),
           generated=f.get('packages_constructed',f.get('proposals_considered')),capacity_rejected_checks=admitted.get('roster_capacity_rejected_checks'),
           **(f.get('timings_seconds') or {})))
        for ident,v,g,n in shop_extra(q):
            extra_rows.append(dict(side=tag,key=k,market=g,number=n,**describe(l,v),**projected(v),cls=v['cls'],terms=v['terms'],plan=v['plan']))
        if tag=='after':
            for rid,kind,u,v,sub in q.get('stages',[]):
                if not sub:continue
                possible=[(n,o) for n,o in enumerate(obs) if o['identity'][1]==rid and u in o['identity'][2] and v in o['identity'][3] and sub in o['identity'][2]+o['identity'][3] and sum(map(len,o['identity'][2:]))==3]
                hit=possible[0] if possible else None
                ident=pk(l,hit[1]) if hit else None
                bridges.append(dict(key=k,rid=rid,send=u,get=v,supplement=sub,assessment0=hit[0] if hit else None,package=ident,cls=hit[1]['cls'] if hit else None,shown=ident in pd,previous=any(pk(l,x)==ident for x in m['assessment_records'])))
    for rec in (m,new[k]):
        assert len(rec['assessment_records'])<=rec['funnel'].get('evaluation_budget',0)
save('extra-shop-rows',extra_rows)
save('performance',timing)
save('last-discovery-complements',bridges)
totals['last_discovery']=dict(identified=len(bridges),in_evaluation=sum(bool(x['package']) for x in bridges),incremental=sum(bool(x['package']) and not x['previous'] for x in bridges),incremental_shown=sum(x['shown'] and not x['previous'] for x in bridges))
for tag,rs in [('before',base),('after',new)]:
    subset=[x for x in timing if x['side']==tag]
    totals[tag]['effort']={k:sum(x.get(k) or 0 for x in subset) for k in ('shown','generated','held_back','exhausted','candidate_generation','shared_evaluation','discovery','capacity_rejected_checks')}
    totals[tag]['shop_extra']=sum(x['side']==tag for x in extra_rows)
    totals[tag]['repeats']=[]
    for i in range(4):
        ka=f'{i}-main-8'
        m,n=rs[ka],rs[ka+'-repeat']
        totals[tag]['repeats'].append(dict(i=i,first=m['elapsed'],repeat=n['elapsed'],same_request=m['request']==n['request'],
              same_evaluated_order=[x['identity'] for x in m['assessment_records']]==[x['identity'] for x in n['assessment_records']],
              same_visible_order=[x[0] for x in visible(m)+shop_extra(m)]==[x[0] for x in visible(n)+shop_extra(n)]))
    totals[tag]['completeness']={fam:dict(asked=len(items),assessable=sum(bool(x.get('class_'+tag)) for x in items),
        breakdown=Counter(x.get('class_'+tag) or 'unavailable' for x in items)) for fam,items in [('fixed',fixed),('historical',cases),('new',ind)]}
    totals[tag]['between_modes']={mode:dict(requests=sum(m['request']['workflow']==mode for m in rs.values()),
        affected=sum(b['workflow']==mode and b['moved'] for b in allvis),generated=sum(r['generated'] or 0 for r in subset if r['workflow']==mode),invalid=sum(x['cls']=='HARD INVALID' for m in rs.values() if m['request']['workflow']==mode for x in m['assessment_records'])) for mode in ['recommended','shop','trade_for']}
js('summary',totals)
js('extra-shop',extra_rows)
js('historical-studies',[{k:v for k,v in x.items() if k not in ['strategic','horizon']} for x in [read(p.name) for p in sorted(root.glob('candidate-case-*.json'))]])
js('director-cases',[{k:v for k,v in x.items() if k not in ('depth','request')} for x in fixed if x['sample']=='review-65.csv' and any(z in (x.get('give','')+' '+x.get('receive','')) for z in ('Kupp','Brown','Young','Daniels','McCord','Goff','Cousins','Higgins','Watson','Mahomes'))])

