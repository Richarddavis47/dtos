"""Disposable acceptance observations, isolated runtime, no remote writes."""
import os, re, time, json, gc, subprocess, secrets, tempfile, unittest, statistics, psutil
from pathlib import Path
from itertools import permutations
from urllib.parse import urlsplit
from unittest.mock import patch
from datetime import datetime,timezone
from time import perf_counter
from collections import Counter
from contextlib import contextmanager
import httpx
out=Path(os.getenv('DTOS_PHASE5_OUTPUT','/output'))
temp=Path(tempfile.mkdtemp())
for k,n in {'CACHE':'cache.json','PROJECTION_DB':'projections.sqlite3','METADATA_DB':'metadata.sqlite3','INTELLIGENCE_CHECKPOINT':'intelligence.sqlite3','FOIS_DB':'fois.sqlite3','HISTORY_DB':'retired.sqlite3','ACCOUNT_DB':'accounts.sqlite3'}.items():os.environ['DTOS_'+k+'_FILE']=str(temp/n)
os.environ.update(DTOS_DURABLE_HISTORY_REQUIRED='0',SLEEPER_BASE_URL='http://127.0.0.1:9/v1',DTOS_FIXTURE_ROOT=str(temp),DTOS_HISTORY_STORAGE_ROOT=str(temp),DTOS_SLEEPER_SEASON_CACHE_ROOT=str(temp/'seasons'))
def save(k,v):
 (out/(k+'.json')).write_text(json.dumps(v,indent=2,default=str)+'\n')
def elapsed(fn):
 t=perf_counter();a=fn();return round((perf_counter()-t)*1000,2),a
@contextmanager
def case(cls):
 t=cls()
 try:
  t.setUp()
  yield t
 finally:
  t.doCleanups()
def accounts():
 from tests.test_accounts_v11059 import AccountFoundationTests
 t=AccountFoundationTests()
 t.setUp()
 try:
  client=t._client()
  u='phase-five';pwd=secrets.token_urlsafe(20);new=secrets.token_urlsafe(20)
  ms,r=elapsed(lambda:client.post('/account/create',data=dict(display_name='Example',username=u,password=pwd),follow_redirects=False))
  code=re.search('<code>([^<]+)</code>',r.text)[1]
  assert r.status_code==200 and code not in str(r.url)
  def login(p):
   return client.post('/account/sign-in', data=dict(username=u,password=p),follow_redirects=False)
  first,resp=elapsed(lambda:login(pwd))
  assert resp.status_code==303 and resp.headers['location']=='/account'
  old=client.cookies.get('dtos_session')
  assert t.store.context_for_session(old)
  r=client.post('/account/recover',data=dict(username=u,recovery_code=code,new_password=new))
  assert r.status_code==200 and 'Save your recovery codes' in r.text and code not in r.text
  assert not t.store.context_for_session(old)
  assert t.service.recover(u,code,pwd) is None
  warm,resp=elapsed(lambda:login(new))
  assert resp.headers['location']=='/account'
  aid=t.service.authenticate(u,new)
  token,csrf=t.service.new_session(aid)
  client.cookies.clear()
  client.cookies.set('dtos_session',token)
  assert client.post('/account/logout',data={'csrf_token':csrf},follow_redirects=False).status_code==303
  assert not t.store.context_for_session(token)
  save('account',dict(create_ms=ms,first_login_ms=first,repeat_login_ms=warm,rotated=True,revoked=True,logout=True,scope='Disposable FastAPI, no network'))
 finally:t.tearDown()
