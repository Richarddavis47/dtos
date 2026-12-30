from playwright.sync_api import sync_playwright
from pathlib import Path
import csv,json,os
from hashlib import sha256
e=Path(__file__).resolve().parent
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--disable-gpu','--disable-dev-shm-usage'])
 c=b.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,reduced_motion='reduce',timezone_id='Pacific/Auckland')
 page=c.new_page()
 page.route('https://dtos.test/review',lambda r:r.fulfill(path=str(e/'DTOS.html'),content_type='text/html'))
 page.goto('https://dtos.test/review')
 page.evaluate('document.fonts.ready')
 def click(k):
  page.locator('[data-do="'+k+'"]').first.click()
 def top(q):return round(page.locator(q).first.bounding_box()['y'])
 rows=[]
 def measure(screen,decision,action,proof,taps):
  page.evaluate('window.scrollTo(0,0)')
  act=page.locator(action).first.bounding_box()
  bad=page.evaluate('''()=>[...document.querySelectorAll("button,summary")].filter(el=>el.offsetHeight && el.checkVisibility({contentVisibilityAuto:true}) && (el.offsetHeight<44||el.offsetWidth<44)).map(e=>[e.dataset.do,e.offsetHeight,e.offsetWidth])''')
  labels=page.evaluate('''()=>[...document.querySelectorAll("button,summary,input")].filter(el=>el.offsetHeight && el.checkVisibility({contentVisibilityAuto:true}) && !el.innerText.trim() && !el.ariaLabel && !el.querySelector("[aria-label]")).length''')
  ax=c.new_cdp_session(page)
  controls=[n for n in ax.send("Accessibility.getFullAXTree")["nodes"] if not n["ignored"] and n["role"]["value"] in ["button","DisclosureTriangle","searchbox","textbox","link"]]
  assert all(n.get("name",{}).get("value") for n in controls), [n["role"] for n in controls if not n.get("name",{}).get("value")]
  ax.detach()
  viewport=top('nav')
  rows.append(dict(screen=screen,decision_anchor=decision,decision_y=top(decision),primary_control=action,action_y=round(act['y']),scroll_px_for_control=max(0,round(act['y']+act['height']-viewport)),proof=proof,taps=taps,visible_small_controls=json.dumps(bad),controls_lacking_visible_or_accessible_label=labels,dock_start_px=viewport))
 measure('Home','.hero','.decision .primary','Review lineup → Why these moves',2)
 click('go:team')
 measure('Team','.playbook h2','[data-do="go:depth"].action','Depth → Why this replacement',2)
 click('go:lineup')
 measure('Lineup','.totals','.primary','Review linked changes → Why these moves',2)
 click('go:changes')
 measure('Changes','.card h2','[data-proof=why] summary','Why these moves',1)
 click('go:player:brown')
 measure('Player','.profile h1','.notice .link','Game log',1)
 click('go:market')
 measure('Market','#matches .row','#filter','Open a player then Value and Price history',3)
 click('go:trade')
 measure('Calculator','.draft','.add','Open picker, select Picks, add the third, Review comparison',4)
 click('go:replay')
 measure('Recorded result','.heading .badge','.primary','Partner consequences',1)
 click('go:league')
 measure('League','.stadium strong','.stadium','Depth → Why this replacement',2)
 with open(e/'action-measurements.csv','w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
 assert not any(r['controls_lacking_visible_or_accessible_label'] for r in rows)
 print([(r['screen'],r['visible_small_controls']) for r in rows])
 b.close()
