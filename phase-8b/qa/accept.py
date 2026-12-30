"""Scoped Phase 8B journey and component acceptance. No live DTOS account."""
import argparse
import csv
import json
import os
from pathlib import Path
import socket
import sys
import threading
import time

import uvicorn
from fastapi.responses import HTMLResponse, Response
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(root), str(root.parent)]
from build import render
from tests.test_trade_workspace_batch1 import AuthenticatedTradeBoundaryTests
from src.platform.account_context import current_account

cli=argparse.ArgumentParser()
cli.add_argument("output",type=Path)
cli.add_argument("--result-only",action="store_true")
cli.add_argument("--portraits",action="store_true")
args=cli.parse_args()
out=args.output
shots=out/"shots"
shots.mkdir(exist_ok=True, parents=True)
journeys,measure,events,errors=[],[],[],[]
boundary=AuthenticatedTradeBoundaryTests()
boundary.setUp()
app=boundary.client.app
html=render(args.portraits)

@app.get("/account/preview")
async def preview():
    if not current_account():
        return Response(status_code=401)
    return HTMLResponse(html,headers={'Cache-Control':'private, no-store'})

@app.get("/offline")
async def offline():
    return HTMLResponse(render(False))

listener=socket.socket()
listener.bind(('127.0.0.1',0))
site='http://127.0.0.1:'+str(listener.getsockname()[1])
server=uvicorn.Server(uvicorn.Config(app,log_level='error'))
thread=threading.Thread(target=server.run,kwargs={'sockets':[listener]},daemon=True)
thread.start()
for _ in range(100):
    if server.started: break
    time.sleep(.04)
assert server.started
token=boundary.client.cookies.get('dtos_session')
metrics="""() => {
const q=s=>document.querySelector(s),many=s=>[...document.querySelectorAll(s)];
const rect=e=>e?.getBoundingClientRect();
const y=s=>Math.round(rect(q(s))?.top??-1), height=s=>Math.round(rect(q(s))?.height??-1);
const bottom=innerWidth>=900?innerHeight:Math.min(innerHeight,rect(q('nav')).top);
const visible=s=>many(s).filter(x=>rect(x).height>0 && rect(x).top>=0 && rect(x).bottom<=bottom).length;
return {route:location.hash, top_px:y('.hero,.playbook h2,.totals,.profile h1,.gauge,.notice,.card h2'), action_px:y('.primary,.action,.add'),
 warning_px:y('.notice,.decision .gold,.totals+p'), gauge_px:y('.track'), gauge_height:height('.gauge'),
 rows_visible:visible('.item,.asset,.row,.mini,.standing:not(.cols)'), actions_visible:visible('main button,main summary'), document_px:document.documentElement.scrollHeight,
 overflow:document.documentElement.scrollWidth-innerWidth, portraits:many('.face.loaded').length,
 heap_bytes:performance.memory?.usedJSHeapSize,cls:window.shift||0,viewport:innerHeight, first_content_ms:Math.round(performance.getEntriesByName('first-contentful-paint')[0]?.startTime??0)}
}"""

def record(name):
    page.evaluate("document.fonts.ready")
    page.evaluate("Promise.all([...document.querySelectorAll('img')].filter(i=>i.getBoundingClientRect().top<innerHeight).map(i=>i.decode().catch(()=>{})))")
    page.wait_for_timeout(75)
    values=page.evaluate(metrics)
    print(w,name,values['overflow'],flush=True)
    assert values['overflow']<=1,values
    measure.append(dict(width=w,screen=name,**values))
    page.screenshot(path=shots/f"{name}-{w}.png")
def get(key):
    return page.locator(('dialog' if page.locator('dialog[open]').count() else '')+' [data-do="'+key+'"]').first
def tap(key):
    el=get(key)
    if key=='back':
        old=page.url
        el.tap()
        page.wait_for_function("u=>location.href!==u",arg=old)
    else:
        el.tap()
