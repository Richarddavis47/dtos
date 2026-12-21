import json,itertools,csv,collections,sys
from pathlib import Path
p=Path('/dev/shm/2356/out')
def rank(i,a,b):
 d=json.load(open(p/f'pool{i}.json')); teams=d['teams'];profile=d['profile']
 def rows(r,k='player'):
  return [t for t in teams[str(r)] if t['value']!=None and t['kind']==k and (k=='pick' or t['active'])]
 def gain(player,r):
  donor=b if r==a else a
  gains=[]
  for j,w in enumerate(profile[str(r)]['weekly'].values()):
   if player['id'] in [y['asset_id'] for y in list(profile[str(donor)]['weekly'].values())[j]['optimal']['entries']] or not w['available'] or player['pts'][j]==None:continue
   slots={'FLEX':('WR','RB','TE'),'SUPER_FLEX':('WR','RB','TE','QB'),'WRRB_FLEX':('WR','RB'),'REC_FLEX':('WR','TE')}
   opts=[y['projected_points'] for y in w['optimal']['entries'] if player['role'] in slots.get(y['slot'],[y['slot']])]
   if opts and player['pts'][j]>min(opts):gains.append(player['pts'][j]-min(opts))
  return sum(gains),len(gains)
 def starts(p,r):
  return sum(p['id'] in [y['asset_id'] for y in w['optimal']['entries']] for w in profile[str(r)]['weekly'].values())
 scores=[]
 for give,take in itertools.product(rows(a),rows(b)):
  if give['role']==take['role']:continue
  own,n=gain(take,a);buy,m=gain(give,b)
  if min(m,n)<1:continue
  picks=rows(a,'pick')
  if not picks or give['value']>=take['value']:continue
  best=min(picks,key=lambda t:(abs(t['value']+give['value']-take['value']),t['id']))
  gap=best['value']+give['value']-take['value']
  if abs(gap)>=take['value']-give['value']:continue
  scores.append([give['id'],take['id'],best['id'],gap,round(own,2),round(buy,2),n,m,starts(give,a),starts(take,b)])
 return sorted(scores,key=lambda s:(-min(s[4:6]),abs(s[3]),s[:3]))
if __name__=='__main__':
 z=rank(3,2,6);print(z[:8]);print(len(z),[(j,r) for j,r in enumerate(z) if r[0]=='5846' and r[1]=='3163'])