def trade():
 from tests.test_trade_package_adjustment import TradePackageAdjustmentTests,generate_trade_workflow,PICK
 with case(TradePackageAdjustmentTests) as t:
  # Exhaustive ordered assignment for three specific slots, independent of DTOS solver.
  ids=list(t.players)
  def best(pool):
   return max((round(sum(t.players[p][3] for p in combo),2),combo) for combo in permutations(pool,3)
              if t.players[combo[0]][1]=='QB' and t.players[combo[1]][1] in ('QB','WR','TE','RB') and t.players[combo[2]][1]=='RB')
  original=[ids[:4],ids[4:]]
  changed=[ids[2:6],ids[:2]+ids[6:]]
  transitions=[dict(before=best(a),after=best(b),delta=round(best(b)[0]-best(a)[0],2)) for a,b in zip(original,changed)]
  assert [r['delta'] for r in transitions]==[15.1,-20.05]
  records=[elapsed(t.evaluate) for _ in range(3)]
  r=records[0][1]
  assert r['values']['sent']==r['values']['received']==1166 and not r['generated_trade_eligible']
  assert all(round(r['lineup_impact'][key]['delta'],2)==tr['delta'] for key,tr in zip(('active','partner'),transitions))
  scans=[]
  with patch('services.trade_intelligence._trade_projection_service', return_value=t.projections):
   for strategy in ('WIN NOW','REBUILD'):
    for attempt in range(2):
     duration,s=elapsed(lambda:generate_trade_workflow(t.data,dict(workflow='trade_for',asset_id='burrow',active_roster_id=1,strategy=strategy)))
     rows=[]
     for item in s['results']:
      p=item['proposal'];v=item['evaluation']
      assert 'burrow' in p['assets_received'] and v['generated_trade_eligible']
      assert not (set(p['assets_sent'])=={'nix','young',PICK} and set(p['assets_received'])=={'burrow','skattebo'})
      rows.append(dict(sent=p['assets_sent'],received=p['assets_received'],values=v['values'],effects=[v['lineup_impact'][k]['delta'] for k in ('active','partner')]))
     scans.append(dict(strategy=strategy,attempt=attempt+1,ms=duration,full=s['search_evidence']['full_evaluations'],offers=rows))
  save('trade',dict(evaluation_ms=[a for a,b in records],exact_pick=PICK,values=r['values'],eligible=r['generated_trade_eligible'],audit=transitions,reason=r['dimensions']['counterparty_plausibility']['reason_codes'],unrestricted_generation=scans))
def planner():
 from tests.test_roster_space_planner import PrivateRosterSpaceTests,planner
 from playwright.sync_api import sync_playwright
 from tools.validation.browser_runtime import launch_chromium
 records=[]
 with case(PrivateRosterSpaceTests) as t,sync_playwright() as pw:
  d=t.data
  d['league'].update(status='in_season',season=2026)
  first=dict(year=2027,round=1,original_roster_id=2,original_team='Visitors',current_owner_id=1)
  d['teams'][0]['picks_owned']=d['pick_ledger']=[first,dict(first,year=2029)]
  browser=launch_chromium(pw,headless=True)
  try:
   for w,h in ((320,432),(375,667),(390,677),(1280,900)):
    page,req,_,_,errors=t.helper.page(browser,t.fixture,w,h)
    page.set_default_timeout(10000)
    path=t.helper.origin+planner.PATH
    dt,_=elapsed(lambda:page.goto(path))
    again,_=elapsed(lambda:page.reload())
    assert '2027 draft' in page.locator('body').inner_text()
    sel=page.get_by_label('Move or selection')
    assert sel.locator('option[value="pick:2029-R1-2"]').count()==0
    assert page.locator('select[name=give]').first.locator('option[value="2029-R1-2"]').count()==1
    sel.select_option('pick:2027-R1-2')
    page.locator('.space-form').first.scroll_into_view_if_needed()
    page.screenshot(path=str(out/f'menu-{w}.png'))
    start=perf_counter()
    page.get_by_role('button',name='Preview move').press('Enter')
    panel=page.locator('#roster-preview')
    panel.wait_for()
    update=round((perf_counter()-start)*1000,2)
    assert '1 draft arrival' in panel.inner_text()
    panel.scroll_into_view_if_needed()
    page.screenshot(path=str(out/f'arrival-{w}.png'))
    assert sel.locator('option[value="pick:2027-R1-2"]').count()==0
    sel.select_option('drop:b')
    page.get_by_role('button',name='Preview move').click()
    panel.get_by_text('Removed Long Fixture Quarterback Surname',exact=False).wait_for()
    print(page.url,panel.inner_text(),flush=True)
    assert '1 draft arrival' in panel.inner_text()
    assert sel.locator('option[value="drop:b"]').count()==0
    page.get_by_role('link',name='Undo last move').click()
    assert 'Removed Long Fixture' not in panel.inner_text()
    page.get_by_role('link',name='Reset preview').click()
    assert not panel.count()
    page.go_back(wait_until='domcontentloaded')
    assert '1 draft arrival' in panel.inner_text()
    width=page.evaluate('document.documentElement.scrollWidth')
    assert width<=w and not errors and not [r for r in req if r[0]=='POST']
    records.append(dict(width=w,height=h,actual_width=width,first_ms=dt,repeat_ms=again,preview_ms=update,posts=0))
    page.close()
  finally:browser.close()
 save('planner-browser',records)
