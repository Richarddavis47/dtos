"""Offline browser replay. Authenticated integration is covered independently by canonical."""
import tempfile,os,sys,json,time,hashlib
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from tools.validation.browser_runtime import launch_chromium
from components.trade_workspace import trade_workspace
from dtos_app import page as shell
from tests.test_trade_scout_state_browser import ScoutWorkspaceStateBrowserTests
from services.trade_search_guidance import summary_text,search_guidance
from services.trade_search_policy import SearchFunnel
from tests.test_trade_search_guidance import assessment,add
R=Path('/workspace/release2357')
W=Path('/dev/shm/2357/out')
dest=R/'screens'
dest.mkdir(exist_ok=True)
def response(version,key):
 if key in ['0-main-6','0-main-8','0-main-0','0-extra-2','3-main-9']:
  b=json.loads((W/version/(key+'.body')).read_text())
  cfg=json.loads((W/'before'/(key+'.json')).read_text())['config']
  return cfg,b
 f=SearchFunnel(180)
 if key=='gap':
  e=assessment();e.update(recommendation=None, market_evidence={'availability':'partial'})
 else:e=assessment()
 add(f,e);s=search_guidance(f,[])
 return dict(workflow='recommended',active_roster_id=1,strategy='RETOOL'),dict(results=[],count=0,workflow='recommended',quiet_state=summary_text(s),near_misses=f.near(),search_guidance=s,search_evidence=f.result(0))
def scenario(browser,version,key):
 cfg,b=response(version,key)
 path=Path.cwd() if version=='after' else R
 active=cfg['active_roster_id'];flow=cfg['workflow'].replace('_','-');title=cfg.get('strategy')
 teams={n:dict(roster_id=n,team_name=f'Club {n}',assets=[]) for n in range(1,11)}
 def bind(row):
  p=row['proposal']
  for side,rid in [('send',active),('receive',p['partner_roster_id'])]:
   for item in row.get('proposal_presentation',{}).get(side,[]):
    if item['asset_id'] not in [asset['asset_id'] for asset in teams[rid]['assets']]:
     teams[rid]['assets'].append(dict(item,raw_label=item['label'],season=item.get('year'),trade_value=item.get('market_value'),original_roster_id=item.get('original_franchise')))
  for v in row.get('variants',[]):bind(v)
 if key in ('gap','hold'):
  b['near_misses']=[]
  w=ScoutWorkspaceStateBrowserTests.workspace()
 else:
  for cat in ['results','near_misses','exploratory_results']:
   for row in b[cat]:bind(row)
  w=dict(workspace_context=dict(binding='offline',ownership_generation='offline'),manager_context=dict(league_id='offline-'+key[0]),teams=list(teams.values()),csrf_token='fixture')
 html=shell('Trade Center',trade_workspace({'active_team':teams[active]},flow,cfg.get('asset_id'))).body
 for width,height in [(320,432),(375,812),(390,844),(430,932),(1280,900)]:
  ctx=browser.new_context(viewport={'width':width,'height':height},has_touch=True)
  p=ctx.new_page();p.set_default_timeout(6500);logs=[];errors=[];req=[]
  p.on('pageerror',lambda e:errors.append(str(e)))
  def route(r):
   url=urlsplit(r.request.url)
   if url.netloc!='dtos.test':return r.abort()
   if url.path.startswith('/static/'):
    file=path/url.path[1:]
    if not file.is_file():return r.abort()
    return r.fulfill(path=str(file))
   if url.path=='/api/trades/workspace':return r.fulfill(json=w)
   if url.path.startswith('/api/trades/'):
    req.append(url.path)
    assert url.path=='/api/trades/generate'
    logs.append(time.perf_counter())
    return r.fulfill(json=b)
   if url.path.startswith('/trades/'):return r.fulfill(body=html,content_type='text/html;charset=utf-8')
   return r.abort()
  p.route('**/*',route)
  slug=f'{key}-{version}-{width}'
  try:
   p.goto('https://dtos.test/trades/'+flow+'?front_office='+str(active)+('&asset_id='+cfg['asset_id'] if cfg.get('asset_id') else ''))
   p.locator('#trade-context',has_text='Active league').wait_for()
   p.select_option('#trade-strategy',title)
   assert not req
   btn=p.locator('#trade-find')
   if width==320:btn.tap()
   else:btn.press('Enter')
   p.locator('#recommendation-status[data-search-state="complete"]').wait_for()
   result=p.locator('#trade-result')
   result.wait_for()
   delta=time.perf_counter()-logs[0]
   def snap(target,suffix):
    target.evaluate('e=>e.scrollIntoView({block:"start"})');p.wait_for_timeout(170)
    p.screenshot(path=str(dest/(slug+suffix+'.png')))
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
   focus=result.locator('.tw-search-guidance,.tw-pick-options').first
   if not focus.count():focus=result
   snap(focus,'')
   if version=='after':
    if key=='0-main-6':
     body=result.inner_text()
     assert all(z in body for z in ['Josh Allen', 'Tommy Tremble', 'Trevor Lawrence','Amon-Ra St. Brown','2029']),body[:800]
     button=result.get_by_role('button',name='Review trade',exact=True).first
     button.press('Enter')
     back=p.get_by_role('button',name='Back to offers').first
     back.wait_for();snap(back,'-expanded')
     evidence=p.locator('.tw-decision-depth:visible').first
     evidence.locator(':scope > summary').press('Enter')
     snap(evidence,'-cover')
     text=evidence.inner_text()
     assert all(x in text for x in ['Trevor Lawrence','listed out','C.J. Stroud','Amon-Ra St. Brown', 'Spencer Rattler', 'Projected playoff window', 'Without Josh Allen']), text
     back.click();result.get_by_role('button',name='Review trade',exact=True).first.wait_for()
     assert 'Tommy Tremble' in result.inner_text()
    elif key=='3-main-9':
     assert 'Kirk Cousins' in result.inner_text()
     assert result.locator('.tw-pick-options').count()

     if result.locator('.tw-pick-options').count():
      detail=result.locator('details').filter(has=p.locator('.tw-related-offers')).first
      detail.locator(':scope > summary').press('Enter')
      pick=result.locator('.tw-pick-choice').first;pick.wait_for();snap(pick,'-expanded');assert '2027' in result.inner_text() and '2029' in result.inner_text()
      detail.get_by_role('button',name='Review trade',exact=True).first.click()
      p.get_by_role('button',name='Back to offers').first.click()
      pick.wait_for()
    else:
     panel=result.locator('.tw-search-guidance')
     panel.locator('summary').press('Enter');snap(panel.locator('summary'),'-expanded')
     assert 'counts once' in panel.inner_text()
   assert not errors and len(req)==1,(errors,req)
   print(json.dumps(dict(run=slug,ms=round(delta*1000,2),calls=req,overflow=False,errors=errors,view=result.inner_text()[:550])),flush=True)
  except Exception:
   print(slug,req,errors,p.locator('#trade-result').text_content()[:220],file=sys.stderr)
   raise
  finally:ctx.close()
with sync_playwright() as pw:
 br=launch_chromium(pw,headless=True)
 try:
  for key in sys.argv[1:]:
   for version in (['after'] if key in ['gap','hold','3-main-9'] else ['before','after']):scenario(br,version,key)
 finally:br.close()
