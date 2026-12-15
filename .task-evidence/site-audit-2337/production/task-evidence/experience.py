"""Additional normal source-fixture screens omitted by broad product navigation.

No owner accounts/providers; all clients use existing disposable fixture inputs.
"""
from pathlib import Path
import datetime,json,os,sys,tempfile,subprocess,threading,unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from contextlib import contextmanager
from unittest.mock import AsyncMock,patch
FIX=Path(tempfile.mkdtemp(prefix='customer-extra-fixture-'))
for k,n in {'CACHE':'cache.json','PROJECTION_DB':'projections.sqlite3','METADATA_DB':'metadata.sqlite3','INTELLIGENCE_CHECKPOINT':'intelligence.sqlite3','FOIS_DB':'fois.sqlite3','HISTORY_DB':'history.sqlite3','ACCOUNT_DB':'accounts.sqlite3'}.items():os.environ['DTOS_'+k+'_FILE']=str(FIX/n)
os.environ.update(DTOS_DURABLE_HISTORY_REQUIRED='0',SLEEPER_BASE_URL='http://127.0.0.1:9/v1',DTOS_FIXTURE_ROOT=str(FIX),DTOS_HISTORY_STORAGE_ROOT=str(FIX),DTOS_SLEEPER_SEASON_CACHE_ROOT=str(FIX/'seasons'))
sys.path.insert(0,'/app')
from fastapi import FastAPI
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
from tools.validation.browser_runtime import launch_chromium
from tests import test_contextual_back as back
from tests import test_history_followthrough as history
from tests import test_public_welcome_browser as welcome
from tests import test_batch6_matchup_season as weekly
from routes.weekly_report import create_weekly_report_router
import dtos_app
@contextmanager
def bridge(client,static):
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def do_GET(self):
   response=client.get(self.path,follow_redirects=False)
   if response.status_code==404 and self.path.startswith('/static/'):response=static.get(self.path)
   requests.append(dict(method='GET',path=self.path,status=response.status_code));self.send_response(response.status_code)
   for k,v in response.headers.items():
    if k.lower() in {'content-type','location','cache-control'}:self.send_header(k,v)
   self.send_header('Content-Length',str(len(response.content)));self.end_headers()
   try:self.wfile.write(response.content)
   except (BrokenPipeError,ConnectionResetError):pass
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.daemon_threads=True;thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 try:yield 'http://127.0.0.1:'+str(server.server_port)
 finally:server.shutdown();server.server_close();thread.join(3);assert not thread.is_alive()
from tests import test_front_office_completion as week,test_trade_calculator_browser as trade,test_franchise_value as fv
from routes.front_offices import create_front_offices_router
from routes.settings import create_settings_router
from app_metadata import BUILD_NUMBER
from components import franchise_value
requests=[]; OUT=Path('/evidence/task-evidence')
after=BUILD_NUMBER==2337
phase='after' if after else 'before'
facts=[]
def shot(name,page,w,selector=None):
 if selector:page.locator(selector).first.evaluate('e=>e.scrollIntoView({block:"start"})')
 page.wait_for_timeout(180)
 delta=page.evaluate('document.documentElement.scrollWidth-innerWidth')
 print('width',w,name,delta,flush=True)
 facts.append(dict(name=name,width=w,overflow=delta,text=page.locator('body').inner_text()[:12000]))
 page.screenshot(path=str(OUT/f'{phase}-{name}-{w}.png'),full_page=False)
 assert not after or delta<=0