def navigation():
 from tests.test_customer_experience_journeys import CustomerExperienceJourneyTests
 from playwright.sync_api import BrowserContext
 from tests.test_trade_shortlist import TradeShortlistTests
 records=[];requests=[]; samples=[]
 original=BrowserContext.new_page
 def new(ctx,*a,**kw):
  page=original(ctx,*a,**kw)
  def note(request):
   url=urlsplit(request.url)
   if request.resource_type not in ('document','fetch','xhr'):return
   path=re.sub('/api/trade-shortlist/.*','/api/trade-shortlist/[offer]',url.path)
   requests.append(dict(path=path,method=request.method,ms=round(request.timing['responseEnd'],2)))
  page.on('requestfinished',note)
  return page
 class Acceptance(CustomerExperienceJourneyTests):
  viewports=({'width':375,'height':667},)
  def audit_page(self,page,path,viewport):
   super().audit_page(page,path,viewport)
   text=page.get_by_role('main').inner_text()
   rows=[l.strip()[:135] for l in text.splitlines() if re.search(r'\b(?:unknown|unavailable|pending|missing|n/a|null|undefined|beta|pre-?release)\b',l,re.I)]
   collapsed=page.locator('main details').evaluate_all("""els=>els.map(d=>{const c=d.cloneNode(true);c.querySelectorAll('details,script,style').forEach(x=>x.remove());return c.textContent.replace(/\\s+/g,' ').trim()})""")
   hits=[re.sub(r'[A-Za-z0-9_-]{28,}', '[redacted]', v[:190]) for v in collapsed if re.search(r'\b(?:unknown|unavailable|pending|missing|n/a|null|undefined|beta|pre-?release)\b',v,re.I)]
   info=page.evaluate("""()=>{let n=performance.getEntriesByType('navigation')[0];return [n.domContentLoadedEventEnd,n.responseEnd,document.documentElement.scrollWidth]}""")
   records.append(dict(path=path,dom_ms=round(info[0],2),response_ms=round(info[1],2),width=info[2],markers=rows,detail_count=len(collapsed),detail_context=hits))
   samples.append(psutil.Process().memory_info().rss)
 cycles=[]
 rss=lambda:psutil.Process().memory_info().rss
 memory=lambda:int(Path('/sys/fs/cgroup/memory.current').read_text())
 for n in range(6):
  before=rss()
  i=len(samples)
  with patch.object(BrowserContext,'new_page',new):
   r=unittest.TextTestRunner(verbosity=2).run(Acceptance('test_authenticated_product_navigation_and_league_switching'))
   assert r.wasSuccessful() and not r.skipped
  assert len(samples)-i==72
  after=rss()
  collected=gc.collect()
  cycles.append(dict(cycle=n+1,entries=len(samples)-i,before=before,first=samples[i],last=samples[-1],peak_sample=max(samples[i:]),after_teardown=after,after_collection=rss(),objects_collected=collected,cgroup=memory(),children=len(psutil.Process().children(recursive=True))))
  save('cycles',cycles)
  if n==0: initial=(records.copy(),requests.copy(),samples.copy())
 with patch.object(BrowserContext,'new_page',new):
  r=unittest.TextTestRunner(verbosity=2).run(TradeShortlistTests('test_save_reopen_and_remove_across_sessions'))
  assert r.wasSuccessful() and not r.skipped
 save('all-cycles',dict(process_rss=samples,route_times=[(x['path'],x['dom_ms']) for x in records]))
 records,requests,samples=initial
 save('navigation',dict(route_samples=records,requests=requests,process_rss=samples))
if __name__=='__main__':
 import sys
 for name in sys.argv[1:]:
  globals()[name]()
  gc.collect()
  print('PASS',name,flush=True)
 save('resource',dict(cgroup=Path('/sys/fs/cgroup/memory.max').read_text().strip(),peak=Path('/sys/fs/cgroup/memory.peak').read_text().strip(),candidate=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()))