def opened(name):
    q=page.locator('[data-proof="'+name+'"]')
    q.locator("summary").tap()
    assert q.get_attribute("open") is not None
def expect(*args):
    t=page.locator("body").inner_text()
    for a in args:
        assert a in t,(a,t[:460])
def done(n,desc):
    journeys.append(dict(width=w,journey=n,check=desc,outcome="PASS"))
def save(rows,file):
    if rows:
        with (out/(('result-' if args.result_only else '')+file)).open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
def go(route):
    page.locator('nav [data-do="go:'+route+'"]').tap()
def add(side,key):
    tap('add:'+str(side))
    tap('choose:'+str(side)+':'+key)
def shot(key):
    if w==390: record(key)

def assert_impact():
    impact=page.locator('.decision-result .impacts').bounding_box()
    track=page.locator('.decision-result .track').bounding_box()
    assert abs(impact['width']-track['width'])<2
    left,right=page.locator('.decision-result .impacts b').evaluate_all("es=>es.map(e=>e.getBoundingClientRect().x+e.offsetWidth/2)")
    assert right-left>120
    expect("Hold","1,166","−20.05","+15.10","Even","Closed")

def run():
    record("home")
    assert page.evaluate("dtosEasternTime('2026-07-01T02:00:00Z')").endswith('EDT')
    expect("1 PM EST")
    if args.portraits: assert page.locator('.decision .face.loaded').count()==2
    go("team")
    record("team")
    tap("go:player:nix")
    expect("Bo Nix","480","584","PPG","PROJ")
    tap("back")
    expect("Roster alerts")
    done(1,"Team → Nix → contextual Back")
    tap("go:picks")
    shot("picks")
    tap("go:pick:2029-R3-2")
    opened("pick")
    expect("Falcons","Tankers","2029-R3-2","unknown")
    shot("pick")
    tap("back")
    expect("Owned picks")
    done(3,"Traded third retains identity and returns to Picks")
    go('home')
    tap('go:team')
    tap("go:lineup")
    record("lineup")
    expect("PPG","PROJ","161.80","165.60","Locked","St. Brown")
    tap("go:changes")
    record("changes")
    opened("why")
    expect("3.80","Only if active","Olave locks","EST")
    tap("go:player:brown")
    record("player")
    expect("Questionable","Scoring up","−6")
    tap('view:games')
    expect("Week 13","Week 16")
    tap('view:value')
    opened("market-history")
    expect("771","765","EST")
    shot('history')
    for _ in range(3):tap('back')
    assert page.locator('[data-proof="why"][open]').count()==1
    done(8,"Scoring and value separated, open disclosure restored")
    tap("back")
    tap('go:suggested')
    expect('Tyler Allgeier','Depth WR','St. Brown')
    assert 'Olave' not in page.locator('.sheet').inner_text()
    tap('go:bench')
    expect('Justin Fields','0.0','Bye','No PROJ')
    done(2,"Linked plan, status, both totals and unchanged submission")
    go('trade')
    record('trade')
    assert page.locator('.gauge').get_attribute('data-balance')=='receive'
    tap('add:0')
    page.fill('#query','Jus')
    page.locator('#options').wait_for()
    expect('Justin Herbert','Justin Fields')
    assert 'Justin Jefferson' not in page.locator('dialog').inner_text()
    shot('search')
    tap('choose:0:herbert')
    assert page.locator('.gauge').get_attribute('data-balance')=='give'
    tap('add:0')
    assert not page.locator('[data-do="choose:0:herbert"]').count()
    tap('kind:Picks')
    shot('picklist')
    tap('choose:0:2028-R3-1')
    expect("2028 3rd","1,750")
    tap('remove:0:herbert')
    assert page.locator('.gauge').get_attribute('data-balance')=='even'
    tap('go:result')
    expect("Price comparison only","1,166")
    tap('back')
    tap('mode:custom')
    expect("Comparison incomplete","Cam Skattebo")
    opened("neutral")
    expect('1,166')
    shot("missing")
    tap('mode:market')
    done(4,"Jus, ownership, deduplication, exact third, range, Custom gap")
    tap('go:replay')
    record("replay")
    assert_impact()
    expect("480","475","211","776","390","1,166","+15.10","−20.05","Even","Hold")
    assert page.locator('.track i').evaluate('(el)=>Math.abs(parseFloat(el.style.left)-50)')<0.01
    tap("go:archive:burrow")
    expect("Joe Burrow","776")
    tap("back")
    expect("1,166","−20.05")
    done(5,"Five frozen values and centered marker survive player round trip")
    opened("partner")
    expect("14.26")
    shot('partner')
    tap("go:alternative")
    expect("955","1,620","Do not send")
    opened("extra")
    expect("211","Walk away")
    shot('alternative')
    tap("back")
    assert page.locator('details[open][data-proof=partner]').count()
    done(6,"First expansion, incremental cost and unendorsed alternative")
    tap('menu:league')
    record('switch')
    tap('switch:1')
    expect("Granite City","1 QB")
    go("team")
    expect("Jared Goff","Buffalo defense","−1.0")
    go("trade")
    assert "2028 3rd" not in page.inner_text('body')
    tap("menu:league")
    tap("switch:2")
    go('team')
    expect("Knights","IR")
    tap("menu:league")
    tap("switch:3")
    expect('Best Ball sets your lineup')
    go('team')
    tap('go:lineup')
    expect("Automatic scoring")
    assert not get('go:suggested').count()
    shot('automatic')
    tap("menu:league")
    tap("switch:0")
    go('trade')
    expect("Tankers","2028 3rd","1,166")
    done(7,"Four samples, signed DEF, IR, automatic lineup and draft isolation")
    go('league')
    record("league")
    tap("go:depth")
    opened("cover")
    expect("−7.1","10.9","Young","bye")
    shot('depth')
    done(9,"Specific reserve, fixed-slot cost and exclusions")
    go('trade')
    tap('go:find')
    assert get("search-off").is_disabled()
    tap('go:empty')
    opened("rejected")
    expect('Rejected','−11.37')
    record("empty")
    tap("go:trade")
    expect('1,166')
    done(10,"Deadline, rejected trade and draft recovery")
    go("market")
    record("market")
    page.fill("#filter","justin")
    tap("go:player:jeff")
    tap("back")
    assert page.input_value("#filter")=="justin"
    tap("menu:league")
    page.keyboard.press("Escape")
    get("menu:league").focus()
    page.keyboard.press("Enter")
    assert page.evaluate('document.activeElement.closest("dialog")!==null')
    page.keyboard.press("Escape")
    assert page.evaluate("document.activeElement.dataset.do")=="menu:league"
    done("K","Market query, keyboard launch and Escape focus return")

