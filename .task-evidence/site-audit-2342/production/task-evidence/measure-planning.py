"""Prepared disposable acceptance. No contact with any provider, owner or league."""
import gc,json,os,time,statistics,resource
from pathlib import Path
from datetime import datetime,timezone
from unittest.mock import patch
import socket
from tests import test_offer_comparison_browser as comparison
from tests import test_pick_watch_and_roster_market as picks
from routes.front_offices import create_front_offices_router
from playwright.sync_api import sync_playwright
from tools.validation.browser_runtime import launch_chromium
import dtos_app
from app_metadata import BUILD_NUMBER

root=Path('/evidence/task-evidence')
probe=BUILD_NUMBER==2342
phase='after' if probe else 'before'
assert BUILD_NUMBER in (2341,2342)
def rss():
 return int(Path('/proc/self/statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE')
def memory():
 return dict(rss=rss(),peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
             cgroup=int(Path('/sys/fs/cgroup/memory.current').read_text()))
async def no_sync():
 return None
out=dict(disposable=True,production=False,physical_iphone_safari=False,build=BUILD_NUMBER,
          source=json.loads(Path('/evidence/source.json').read_text())['candidate' if probe else 'baseline'],
          cgroup_limit=int(Path('/sys/fs/cgroup/memory.max').read_text()),visits=[],begin=memory())
assert out['cgroup_limit']==2147483648
for sf in (True,False):
 control=comparison.OfferComparisonBrowserTests()
 try:
  _,_,f=control.fixture(superflex=sf)
  editor=f.editor
  data=editor.data
  data['league'].update(name='Day Traders fixture' if sf else 'Granite Gridiron fixture',status='in_season')
  data['players_fetched_at']=datetime.now(timezone.utc).isoformat()
  data['drafts']=[dict(league_id='league-1',season='2026',draft_id='class',settings=dict(player_type=1),status='drafting')]
  data['active_draft_selections']={'class':[dict(player_id='a',draft_id='class',pick_no=1,roster_id=1)]}
  data['rookie_index']={'2026':['a','b','c']}
  for pid in ('a','b','c'):
   data['players'][pid].update(player_id=pid,rookie_year=2026,full_name='Rookie '+pid.upper(),position='QB')
  data['season_transactions']={'1':[dict(type='trade',transaction_id='fixture-transfer',status='complete',status_updated=1767312000000,roster_ids=[1,2],
    adds={'p':1,'b':2},drops={'p':2,'b':1},draft_picks=[dict(season='2028',round=1,roster_id=2,previous_owner_id=1,owner_id=2)])]}
  editor.app.include_router(create_front_offices_router(page=dtos_app.page,require_data=lambda: data,ensure_fresh=no_sync,store=lambda:editor.store))
  client=editor.client
  urls=['/teams/1','/front-offices']
  urls+=['/front-offices/planning?view='+k for k in ('season','window','plan','draft')]
  if BUILD_NUMBER>=2341:urls.append("/front-offices/planning?view=coaching")
  entry=dict(format='Superflex' if sf else '1-QB',before=memory(),routes={})
  urls.extend(('/front-offices/planning?view=window&horizon=next',
               '/front-offices/planning?view=window&horizon=later'))
  blocked_network=[]

  def reject_connector(self, address):
   if self.family in (socket.AF_INET, socket.AF_INET6):
    blocked_network.append(self.family.name)
    raise AssertionError('Intent to reach a provider while rendering a prepared league')
   return socket_connect(self, address)

  socket_connect=socket.socket.connect
  for path in urls:
   samples=[]
   for repeat in range(26):
    start=time.perf_counter()
    with patch.object(socket.socket, "connect", reject_connector):
     response=client.get(path)
    assert response.status_code==200,(path,response.status_code)
    samples.append(round(1000*(time.perf_counter()-start),2))
   entry['routes'][path]=dict(first_ms=samples[0],warm_median_ms=statistics.median(samples[1:]),warm_p95_ms=statistics.quantiles(samples[1:],n=20)[18],all_ms=samples,bytes=len(response.content))
  entry['after']=memory()
  entry['provider_connections']=len(blocked_network)
  assert not blocked_network
  orig=data['league']['league_id']
  if BUILD_NUMBER>=2341:
   data['league']['league_id']='changed'
   assert client.get('/front-offices/planning?view=draft').status_code==409
   data['league']['league_id']=orig
   assert client.get('/front-offices/planning?view=draft').status_code==200
   entry['mismatched_league_blocked']=True
  if sf:
   with sync_playwright() as pw:
    browser=launch_chromium(pw,headless=True)
    try:
     for width in (320,390,430,1280):
      page=browser.new_page(viewport={'width':width,'height':844},has_touch=width<500)
      def bridge(route):
       if route.request.url=='http://fixture/static/css/franchise-planning.css':
        r=client.get('/static/css/franchise-planning.css')
        assert r.status_code==200
        return route.fulfill(status=r.status_code,body=r.content,content_type=r.headers['content-type'])
       return picks.WatchlistTests.bridge(route,client)
      page.route('**/*',bridge)
      for path,name in [('/teams/1','team'),('/front-offices','partners')]:
       assert page.goto('http://fixture'+path).status==200
       if name=='partners':
        if BUILD_NUMBER>=2341:
         summary=page.locator('[data-partner-id] summary').filter(has_text='Trade history').first
         summary.press('Enter',timeout=5000)
         assert summary.evaluate('el=>el.parentElement.open')
         assert 'Median package' in page.locator('[data-partner-id]').first.inner_text()
        page.locator('[data-partner-id]').first.scroll_into_view_if_needed(timeout=5000)
       else:
        page.get_by_role('link',name='Season Performance',exact=True).first.scroll_into_view_if_needed(timeout=5000) if probe else page.locator('#my-team-roster').first.scroll_into_view_if_needed(timeout=5000)
       assert page.evaluate('document.documentElement.scrollWidth')<=width
       page.screenshot(path=str(root/f'{phase}-{name}-{width}.png'),full_page=True)
      for key in ('season','draft','window','plan'):
       with page.expect_response("**/static/css/franchise-planning.css",timeout=10000) as asset:
        assert page.goto('http://fixture/front-offices/planning?view='+key).status==200
       assert asset.value.status==200
       layout=page.locator('[data-franchise-planning]').evaluate('node => getComputedStyle(node).maxWidth')
       assert layout=='1080px'
       overflow=page.evaluate('document.documentElement.scrollWidth')-width
       if BUILD_NUMBER>=2341:assert overflow<=0
       entry.setdefault("style",[]).append(dict(width=width,view=key,status=asset.value.status,max_width=layout,overflow=overflow))
       page.screenshot(path=str(root/f'{phase}-{key}-{width}.png'),full_page=True)
      page.close()
    finally:browser.close()
  out['visits'].append(entry)
 finally:control.doCleanups()
 gc.collect()
 entry['after_cleanup']=memory()
out['memory_peak']=int(Path('/sys/fs/cgroup/memory.peak').read_text())
out['events']=dict(s.split() for s in Path('/sys/fs/cgroup/memory.events').read_text().splitlines())
assert out['events']['oom_kill']=='0' and out['events']['oom']=='0'
(root/f'{phase}-measurements.json').write_text(json.dumps(out,indent=2)+'\n')
