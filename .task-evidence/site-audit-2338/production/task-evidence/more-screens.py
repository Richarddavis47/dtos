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
after=BUILD_NUMBER==2338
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
from routes.valuation import _calibration_freshness,_valuation_evidence
from components.commissioner import since_last_visit,COMMISSIONER_DESK_CSS
from services.commissioner import _briefing
from tests.test_current_production_coverage import ProductionViewFixture
from html import escape
from datetime import datetime,timezone
case=unittest.TestCase()
fixture=ProductionViewFixture(case,page=dtos_app.page)
event=dict(created_ms=1788000000000,type='free_agent',type_label='Free agent',add_count=1,drop_count=1,
           assets=[dict(label='Sample running back'),dict(label='Sample receiver')],teams=[dict(roster_id=2,team_name='East')])
with patch('services.commissioner._completed_transactions',return_value=[dict(event,id=kind,type=kind,type_label=kind.title().replace("_"," ")) for kind in ("free_agent","waiver","trade")]):
 briefing=_briefing({},datetime.fromtimestamp(1787000000,timezone.utc))
panels=FastAPI()
@panels.get('/review')
def review():
 return dtos_app.page("Commissioner Desk",COMMISSIONER_DESK_CSS+since_last_visit(dict(briefing=briefing)),commissioner_chrome=True)
@panels.get('/source')
def source():
 label,note=_calibration_freshness(dict(sleeper_sync_timestamp="2026-09-01T00:00:00+00:00"),"Partial")
 return dtos_app.page("Source status",f'<section class="card"><h2>{escape(label)}</h2><p>{escape(note)}</p>'+_valuation_evidence(3,False,None,None,None,None)+'</section>')
static=TestClient(dtos_app.app)
with bridge(fixture.f.client,static) as actual,bridge(TestClient(panels),static) as panel,sync_playwright() as pw:
 browser=pw.chromium.launch(headless=True,executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
 for w in widths:
  page=browser.new_page(viewport=dict(width=w,height=608 if w==320 else 844),has_touch=w<500)
  for name,url in [('activity',panel+'/review'),('saved',panel+'/source'),('player',actual+'/players/1?front_office=4'),('market',actual+'/market?selected=player%3A1&front_office=4')]:
   assert page.goto(url).status==200
   page.wait_for_load_state("networkidle")
   if name=='activity':
    assert page.locator('article.cd-event').count()==3
    page.get_by_text('Transaction details',exact=True).first.press('Enter',timeout=5000)
   if name=='saved' and after:assert "3 saved asset records" in page.locator('body').inner_text()
   if name in ('player','market'):
    assert '18.00 fantasy points' in page.locator('body').inner_text()
   shot(name,page,w)
  page.close()
 browser.close()
case.doCleanups()
(OUT/(phase+'-more.json')).write_text(json.dumps(dict(facts=facts,http=requests),indent=1))
