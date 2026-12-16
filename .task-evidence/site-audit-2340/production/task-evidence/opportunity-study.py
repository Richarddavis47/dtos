"""Exact-tree local tests with invented rosters. No network or owner records."""
from collections import Counter
from copy import deepcopy
import datetime as dt
import json, pathlib, os, gc, resource, statistics, time, sqlite3
from tests import test_market_opportunities as tests, test_franchise_value as portfolios
from tests import test_sleeper_actual_results as scores
from services.player_opportunities import board,assess
from components.player_opportunities import render
from src.core.accounts import player_watch
from src.core.accounts.store import AccountStore
from src.core.valuation.normalization import prepare_market_normalization
from app_metadata import BUILD_NUMBER
root=pathlib.Path('/evidence/task-evidence')
def read(name):
    return int(pathlib.Path('/sys/fs/cgroup/memory.'+name).read_text())
def rss():
    return int(pathlib.Path('/proc/self/statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE')
s=dict(source=json.loads((root.parent/'source.json').read_text()),memory_limit=read("max"),rss_start=rss(),network=False,synthetic=True)
assert s['memory_limit']==2147483648 and s['source']['build']==BUILD_NUMBER
s['cases']=[]
def measure(n,best):
    data=portfolios.fixture(n,best)
    league=data['league']
    tag=f'disposable-{n}-{int(best)}'
    league['league_id']=tag
    sample=scores.actual_data(league_id=tag,scores=[0,-2,10,12,11,13,14,15],player='1',scoring=league['scoring_settings'])
    scores.publish(sample)
    data.update({k:sample[k] for k in ['canonical_player_production','season_matchups']})
    league['settings'].update(leg=9,last_scored_leg=8)
    data['week']=9
    stamp=dt.datetime.now(dt.timezone.utc).isoformat()
    quoted={}
    actual=data['canonical_player_production']['sleeper_actuals']['players']
    for t in data['teams']:
        t['players']=[]
        for j in range(30):
            pid=str(t['roster_id']*100+j)
            pos=league['roster_positions'][j%len(league['roster_positions'])]
            if pos in ('BN','FLEX','SUPER_FLEX'):pos='WR'
            player=dict(id=pid,player_id=pid,name='Example '+pid,full_name='Example '+pid,position=pos,team='SEA',status='Active',roster_slot='IR' if j==29 else 'Bench')
            t['players'].append(player)
            data['players'][pid]=player
            actual[pid]=deepcopy(actual['1'])
            if j!=2:
                quoted[pid]=dict(value=(j%10)*1100,format='dynasty_2qb',confidence=85,retrieved_at=stamp,updated_at=stamp)
    data['market_data']=dict(generation=tag,providers={'FantasyCalc':quoted})
    prepare_market_normalization(data['market_data'])
    ms=[]
    sizes=[]
    for repeat in range(9):
        begin=time.perf_counter()
        rows,ctx=board(data,1,'WIN NOW',None)
        q=({},dict(owner='mine'),dict(sort='fall',position='QB'))[repeat%3]
        html=render(rows,ctx,q,{})
        ms.append(round((time.perf_counter()-begin)*1000,3))
        sizes.append(len(html.encode()))
    assert len(rows)==30*n and sum(r['price'] is None for r in rows)==n
    assert all(r['production']['recent']==14 for r in rows)
    assert not any(r['signal'] for r in rows)
    # No later quote, just a new generation with pricing removed.
    pid='100'
    before=next(r for r in rows if r['pid']==pid)
    assert before['price'] is not None
    quoted=data['market_data']['providers']['FantasyCalc']
    del quoted[pid]
    data['market_data']['generation']+='2'
    changed,ctx=board(data,1,'WIN NOW',None,player=pid)
    assert changed[0]['price'] is None and not changed[0]['shift']
    data['teams'][1]['players'].append(data['teams'][0]['players'].pop(0))
    changed,ctx=board(data,1,'WIN NOW',None,watch=[pid],watched_only=True)
    assert changed[0]['ownership']['state']=='OWNED_BY_OTHER'
    return dict(league=tag,best_ball=best,rosters=n,roster_size=30,priced=29*n,missing=n,rows=len(rows),first_ms=ms[0],repeat_ms=ms[1:],warm_median_ms=round(statistics.median(ms[1:]),3),max_body_bytes=max(sizes),replacement_comparisons='No projection profile',updated_owner_verified=True,removed_quote_verified=True,rss=rss())
for n,best in [(10,False),(12,False),(10,True)]:
    s['cases'].append(measure(n,best))
    gc.collect()
    s['cases'][-1]['rss_after_gc']=rss()
s['controls']=[]
for label,inputs,goal,expected in [
    ('same veteran, starting gain',{},'WIN NOW','Buy Low'),('same veteran, rebuild',{},'REBUILD','Monitor'),
    ('costly QB',dict(mine=True,loss=11,depth=0),'WIN NOW','Core Asset'),
    ('decline plus role loss',dict(role=dict(metrics={'targets':[8,4]})),'WIN NOW','Monitor'),
    ('surplus',dict(mine=True,change=0),'WIN NOW','Trade Candidate'),
    ('essential despite rising price',dict(mine=True,loss=9,change=75,scores=(12,12,14,10,9,10)),'WIN NOW','Hold'),
    ('redundant',dict(mine=True,loss=0,change=75,scores=(12,12,14,10,9,10)),'REBUILD','Sell High')]:
    row=assess(tests.example(**inputs),goal)
    assert row['action']==expected
    s['controls'].append(dict(case=label,goal=goal,row=row))
s['historical_calibration']=dict(real_pairs_with_verified_point_in_time_lineup_and_goal=0,reason='No authorized historical joint sample accessible. The controls exercise rules only.')
journey=tests.AccountJourneys()
try:
    _,f=journey.fixture(False)
    editor=f.editor
    db=editor.store
    account=db.context_for_session(editor.tokens['account-a'][0])
    ctx=dict(league='league-1',rid=1,goal='WIN NOW',season='2026',scoring='fixture')
    start=time.perf_counter()
    for i in range(80):
        row=assess(tests.example(),'WIN NOW')
        row["pid"]=str(i)
        player_watch.change(db,account,str(i),'add','Monitor',row,ctx)
    elapsed=(time.perf_counter()-start)*1000
    with sqlite3.connect(db.path) as con:
        count,total,largest=con.execute("SELECT count(*),sum(length(CAST(document_json AS BLOB))),max(length(CAST(document_json AS BLOB))) FROM account_player_watch").fetchone()
    assert count==80
    db2=AccountStore(db.path)
    assert len(player_watch.read(db2,account))==80
    try:
        row['pid']='80'
        player_watch.change(db2,account,'80','add','Monitor',row,ctx)
    except OverflowError: pass
    else: raise AssertionError('watch cap')
    s['watch']=dict(rows=count,document_bytes=total,max_document_bytes=largest,scope='One league. Synthetic. Does not include SQLite overhead.',write_80_ms=round(elapsed,2),reopened=True,cap_enforced=True)
finally:journey.doCleanups()
s['process_peak_rss']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
s['cgroup_peak']=read('peak')
s['events']=pathlib.Path('/sys/fs/cgroup/memory.events').read_text()
(root/'opportunity-study.json').write_text(json.dumps(s,indent=2)+'\n')
print('independent opportunity controls complete')
