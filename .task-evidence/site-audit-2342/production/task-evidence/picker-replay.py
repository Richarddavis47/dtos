import sys, pathlib, os
from playwright.sync_api import sync_playwright
from tests.test_season_performance import fixture, season_calendar
from components.front_office_planning import coaching
from app_metadata import BUILD_NUMBER
def model():
 d=fixture()
 league=d["league"];league["status"]="complete"
 league["settings"].update(leg=14,last_scored_leg=14,playoff_week_start=14)
 archive=d["season_matchups"]
 archive["calendar_reference"]=season_calendar(league)["reference"]
 archive["brackets"]={"winners_bracket":[dict(m=1,r=1,t1=1,t2=2)]}
 for w in [13,14]:
  archive["weeks"][str(w)]=dict(availability="available",rows=[dict(roster_id=r,points=p,matchup_id=1) for r,p in enumerate((19,-8) if w==14 else (10,3),1)])
 ctx=dict(rid=1,teams={1:dict(team_name="A"),2:dict(team_name="B")})
 return coaching(d,ctx,{})
doc=model()
print(BUILD_NUMBER,doc[:240],flush=True)
assert "Playoff Week 14" in doc
script=pathlib.Path('static/js/contextual_navigation.js').read_text()
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 p=b.new_page(viewport={'width':390,'height':688})
 p.route('**/*',lambda r:r.fulfill(content_type='text/javascript',body=script) if r.request.url.endswith('.js') else r.fulfill(content_type='text/html',body='<script src="/ui.js" defer></script>'+doc+'<a href="/away">Away</a>'))
 p.goto("http://fixture/weekly")
 sel=p.locator('select[name=week]')
 p.wait_for_timeout(200)
 print("fresh",sel.input_value(),flush=True)
 sel.select_option("13")
 p.wait_for_timeout(120)
 assert sel.input_value()=="13"
 p.locator('a[href="/away"]').click()
 p.go_back()
 p.wait_for_timeout(300)
 print("Returned via Back",sel.evaluate("e=>Array.from(e.options).slice(0,2).map(x=>[x.text,x.selected,x.defaultSelected])"))
 p.screenshot(path=os.environ['SCREEN'])
 if BUILD_NUMBER>=2342:assert sel.input_value()=="14"
 b.close()
