from pathlib import Path
from collections import Counter,defaultdict
import csv,json,hashlib,statistics
csv.field_size_limit(12*1024**2)
out=Path("results")
def read(name,folder='b'):
    with open(Path(folder)/(name+'.csv'),encoding='utf8') as f:return list(csv.DictReader(f))
def save(name,rows):
    with open(out/(name+'.csv'),'w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)
def blob(name):
    raw=Path(name).read_bytes()
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+bytes([0])+raw).hexdigest()
assert blob('b/all-visible.csv')=='10b2e156433237df4de538675be26fd90b558ce6'
rv=read('all-visible')
notes=Path('case-notes').read_text().strip().splitlines()
hist=read('review-65','p')
by_card={r['card']:r for r in hist}
for n,(r,line) in enumerate(zip(rv,notes,strict=True),1):
    opinion,reason=line.split('|',1)
    prior=[t for t in hist if t['id']==r['id'] and t['search']==r['key']]
    r.update(review_no=n,earlier_card=' '.join(t['card'] for t in prior),interpretation=opinion,management_reason=reason)
save("visible-review",rv)
old=read("reviewed-recheck")
for r in old:
    t=by_card[r['key']]
    assert t['id']==r['id']
    r.update(phase6f_opinion=t['phase_6f_judgment'],earlier_reason=t['independent_review_only'],same_search=t['search'],
        visible_on_repeat=any(v['position_after'] and v['key']==t['search'] and v['id']==r['id'] for v in rv))
    if r['key']=='54':r['follow_up']=notes[56]
    elif r['key']=='41':r['follow_up']=notes[41]
    else:r['follow_up']='Unchanged on the matched calculation. Recheck current prices, roles and any changed depth before acting.'
    del r["depth"],r["request"]
save("historical-65-recheck",old)
case_key={t["id"]:t for t in read("cases-14","p")}
cases=read("cases")
for r in cases:
    t=case_key[r['key']]
    r.update(original_weekly=t['weekly_6d'],original_partner=t['partner_weekly_6d'],prior_assessment=t['status_6f'],review=t['review_only'])
    del r['depth']
save("reference-14",cases)
audit=read('decisions')
by_q=defaultdict(list)
for r in audit:by_q[r['build'],r['key']].append(r)
overall={}
keys=['id','seller','buyer','send','take','values','effects','weekly','playoff','reserve','price']
compact=[]
for q in read('searches-102'):
    key=q['key']
    x,y=[by_q[b,key] for b in ('2359','2360')]
    for prefix,rows in [('before',x),('after',y)]:
        assert len(rows)==int(q[prefix+'_evaluated'])
        q.update({prefix+'_'+t:sum(r['cls']==v for r in rows) for t,v in [('hard','HARD INVALID'),('partner','COUNTERPARTY LIMITED'),('missing','MISSING REQUIRED EVIDENCE'),('strategy','STRATEGICALLY POOR'),('credible','CREDIBLE RECOMMENDATION'),('optional','OPTIONAL / LOWER-RANKED TRADE'),('goal_required','ANALYSIS GOAL REQUIRED')]})
        del q[prefix+'_funnel'],q[prefix+'_quiet']
    q.update(identical_packages_and_arithmetic=all(all(i[t]==j[t] for t in keys) for i,j in zip(x,y,strict=True)),
        partner_changes=sum(i['partner']!=j['partner'] for i,j in zip(x,y)), changed_classes=sum(i['cls']!=j['cls'] for i,j in zip(x,y)),
        changed_orders=q['before_order']!=q['after_order'])
    compact.append(q)
save('all-searches',compact)
save('win-now-54',[q for q in compact if q['goal']=='WIN NOW' and q['scope'] in ('main','holdout')])
save('win-now-controls',[q for q in compact if q['goal']=='WIN NOW' and q['scope'] not in ('main','holdout')])
for scope in ('main','holdout','goal','repeat'):
    save(scope,[q for q in compact if q['scope']==scope])
overall.update(equal=sum(t['identical_packages_and_arithmetic'] for t in compact),partners=sum(t['partner_changes'] for t in compact),
    order_changes=sum(t['changed_orders'] for t in compact),class_changes=sum(t['changed_classes'] for t in compact), recovered=sum(t['visible_on_repeat'] for t in old))
for version,z in [('before','2359'),('after','2360')]:
    vis=[r for r in rv if r['position_'+version]]
    offers=[r for r in vis if r['goal']=='REBUILD']
    losses=[-json.loads(r['weekly'])[0] for r in offers if json.loads(r['weekly'])[0]<0]
    e=[r for r in read('exploratory') if r['build']==version]
    filt=[r for r in audit if r['build']==z and r['goal']=='WIN NOW' and r['scope'] in ('holdout','main')]
    originals=[r for r in audit if r['build']==z and r['goal']=='WIN NOW' and r['scope']=='main']
    cold=[round(float(next(q[version+'_elapsed'] for q in compact if q['key'].startswith(str(i)+'-main-'))),3) for i in range(4)]
    overall[version]=dict(judgment=Counter(t['interpretation'] for t in vis),unique=len({t['id'] for t in vis}),
        rebuild=len(offers),sacrifice=len(losses),median_loss=statistics.median(losses),win_now_54=Counter(r['cls'] for r in filt),
        original_win=Counter(r['cls'] for r in originals),exploratory=Counter(r['cls'] for r in e),first_in_league=cold,
        visible_by_goal=Counter(t['goal'] for t in vis),fixed=Counter(t['class_'+version] for t in read('independent-recheck')),
        card=Counter(t['class_'+version] for t in old),new_packages=Counter(t['class_'+version] for t in read('independent')))
print('DETAIL',overall)
(out/'findings.json').write_text(json.dumps(overall,indent=2)+'\n')

