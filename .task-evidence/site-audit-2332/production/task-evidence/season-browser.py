"""Render the matched 13-week replay through the signed-in test app and registered router."""
from pathlib import Path
from playwright.sync_api import sync_playwright
from routes.front_offices import create_front_offices_router
from tools.validation.browser_runtime import launch_chromium
from tests import test_offer_comparison_browser as comparison
from tests import test_pick_watch_and_roster_market as picks
import dtos_app

# Run exactly the same roster and comparison inputs through the two trees.
script=Path(__file__).with_name('replay.py').read_text()
exec(script[:script.index('    times=[]')].replace("[(10,False),(12,False),(10,True)]","[(10,False)]"))
data['league']['name']='Superflex • Disposable season'
data['roster_positions']=data['league']['roster_positions']
data['scoring_settings']=data['league']['scoring_settings']
data['league_settings']=data['league']['settings']
data['rookie_index']={'2027':['young']}
data['players']['young']=dict(full_name='Sample Receiver',position='WR',player_id='young',rookie_year=2027)
data['players_fetched_at']=datetime.now(timezone.utc).isoformat()
data['pick_ledger']=[dict(year=2027,round=1,original_roster_id=i,current_owner_id=max(i,2)) for i in range(1,11)]
for team in data["teams"]:
 for person in team["players"]:
  person.update(name=data["players"][person['id']]['full_name'],starter=person['roster_slot']=='Starter')
control=comparison.OfferComparisonBrowserTests()
phase='replay-after' if after else 'replay-before'
try:
 _,_,f=control.fixture(superflex=True)
 editor=f.editor
 async def forbidden():
  raise AssertionError('unexpected sync')
 editor.app.include_router(create_front_offices_router(page=dtos_app.page,require_data=lambda:data,ensure_fresh=forbidden,store=lambda:editor.store))
 client=editor.client
 checks=[]
 with sync_playwright() as pw:
  browser=launch_chromium(pw,headless=True)
  try:
   for width in (320,390,430,1280):
    page=browser.new_page(viewport={'width':width,'height':844},has_touch=width<500)
    calls=[]
    def bridge(route):
     calls.append((route.request.method,route.request.url))
     if route.request.url=='http://fixture/static/css/franchise-planning.css':
      r=client.get('/static/css/franchise-planning.css')
      assert r.status_code==200
      return route.fulfill(status=r.status_code,body=r.content,content_type=r.headers['content-type'])
     return picks.WatchlistTests.bridge(route,client)
    page.route('**/*',bridge)
    for key in ('season','window','plan','draft'):
     assert page.goto('http://fixture/front-offices/planning?view='+key).status==200
     panel=page.locator('[data-franchise-planning]')
     assert panel.evaluate('node=>getComputedStyle(node).maxWidth')=='1080px'
     if key=='season':
      if after:
       assert '79.27%' in panel.inner_text() and '13 of 13 completed weeks' in panel.inner_text()
       for phrase in ('Weekly scores','Week 1 · 20.00 left','Superflex ·'):
        summary=panel.locator("summary").filter(has_text=phrase).first
        summary.press("Enter",timeout=3000)
        assert summary.evaluate("el=>el.parentElement.open")
      else:assert '0 of 13 completed weeks' in panel.inner_text()
     if after and key=='plan':
      assert 'After the season' in panel.inner_text() and 'Open Calculator' in panel.inner_text()
     if after and key=='draft':
      assert 'Sample Receiver' in panel.inner_text()
     page.evaluate('window.scrollTo(0,0)')
     page.wait_for_timeout(220)
     assert page.evaluate("document.documentElement.scrollWidth")<=width
     page.screenshot(path=str(root/f'{phase}-{key}-{width}.png'),full_page=True)
     checks.append(dict(width=width,view=key,no_overflow=True))
    assert all(m=='GET' and '/api/trades/' not in url for m,url in calls)
    page.close()
  finally:browser.close()
 (root/f'{phase}-browser.json').write_text(json.dumps(dict(tree=result['tree'],checks=checks,physical_safari=False,live_account=False),indent=2)+'\n')
finally:
 control.doCleanups()