widths=(320,390,430,1280)
edtest=week.historical.RoadmapMatchupEvidenceTests()
ed=edtest.editor()
data,rows=week.sample(ed.temp.name)
with patch('services.global_evidence._current_schedule',{}):week.capture_week(data,week.historical.PROJECTION_CLOCK)
data=week.finish(data,rows)
rules=dict(data,roster_positions=['QB','SUPER_FLEX']+['BN']*15,scoring_settings={'rec':1,'def_st_ff':0,'fgm_0_19':3})
league=data['league']
ed.store.upsert_membership('account-a',league,'account-a',2,'account-a','active')
ed.store.activate('account-a',league['league_id'])
rend=dict(page=dtos_app.page,require_data=lambda:data,ensure_fresh=AsyncMock())
ed.app.include_router(create_front_offices_router(**rend,store=lambda:ed.store))
ed.app.include_router(create_settings_router(**rend))
portfolio=fv.fixture()
portfolio['league'].update(league_id=league['league_id'])
weekly_data=dict(data)
a=fv.capture(portfolio)
portfolio['teams'][0]['players'][1]=dict(id='new',position='WR')
b=fv.capture(portfolio,2,{'1a':90,'new':80})
with patch.object(dtos_app,'account_store',ed.store),patch.object(franchise_value,'current',return_value=[a,b]),patch.object(franchise_value,'recorded_moves',return_value=([dict(fv.transfer('trade',['new'],['1b']),tid='sample')],set())),bridge(ed.client,TestClient(dtos_app.app)) as origin,sync_playwright() as pw:
 browser=launch_chromium(pw,headless=True)
 for w in widths:
  page=browser.new_page(viewport=dict(width=w,height=660 if w==320 else 860),has_touch=w<500)
  for path,name in [('/settings','rules'),('/front-offices/planning?view=season','results'),('/front-offices/planning?view=value&team=1','attribution')]:
   data.clear();data.update(portfolio if name=="attribution" else rules if name=="rules" else weekly_data)
   r=page.goto(origin+path)
   assert r.status==200,(r.status,path)
   page.wait_for_load_state('networkidle')
   anchor='Lineup and roster spots' if name=='rules' else ('What changed?' if name=='attribution' else None)
   if anchor:page.get_by_text(anchor,exact=True).first.evaluate('e=>e.scrollIntoView({block:"start"})',timeout=3000)
   shot(name,page,w)
   if after and name=='results':
    page.get_by_role('link',name='Weekly Coaching Report',exact=True).first.click(timeout=3500)
    page.wait_for_url("**/front-offices/planning?view=coaching",timeout=10000)
    page.get_by_text("Hindsight only",exact=True).wait_for(timeout=10000)
    assert "Hindsight only" in page.locator("body").inner_text(), page.locator("body").inner_text()[:1000]
    page.get_by_text('Starting points by slot',exact=True).press('Enter')
    shot('coaching',page,w,'[data-franchise-planning]')
    page.go_back()
    page.wait_for_url("**/front-offices/planning?view=season",timeout=10000)
    assert 'view=season' in page.url
  page.close()
 browser.close()
edtest.doCleanups()
for w in widths:
 app=welcome.PublicWelcomeBrowserTests();app.setUp()
 with app.browser(w,810,touch=w<500) as page:
  page.goto(app.origin+'/welcome')
  for name in ('trade','values','team'):
   page.locator(f'.pw-demo-nav a[href$="-{name}"]').first.click()
   page.wait_for_timeout(150)
   if after:assert page.locator('#demo-'+name).evaluate('e=>e.open')
   shot('demo-'+name,page,w)
 app.doCleanups()
 calc=trade.CalculatorBrowserTests();calc.setUp()
 d=calc.data
 d['teams'][0]['assets'][0]['trade_value']=837;d['teams'][1]['assets'][0]['trade_value']=747
 d['personalization']=dict(mode='custom',available=True,revision=1,values={'player:a':870,'player:x':636},method_label='Absolute Slot',method='absolute_slot')
 with calc.fixture.page(w,workspace=d) as (page,requests_seen):
  calc.fixture.ready(page,'/trades/calculator?front_office=1')
  shot('empty',page,w,'#trade-balance')
  if after:assert 'Add players or picks' in page.locator('#trade-balance').inner_text()
  page.select_option('#trade-partner','2')
  page.locator('#trade-sent-board button[data-asset-id="player:a"]').click()
  if page.locator('[data-side=received]').is_visible():page.click('[data-side=received]')
  page.locator('#trade-received-board button[data-asset-id="player:x"]').click()
  shot('prices',page,w,'#trade-balance')
  assert "−234" in page.locator("#trade-balance").inner_text()
  page.locator(".tw-neutral-values summary").first.press("Enter",timeout=3000)
  assert "−90" in page.locator("#trade-balance").inner_text()
  shot("neutral",page,w,"#trade-balance")
  print(page.locator('#trade-balance').inner_text()[:440])
  assert not requests_seen
 calc.doCleanups()
(OUT/(phase+'-experience.json')).write_text(json.dumps(dict(facts=facts,http=requests),indent=1))
