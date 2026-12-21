import sys
from pathlib import Path
sys.argv.append('/dev/shm/2356/out')
sys.path.insert(0,'trade')
from reference import *
x=json.load(open(base/'pool0.json'));ev=json.load(open(base/'allen.json'))['evaluation']
assets={p['id']:p for t in x['teams'].values() for p in t}; slots=[s for s in x['slots'] if s!='BN']; wk=optimize(slots,assets)
from availability import available
available(assets)
sent=['4984','7694','2029-R2-2'];recv=['7523','7547']
record={}
for team,g,h,side in [(2,sent,recv,'active'),(6,recv,sent,'partner')]:
 fit=ev['dimensions']['strategic_fit'][side]
 a={p['id'] for p in x['teams'][str(team)] if p['active']};b=a.difference(g).union(v for v in h if assets[v]['kind']=='player')
 label=lambda p: assets[p]['label']
 info={'players':[[label(p),p,assets[p]['value']] for p in g],'capacity':[len(a),len(b),x['cap']],'depth': [collections.Counter(assets[z]['role'] for z in group) for group in [a,b]],'weeks':[]}
 for k,t in enumerate(x['weeks']):
  solve=wk(k);pr,u=solve(a,True);po,v=solve(b,True)
  info['weeks'].append(dict(week=t,pre=pr,post=po,diff=round(po-pr,6),before=[label(p) for p in u],after=[label(p) for p in v],outgoing=[(label(p),assets[p]['pts'][k]) for p in u if p not in v],incoming=[(label(p),assets[p]['pts'][k]) for p in v if p not in u]))
 info['evaluator']={'effect':ev['lineup_impact'][side]['delta'],'projections':fit['production_evidence'],'reserve':fit['reserve_quality'],'periods':{k:[v['delta'],v['weeks_requested']] for k,v in fit['horizons'].items()}}
 info['sums']={k:round(sum(v['diff'] for v in info['weeks'] if v['week'] in period[1]),6) for k,period in info['evaluator']['periods'].items()}
 print(team,info['players'],info['sums'],info['evaluator']['periods'],info['weeks'][0]['incoming'],info['weeks'][0]['outgoing'])
 record[side]=info
json.dump(record,open('independent.json','w'),indent=2)
