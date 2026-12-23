import json,collections,csv,pathlib
def read(p):return json.loads(pathlib.Path('raw',p).read_text())
paths=read('candidate-summary.json')['files']
print('FILESET',len(paths),paths[:2])
by=collections.defaultdict(collections.Counter)
for p in paths:
 s=read(p);f=s['funnel'];w=s['request']['workflow'];k=s['search']
 rows=s['assessment_records']
 by[w].update([r['cls'] for r in rows])
 by[w].update(dict(evaluated=len(rows),constructed=f.get('packages_constructed',0),calls=1,empty=int(not s['count'])))
 if k=='2-club-2':
  a=read('candidate-pools2.json')
  names=read('prior2.json')['names']
  print("FUNNEL",f.keys(),str(f['stages'][:1])[:800])
  pool=a["2"]
  print("ROSTER",sorted([(i,names.get(i,[i])[0],v[1]) for i,v in pool.items() if v[1]],key=lambda r:abs(r[2]-505)))
  print("YOUNG",[(j,r['identity'][2:],r['cls']) for j,r in enumerate(rows) if r['identity'][1]==7 and '9228' in r['identity'][3]])
  print("BUYER",read('prior2.json')['teams']['2'])
  print("SELLER",read('prior2.json')['teams']['7'])
  for x in read('candidate-fixed-2.json'):
   if x.get('identity',[None])[0]==2 and x['identity'][3]==['9228']:
    print('TERMS',x['identity'],x['cls'],x['weekly'],x['depth']['partner']['lines'][:3])
print("TOTALS",dict(by))
