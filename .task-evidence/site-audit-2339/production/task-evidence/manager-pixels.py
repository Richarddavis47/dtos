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
from tests import test_fois_presentation as profiles, test_history_intelligence as history
from dataclasses import replace
from src.core.fois.facts import FOISFacts, SeasonResult, TradeFact, WaiverFact
from src.core.fois.engine import FOISEngine
import time,resource,statistics
phase='after' if BUILD_NUMBER==2339 else 'before'
def grade(owner,rid,league,ratings):
 facts=FOISFacts(league,f'root:franchise:{rid}',owner,
   tuple(SeasonResult(2023+i,8,6,5-i,league_size=10,playoff=True) for i in range(3)),
   trades=tuple(TradeFact('deal'+str(i),2025,None,process_score=n,partner_id='p') for i,n in enumerate(ratings)),
   waivers=(WaiverFact('pickup',2025,None,faab_bid=0),),
   gm_id='root:gm:'+owner,gm_name='North Division Manager '+owner)
 return replace(FOISEngine().evaluate(facts,generated_at="2026-01-15T17:30:00Z"),franchise_name='The Remarkably Long Franchise Name '+owner)
f=profiles.FOISPresentationTests()
f.setUp()
t=history.HistoricalIntelligenceTests()
f.data=data=t.sample(save=True)
data['league']['root_league_id']='root'
lid=str(data['league']['league_id'])
manager=next(x for x in data['teams'] if x['roster_id']==2)
manager.update(owner_id='A')
for owner,rid,ratings in [('A',2,(60,60,60)),('B',10,(80,80,80)),('C',3,(97,))]:
 score = grade(owner,rid,lid,ratings)
 if owner == "A":
  score = replace(score, strongest_category="Trading and Asset Management",
                  weakest_category="Asset Management",
                  weaknesses=("Asset Management",),
                  executive_summary="Weakest supported category: Asset Management.")
 f.repository.save(score,'v1'+owner)
facts=[]
path='/fois/gms/root:gm:A'
with patch.object(profiles,'_page',side_effect=dtos_app.page),f._client() as cl,bridge(cl,TestClient(dtos_app.app)) as base,sync_playwright() as pw:
 browser=launch_chromium(pw,headless=True)
 def shot(page,name,w,sel):
  page.locator(sel).first.evaluate('e=>e.scrollIntoView({block:"start"})')
  page.wait_for_timeout(120)
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
  page.screenshot(path=str(OUT/f'{phase}-manager-{name}-{w}.png'))
  facts.append(dict(view=name,width=w,text=page.locator(sel).first.inner_text()[:2700]))
 for w in (320,390,430,1280):
  page=browser.new_page(viewport=dict(width=w,height=530 if w==320 else 840),has_touch=w<500)
  page.set_default_timeout(3500)
  page.goto(base+'/fois')
  shot(page,'league',w,'#gm-rankings')
  page.get_by_role('link',name='North Division Manager A').first.click()
  shot(page,'profile',w,'.fois-profile')
  old = 'Weakest supported category: Asset Management.'
  assert (old in page.inner_text('body')) == (phase == 'before')
  assert 'Asset management · No grade yet' in page.inner_text('body')
  if phase == 'after':
   assert 'Next team review' in page.inner_text('body')
   assert 'Compare the weekly scores with the field alongside the official record.' in page.inner_text('body')
  else:
   shot(page,'conflict',w,'.fois-profile section:has(h3:text-is("Executive Summary"))')
  if BUILD_NUMBER >= 2338:
   assert page.locator('.manager-report summary').count()==6
   shot(page,'card',w,'.manager-report')
   for i in [0,1,2,3,4,5]:
    control=page.locator('.manager-report summary').nth(i)
    control.focus()
    if w<500:control.tap()
    else: control.press('Enter')
    assert control.evaluate('e=>e.parentElement.open')
    assert control.bounding_box()['height']>=44
    if i in (0,3,5):
     shot(page,'detail'+str(i),w,'.manager-report details[open]')
    if i==3:
     assert '27.00 (+15.00)' in page.inner_text('body')
     if phase=='after':
      assert '+15.00-point alternative in hindsight' in page.inner_text('body')
    control.press('Enter')
   assert '#2 of 2' in page.inner_text('body')
  page.go_back()
  assert '/fois/gms' not in page.url
  if BUILD_NUMBER >= 2338:
   page.get_by_role('link',name='Compare managers').first.click()
   page.locator('select[name="area"]').select_option("results")
   page.get_by_role("button",name="Show comparison").click()
   page.locator('select[name="period"]').select_option('recent')
   page.get_by_role("button",name="Show comparison").click()
   shot(page,'comparison',w,'.manager-compare')
   assert page.locator("article.manager-row").count()==3
   assert "Average finish" in page.inner_text("body")
   page.get_by_role('link',name="Open report card").first.click()
   page.locator("a.back").first.click()
   assert "area=results" in page.url and "period=recent" in page.url
   assert page.locator('select[name=period]').input_value()=="recent"
  page.close()
 browser.close()
 ms=[]
 for i in range(12):
  start=time.perf_counter(); resp=cl.get(path);ms.append(round((time.perf_counter()-start)*1000,2));assert resp.status_code==200
 response_bytes=len(resp.content)
f.tearDown()
t.doCleanups()
stats=dict(build=BUILD_NUMBER,views=facts,observations_ms=ms,median=statistics.median(ms),response_bytes=response_bytes,peak_process_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,requests=requests)
(OUT/f'{phase}-manager.json').write_text(json.dumps(stats,indent=2))
print('Complete',phase,len(facts),stats['median'],stats['response_bytes'])
