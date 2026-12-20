import json
from pathlib import Path
from tests.test_roster_space_planner import PrivateRosterSpaceTests,planner,opportunities
from playwright.sync_api import sync_playwright
from tools.validation.browser_runtime import launch_chromium
from services.offseason_plan import PLAN
t=PrivateRosterSpaceTests();t.setUp()
try:
 data=t.data;team=data['teams'][0]
 data['league'].update(status='in_season',season=2026)
 data['league']['settings'].update(taxi_slots=2,reserve_slots=2)
 data['league']['roster_positions']=data['league']['roster_positions'][:21]
 for item,role in zip(team['players'][-2:],['IR','Taxi']):
  item.update(roster_slot=role,name='Reserved '+role)
 first=dict(year=2027,round=1,original_roster_id=2,original_team='Original Visiting Franchise with a Long Name',current_owner_id=1)
 team['picks_owned']=data['pick_ledger']=[first,dict(first,year=2029),dict(first,year=2028,current_owner_id=2)]
 with sync_playwright() as pw:
  b=launch_chromium(pw,headless=True)
  p,req,_,_,errors=t.helper.page(b,t.fixture,320,432);p.set_default_timeout(7000)
  cdp=p.context.new_cdp_session(p);cdp.send('Emulation.setTouchEmulationEnabled',{'enabled':True})
  path=t.helper.origin+planner.PATH
  sel=p.get_by_label('Move or selection');view=p.locator('#roster-preview')
  def check(n,where=view):
   text=where.inner_text();assert f'Active players {n} of 21' in text,text[:320]
   assert p.evaluate('document.documentElement.scrollWidth')<=320
  def move(key,n):
   sel.select_option(key)
   assert sel.locator(':checked').inner_text()==p.locator('output').first.inner_text()
   btn=p.get_by_role('button',name='Preview move')
   btn.evaluate("el=>el.scrollIntoView({block:'center'})")
   if key.startswith('pick'):p.screenshot(path=Path(__file__).parent/'rookie.png')
   r=btn.bounding_box()
   with p.expect_navigation():
    cdp.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[{'x':r['x']+r['width']/2,'y':r['y']+r['height']/2}]})
    cdp.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]})
   check(n);print(key,n,view.inner_text()[:137],flush=True)
  p.goto(path);check(21,p.locator('.roster-space'))
  basis=p.locator('[name=basis]').first.get_attribute('value')
  url=path+'?basis='+basis
  assert sel.locator('[value^="pick:"]').count()==1
  assert p.locator('select[name=give]').first.locator('[value="2029-R1-2"]').count()==1
  assert not p.locator('select[name=give]').first.locator('[value="2028-R1-2"]').count()
  move('pick:2027-R1-2',22);move('drop:b',21)
  p.reload();check(21);assert '1 draft arrival' in view.inner_text()
  p.get_by_text('Undo last move').click();check(22)
  p.get_by_text('Reset preview').click();assert not view.count()
  p.go_back();check(22);p.go_forward();assert not view.count()
  move('activate:'+team['players'][-2]['id'],22)
  move('activate:'+team['players'][-1]['id'],23)
  assert view.inner_text().count('0 of 2')==2
  p.goto(url+'&give=a&give=b&give=e&get=c');assert not view.count()
  p.goto(url+'&give=a&give=b&get=c');check(20)
  p.get_by_role('button',name='Load this offer into Calculator').click()
  p.wait_for_url('**/trades/calculator?front_office=1')
  p.wait_for_function("!document.querySelector('#trade-context').textContent.includes('Loading')")
  draft=t.helper.draft(p)['currentProposal']
  assert draft['sent']==['a','b'] and draft['received']==['c'] and draft['partner']==2
  p.go_back();check(20)
  data['roster_observed_ms']=103;p.reload();assert 'session changed' in p.locator('body').inner_text() and not view.count()
  assert not [q for q in req if q[0]=='POST'] and not errors,errors
  print('PASS reserve moves, excess rejection, calculator, Back, stale. No POSTs.',flush=True)
  form=opportunities.Form(t.client.get(PLAN).text).fields
  form.update(choice='player:a',state='protect',condition='',revision='0')
  response=t.client.post('/front-offices/planning/preferences',data=form,follow_redirects=False)
  assert response.status_code==303,response.status_code
  p.goto(path)
  assert not p.locator('select[name=give] option[value="a"]').count()
  assert not sel.locator('option[value="drop:a"]').count()
  basis=p.locator('[name=basis]').first.get_attribute('value')
  p.goto(path+'?basis='+basis+'&give=a&get=c')
  assert not view.count() and 'protected player' in p.locator('body').inner_text()
  print('PASS protected player excluded from removal and trade, rejected on replay',flush=True)
  b.close()
finally:t.doCleanups()