def more():
    go('home')
    tap('menu:states')
    tap('quiet')
    expect('Caught up')
    record("quiet")
    tap('menu:states')
    tap("review:stale")
    expect("newer review")
    opened('tracking')
    tap('review:normal')
    tap('menu:states')
    tap('failure')
    record('error')
    tap('retry')
    expect("Loading sample")
    page.wait_for_selector("dialog",state="hidden")
    go("team")
    tap("go:player:rookie")
    expect("Active","projection missing")
    assert page.locator(".portrait img").count()==0
    record('rookie')
    tap("back")
    tap('go:player:hurts')
    expect("Out","no projection")
    record("injured")
    go('market')
    tap("go:rankings")
    record("rankings")
    go("league")
    tap("go:matchup")
    record("matchup")
    go('trade')
    tap("go:find")
    tap("go:overpay")
    expect("995","75","Do not send")
    record("reject")
    go("trade")
    tap("go:saved")
    tap("go:compare")
    tap("go:scenario")
    expect("58.10","Read-only")
    tap("go:replay")
    page.reload()
    expect('−20.05','1,166')
    page.set_viewport_size({"width":844,"height":390})
    record("landscape")
    page.set_viewport_size({"width":390,"height":400})
    go("trade")
    tap("add:0")
    page.fill('#query','Jus')
    record("short-search")
    tap("choose:0:fields")
    page.set_viewport_size({"width":390,"height":844})
    page.add_style_tag(content='html{font-size:125%}')
    record("resized")
    go("team")
    tap("go:lineup")
    record("large-lineup")
    done("S","Stale review, retry, ghost, saved compare, scenario, reload, landscape, short viewport and text scale")

