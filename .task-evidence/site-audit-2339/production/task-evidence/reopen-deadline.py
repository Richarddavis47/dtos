"""Disposable scenario and rank observations through the authenticated test HTTP app."""
import gc,os,time,json,statistics,resource,threading
from pathlib import Path
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from contextlib import closing
from app_metadata import BUILD_NUMBER
from playwright.sync_api import sync_playwright
from tools.validation.browser_runtime import launch_chromium
from tests import test_franchise_value as portfolio
from tests import test_market_opportunities as market
from tests import test_pick_watch_and_roster_market as picks
from services import franchise_value as fv
from services import value_archive
from src.core.history_context.metadata import MinimalMetadataStore
from tempfile import TemporaryDirectory
import dtos_app
root=Path('/evidence/task-evidence')
probe=BUILD_NUMBER==2339
phase='closed-reopened'
source=json.loads((root.parent/'source.json').read_text())
assert BUILD_NUMBER in (2338,2339)
def memory():
 return dict(peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,rss=int(Path('/proc/self/statm').read_text().split()[1])*os.sysconf("SC_PAGE_SIZE"))
out=dict(build=BUILD_NUMBER,source=source['candidate' if probe else 'baseline'],is_disposable=True,engine='Chromium',layout=[],profiles=[],start=memory())
assert int(Path('/sys/fs/cgroup/memory.max').read_text())==2147483648
path='/front-offices/scenarios'
with sync_playwright() as pw,TemporaryDirectory() as tmp:
 browser=launch_chromium(pw,headless=True)
 try:
  for n in (10,12):
   h=market.AccountJourneys()
   try:
    _,f=h.fixture(n==10)
    ed=f.editor
    client=ed.client
    d=ed.data
    d.update(portfolio.fixture(n))
    d['league']['name']='Superflex fixture' if n==10 else 'One QB fixture'
    d['teams'][0]['team_name']='First franchise with a very long display name'
    d['teams'][0]['players'][0]['name']='First passer'
    d['teams'][1]['players'][0]['name']='Second passer'
    d['teams'][2]['players'][0]['name']='Third passer'
    d['league']['settings']['reserve_slots']=1
    d['league']['settings']['taxi_slots']=1
    d['league'].update(status='post_season', sport='nfl')
    d['league']['settings'].update(trade_deadline=13, last_scored_leg=13, playoff_week_start=14, trade_review_days=0, disable_trades=0)
    d['week']=14
    initial=deepcopy(d['teams'])
    snap=portfolio.capture(d,prices={'1a':100,'2a':300,'3a':200})
    db=MinimalMetadataStore(Path(tmp)/f'{n}.sqlite')
    value_archive.record(snap,db)
    d["value_observed_at"]=snap["at"]
    with patch.object(value_archive,'storage',return_value=db), patch.object(fv,'snapshot',side_effect=lambda *_:deepcopy(snap)):
     routes=[('rank','/front-offices/planning?view=dynasty&league=league-1')]
     if BUILD_NUMBER>=2338:
      entry=dict(teams=n,times={},memory=memory())
      def get(url,kind='open'):
       begin=time.perf_counter()
       r=client.get(url)
       entry['times'].setdefault(kind,[]).append(round((time.perf_counter()-begin)*1000,2))
       assert r.status_code==200,(r.status_code,r.text[-150:])
       return market.Form(r.text).fields
      def post(fields,op,**kw):
       begin=time.perf_counter()
       r=client.post(path,data=dict(fields,op=op,**kw),follow_redirects=False)
       entry['times'].setdefault(op,[]).append(round((time.perf_counter()-begin)*1000,2))
       assert r.status_code==303,(r.status_code,r.text[-440:])
       return r.headers['location']
      urls=[]
      for i in range(3):
       u=post(get(path,'list'),'create',name=['Push','Reload','Stand pat'][i],goal=['WIN NOW','RETOOL','BALANCED'][i])
       urls.append(u)
       for j in range(2-i):
        post(get(u+'&kind=trade&other='+str(j+2),'editor'),'move',index=str(j),kind='trade',other=str(j+2),give=f'player:{1+j}a',get=f'player:{2+j}a')
      compare=path+'?'+'&'.join(f'plan{i}='+u.split('sid=')[1] for i,u in enumerate(urls))
      for _ in range(8):
       get(urls[0])
       get(compare,'comparison')
      assert 'Third passer' in client.get(urls[0]).text
      with closing(ed.store.connect()) as conn:
       entry['stored_bytes']=[tuple(row) for row in conn.execute("select length(cast(document as blob)),coalesce(length(cast(previous as blob)),0) from account_scenarios order by name")]
      fields=get(urls[0])
      with ThreadPoolExecutor(max_workers=2) as pool:
       statuses=sorted(pool.map(lambda i:client.post(path,data=dict(fields,op='rename',name='Push '+str(i),goal='WIN NOW'),follow_redirects=False).status_code,[1,2]))
      assert statuses==[303,409],statuses
      entry['concurrent_revisions']=statuses
      with patch.dict(d['league'],league_id='other'):
       assert client.get(urls[0]).status_code==403
      ed.use_account('account-b')
      assert client.get(urls[0]).status_code==403
      ed.use_account('account-a')
      get(urls[0],'restore')
      entry['after']=memory()
      entry['median_ms']={k:statistics.median(v) for k,v in entry['times'].items()}
      out['profiles'].append(entry)
      routes.extend([('create',path),('connected',urls[0]),('options',urls[0]+'&kind=trade&other=2'),('choices',compare)])
     for width in ([320,390,430,820,1280] if n==10 else [320,390]):
      pg=browser.new_page(viewport=dict(width=width,height=480 if width==320 else 840),has_touch=width<500)
      def bridge(route):
       url=route.request.url
       if url.startswith('http://fixture/static/'):
        r=client.get(url.split("fixture")[1])
        assert r.status_code==200,(url,r.status_code)
        return route.fulfill(status=200,body=r.content,content_type=r.headers['content-type'])
       return picks.WatchlistTests.bridge(route,client)
      pg.route("**/*",bridge)
      for key,url in routes:
       assert pg.goto('http://fixture'+url).status==200
       assert pg.evaluate('document.documentElement.scrollWidth')<=width
       target='.fv article' if key=='rank' else '.sp .fp-card, .sp form'
       if key=='rank':
        assert ('Rank movement will appear') in pg.locator('body').inner_text()
       if key=='choices':
        assert pg.locator('.sp-compare section').count()==4
        cards=pg.locator('.sp-compare section')
        assert all('Future window only' in cards.nth(i).inner_text() for i in [1,2])
        assert all('Future window only' not in cards.nth(i).inner_text() for i in [0,3])
        cards.nth(1).evaluate('el=>el.scrollIntoView({block:"start"})')
        pg.screenshot(path=str(root/f'{phase}-timing-{n}-{width}.png'))
       if key in ['create','connected','choices']:
        assert 'trade deadline has passed' in pg.locator('body').inner_text()
       node=pg.locator(target).first
       rect=node.bounding_box()
       out['layout'].append(dict(view=key,width=width,teams=n,top=rect['y'],height=rect['height'],overflow=pg.evaluate('document.documentElement.scrollWidth-innerWidth')))
       pg.screenshot(path=str(root/f'{phase}-{key}-{n}-{width}.png'),full_page=True)
      pg.close()
     assert d['teams']==initial
   finally:h.doCleanups()
   gc.collect()
 finally:browser.close()
out['cleanup']=memory()
out['peak']=int(Path('/sys/fs/cgroup/memory.peak').read_text())
out['events']=dict(line.split() for line in Path('/sys/fs/cgroup/memory.events').read_text().splitlines())
assert out['events']['oom_kill']=='0' and out['events']['oom']=='0'
(root/f'{phase}-scenarios.json').write_text(json.dumps(out,indent=2)+'\n')
