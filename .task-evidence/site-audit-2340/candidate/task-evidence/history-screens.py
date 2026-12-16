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
after=BUILD_NUMBER==2340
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
rules=dict(data,roster_positions=['QB','SUPER_FLEX']+['BN']*15,scoring_settings={'pass_td_40p':1,'rush_td_40p':1,'rec_td_40p':1,'pts_allow_35p':-4,'safe':2,'rec':1,'def_st_ff':0,'fgm_0_19':3})
league=data['league']
ed.store.upsert_membership('account-a',league,'account-a',2,'account-a','active')
ed.store.activate('account-a',league['league_id'])
rend=dict(page=dtos_app.page,require_data=lambda:data,ensure_fresh=AsyncMock())
ed.app.include_router(create_front_offices_router(**rend,store=lambda:ed.store))
ed.app.include_router(create_settings_router(**rend))
import copy
from types import SimpleNamespace
from components import scenarios
from tests.test_manager_activity_integrity import waiver
from tests.test_league_gm_diagnostics import completed
from components.front_office_planning import coaching
from fastapi import Response
weekly_data=copy.deepcopy(data)
for t in data["teams"]:
 t['team_name']='The Remarkably Long Franchise Name ' + str(t['roster_id'])
data["season_transactions"]={"1":[dict(waiver("bid","complete"),roster_ids=[2],adds={"21":2},drops={})],
"3":[completed("exchange",roster_ids=[2,10],adds={"22":2,"101":10},drops={"22":10,"101":2})]}
current_moves=copy.deepcopy(data)
account=SimpleNamespace(account_id="a",membership=SimpleNamespace(league_id="100",league_name="Fixture League",roster_id=2,account_id="a"),csrf_token="test",display_name="Demo")
state=dict(last_sync="2026-11-11T11:10:00+00:00",data=dict(league=dict(league_id="100"),teams=[{}]))
panels=FastAPI()
@panels.get('/clock')
def clock():
 with patch.object(dtos_app,"current_account",return_value=account),patch.object(dtos_app,"current_league_context",return_value=None),patch.object(dtos_app.account_store,"memberships",return_value=[]),patch("src.core.team_identity.account_franchise_name",return_value="City"),patch("src.core.team_identity.membership_state",return_value=state):
  return dtos_app.page('My DTOS','<section class="card" id="my-dtos"><h2>City</h2><p>Fixture League</p></section>')
@panels.get('/plans')
def plans(count:int=0):
 ctx=dict(name="City",league="Fixture League",hidden=dict(season=2026),goal="WIN NOW",window=("closed","Future trading window"))
 return dtos_app.page('Scenario Planner',scenarios.shell(ctx,scenarios.home(ctx,[dict(sid=str(n),name="Plan "+str(n+1),has_trade=True) for n in range(count)])))
@panels.get('/track')
def track():
 body='<section class="card"><h2>Franchise History</h2>'
 if BUILD_NUMBER>=2339:
  from components.manager_seasons import season_panel
  body+=season_panel(data,2)
 return dtos_app.page('Franchise History',body+'</section>')
@panels.get('/review')
def coaching_detail(partial:int=0):
 control=copy.deepcopy(weekly_data)
 if partial:
  row = control["season_matchups"]["weeks"]["11"]["rows"][0]
  row["starters_points"][-1] = None
  row["players_points"].pop(row["starters"][-1])
 ctx=dict(rid=2,teams={t['roster_id']:t for t in control['teams']})
 return dtos_app.page('Weekly Coaching Report','<link rel="stylesheet" href="/static/css/franchise-planning.css"><div class="fp">'+coaching(control,ctx,dict(week="11"))+"</div>")
with patch.object(dtos_app,'account_store',ed.store),bridge(ed.client,TestClient(dtos_app.app)) as origin,bridge(TestClient(panels),TestClient(dtos_app.app)) as base,sync_playwright() as pw:
 browser=launch_chromium(pw,headless=True)
 for w in widths:
  page=browser.new_page(viewport=dict(width=w,height=658 if w==320 else 855),has_touch=w<500)
  page.set_default_timeout(5500)
  for name,url in [('account-clock',base+'/clock'),('scoring',origin+'/settings'),('empty-plan',base+'/plans'),('one-plan',base+'/plans?count=1'),('two-plans',base+'/plans?count=2'),('week-list',base+'/review'),('week-partial',base+'/review?partial=1'),('moves',origin+'/front-offices/planning?view=season')]+([('track',base+'/track')] if BUILD_NUMBER>=2339 else []):
   data.clear();data.update(rules if name=='scoring' else current_moves)
   response=page.goto(url)
   assert response.status==200,(name,response.status)
   page.wait_for_load_state("networkidle")
   at=None
   if name=='account-clock':
    page.locator('footer summary').first.press('Enter')
    if BUILD_NUMBER>=2339:assert '2026-11-11' in page.locator('footer').inner_text()
    at='footer'
   if name=='scoring':
    item=page.get_by_text('Passing touchdown of 40+ yards' if BUILD_NUMBER>=2339 else 'Pass Td 40P',exact=False)
    if item.count():item.last.evaluate('e=>{for(let x=e;x;x=x.parentElement)if(x.tagName==="DETAILS")x.open=true;e.scrollIntoView({block:"center"})}')
    if BUILD_NUMBER>=2339:assert '40+ yards' in page.locator('body').inner_text()
   if name.endswith('plan') or name=='two-plans':
    if BUILD_NUMBER>=2339:assert ('first plan' if name=='empty-plan' else 'Select your saved plan' if name=='one-plan' else 'Choose up to three') in page.locator('body').inner_text()
    at='.fp article:last-child' if page.locator('.fp article:last-child').count() else '.fp'
   if name.startswith('week'):
    if BUILD_NUMBER>=2339 and name=='week-partial':assert 'adds 15.00' in page.locator('body').inner_text()
    if BUILD_NUMBER>=2339 and name=='week-list':
     item=page.locator("summary").filter(has_text="outside the starting lineup").first
     item.press('Enter')
     item.evaluate('e=>e.scrollIntoView({block:"start"})')
     assert "90" in page.locator('body').inner_text()
    else:at='.fp'
   if name=='moves':page.get_by_text('Acquisitions',exact=True).first.evaluate('e=>e.scrollIntoView({block:"start"})')
   if name=='track':
    item=page.locator('summary').filter(has_text='Results from roster moves').first
    item.press('Enter')
    item.evaluate('e=>e.scrollIntoView({block:"start"})')
    assert 'Recorded packages' in page.locator('body').inner_text()
   shot(name,page,w,at)
  page.close()
 browser.close()
edtest.doCleanups()
(OUT/(phase+'-history.json')).write_text(json.dumps(dict(facts=facts,http=requests),indent=1))
