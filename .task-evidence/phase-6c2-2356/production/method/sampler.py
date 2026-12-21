from trial import *
from alternate import rank as alt
for i in range(4):
 d=json.load(open(p/f'pool{i}.json')); active=int(next(r['club'] for r in csv.DictReader(open('trade/funnel.csv')) if r['search']==str(i)+'-main-8'))
 other=next(json.loads(z)['a'] for z in open(f'trade/ref{i}.jsonl') if json.loads(z)['holdout'])
 tab={x['id']:x for t in d['teams'].values() for x in t}
 sample={}
 for a in (active,other):
  for b in map(int,d['teams']):
   if a==b:continue
   for k,function in [('bench',alt),('frequency',rank)]:
    chosen=[]
    for g,h,c,diff,u,v,y,z,s,t in function(i,a,b):
     if k=='frequency' and (y<=s or z<=t):continue
     if 20*abs(diff)>max(tab[h]['value'],tab[h]['value']+diff):continue
     import hashlib
     key=hashlib.sha256(str((i,a,b,sorted([g,c]),[h])).encode()).hexdigest()[:12]
     q=sample.setdefault(key,dict(key=key,a=a,b=b,i=i,names=[[tab[x]['label'] for x in (g,c)],[tab[h]['label']]],give=[g,c],take=[h],holdout=a==other,families=[]));q['families'].append(k+str(len(chosen)));chosen.append(key)
     if len(chosen)==2:break
 with open(f'trade/probe{i}.jsonl','w') as f:
  for row in sample.values():print(json.dumps(row),file=f)