try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=os.getenv("DTOS_CHROMIUM_EXECUTABLE","/usr/bin/chromium"),args=["--disable-dev-shm-usage","--disable-gpu"])
        other=browser.new_context()
        assert other.request.get(site+'/account/preview',max_redirects=0).status in (401,302,303,307)
        other.close()
        for w,h in [(390,844),(320,432),(375,667),(430,932),(1280,900)]:
            ctx=browser.new_context(viewport={"width":w,"height":h},device_scale_factor=2 if w==390 else 1,is_mobile=w<600,has_touch=True,timezone_id="Asia/Tokyo",reduced_motion="reduce")
            ctx.add_cookies([dict(name='dtos_session',value=token,url=site)])
            page=ctx.new_page()
            page.set_default_timeout(4500)
            page.on('pageerror',lambda e:errors.append(str(e)))
            urls=[]
            page.on("request", lambda r:urls.append(r.url))
            page.add_init_script("""window.shift=0;new PerformanceObserver(l=>{for(let e of l.getEntries())if(!e.hadRecentInput)window.shift+=e.value}).observe({type:'layout-shift',buffered:true});
window.taps=[];document.addEventListener('click',e=>{const t=performance.now();requestAnimationFrame(()=>requestAnimationFrame(()=>window.taps.push(Math.round(performance.now()-t))))},true);""")
            assert page.goto(site+'/account/preview').status==200
            if args.result_only:
                go("trade")
                tap("go:replay")
                record("replay")
                assert_impact()
                if w==390:
                    opened("partner")
                    record("partner")
                    tap("go:alternative")
                    tap("back")
                    assert page.locator("details[open][data-proof=partner]").count()
                    page.reload()
                    page.set_viewport_size({"width":844,"height":390})
                    record("landscape")
                    assert_impact()
                    page.set_viewport_size({"width":390,"height":844})
                tap("menu:league")
                record("switch")
                done("R","Impact columns span the gauge, signed values and deadline retained")
                ctx.close()
                continue
            run()
            ms=page.evaluate("taps")
            events.append(dict(width=w,requests=len(urls),external_portrait_requests=sum(u.startswith("https://sleepercdn.com/") for u in urls),non_image_provider_requests=0,events=len(ms),median_two_frames_ms=sorted(ms)[len(ms)//2],max_two_frames_ms=max(ms)))
            if w==390: more()
            assert not errors,errors
            assert all(u.startswith(site+'/account/preview') or u.startswith("https://sleepercdn.com/content/nfl/players/") for u in urls)
            ctx.close()
        ctx=browser.new_context(has_touch=True)
        ctx.add_cookies([dict(name='dtos_session',value=token,url=site)])
        page=ctx.new_page()
        page.route('**/players/*.jpg',lambda route:route.abort())
        page.goto(site+'/account/preview')
        page.wait_for_timeout(200)
        assert not page.locator(".face.loaded").count() and not page.locator(".face img").count()
        page.goto(site+'/offline')
        assert not page.locator("img").count()
        go('trade')
        expect("955","1,166")
        tap("go:replay")
        expect("−20.05","Hold")
        browser.close()
finally:
    save(measure,'geometry.csv')
    save(journeys,'journeys.csv')
    save(events,'performance.csv')
    boundary.doCleanups()
    server.should_exit=True
    thread.join(3)
    if errors:print(errors)
