import os,sys,json
from pathlib import Path
from urllib.parse import parse_qs,urlparse
from tests.test_roster_space_planner import PrivateRosterSpaceTests,planner
from playwright.sync_api import sync_playwright
from tools.validation.browser_runtime import launch_chromium
version=sys.argv[1];out=Path(__file__).parent
t=PrivateRosterSpaceTests();t.setUp()
try:
 d=t.data
 d['league'].update(status='in_season',season=2026)
 d['league']['roster_positions']=d['league']['roster_positions'][:22]
 team=d['teams'][0];team['players'].pop()
 next(p for p in d['teams'][1]['players'] if p['id']=='c')['name']='Incoming Rookie With A Very Long Name'
 team['players'][0]['name']='First Outgoing Quarterback'
 first=dict(year=2027,round=1,original_roster_id=2,original_team='Very Long Visiting Franchise Name',current_owner_id=1)
 team['picks_owned']=d['pick_ledger']=[first,dict(first,year=2029)]
 with sync_playwright() as pw:
  browser=launch_chromium(pw,headless=True) if 'webkit' not in version else pw.webkit.launch(headless=True, executable_path=pw.webkit.executable_path)
  for w,h in ([(320,432),(320,700),(375,667),(390,844),(430,932),(1280,900)] if version.startswith('2352') else [(320,432)]):
   page,req,_,_,errors=t.helper.page(browser,t.fixture,w,h)
   page.set_default_timeout(6000)
   path=t.helper.origin+planner.PATH
   def shot(n):page.screenshot(path=out/f'{version}-{w}-{h}-{n}.png')
   for second in ['b','']:
    page.goto(path)
    root=page.locator('.roster-space')
    assert 'Active players 22 of 22' in root.inner_text(),root.inner_text()[:300]
    page.get_by_text('Model a trade for space').click()
    form=page.locator('form.space-form').last
    for s,x in zip(['give','give','get'],['a',second,'c']):
     form.locator('select[name='+s+']').nth(1 if x!='a' and s=='give' else 0).select_option(x)
    if second and version.startswith('2352'):
     choices=form.locator('output')
     assert choices.count()==3 and 'Long Fixture Quarterback Surname' in choices.nth(1).inner_text()
     assert choices.evaluate_all("els=>els.every(el=>el.offsetWidth>0 && el.clientWidth>=el.scrollWidth)")
     choices.nth(1).evaluate("el=>el.scrollIntoView({block:'center'})")
     shot('selected')
    submit=form.locator('button')
    submit.focus()
    if second:shot('choices')
    if version.startswith('2352'):
     assert submit.evaluate("el=>{const r=el.getBoundingClientRect();return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===el}")
    with page.expect_navigation():submit.press('Enter')
    page.wait_for_load_state()
    panel=page.locator('#roster-preview')
    text=panel.inner_text() if panel.count() else 'no result'
    print(json.dumps(dict(build=version,width=w,height=h,second=second,move=parse_qs(urlparse(page.url).query).get('move'),text=text,errors=errors)),flush=True)
    if panel.count():panel.scroll_into_view_if_needed()
    shot('two' if second else 'one')
    if version!='2350':
     assert ('Active players 21 of 22' if second else 'Active players 22 of 22') in text and 'First Outgoing Quarterback' in text
     assert not second or 'Long Fixture Quarterback Surname' in text
     print('metrics',page.evaluate("()=>[innerWidth,document.documentElement.scrollWidth,document.body.scrollWidth,Array.from(document.querySelectorAll('*')).filter(x=>x.getBoundingClientRect().right>innerWidth+.01).slice(0,10).map(x=>[x.tagName,x.className.toString(),x.getBoundingClientRect().right])]"),flush=True)
     assert page.evaluate('document.documentElement.scrollWidth')<=w
     page.reload();assert text==panel.inner_text()
     page.go_back();page.go_forward();assert text==panel.inner_text()
   page.close()
  browser.close()
finally:t.doCleanups()
