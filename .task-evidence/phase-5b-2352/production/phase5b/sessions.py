"""Isolated browser contexts backed by the disposable Home router and real session cookies."""
import json
from pathlib import Path
from tests.test_home_visit_review import HomeVisitReviewTests, sync_playwright, launch_chromium
t=HomeVisitReviewTests();t.setUp()
events=[]
try:
 t.tokens['second'],_=t.service.new_session(t.ids['alpha'])
 assert len(set(t.tokens.values()))==3
 with sync_playwright() as pw:
  b=launch_chromium(pw,headless=True)
  def new(name):
   ctx=b.new_context(has_touch=True,viewport={'width':375,'height':667})
   ctx.add_cookies([dict(name='dtos_session',value=t.tokens[name],url='http://testserver',httpOnly=True)])
   def route(r):
    req=r.request
    if not req.url.startswith('http://testserver/'):return r.abort()
    h=req.all_headers()
    resp=t.client.request(req.method, req.url,content=req.post_data_buffer,headers={k:v for k,v in h.items() if k in ('content-type','origin','cookie')},follow_redirects=False)
    if req.resource_type=='document':events.append((name,req.method,resp.status_code))
    r.fulfill(status=resp.status_code,body=resp.content,headers={k:v for k,v in resp.headers.items() if k.lower() in ('content-type','location','cache-control')})
   ctx.route('**/*',route)
   page=ctx.new_page();page.set_default_timeout(4000)
   page.goto('http://testserver/')
   return page
  def panel(page):return page.locator('#home-what-changed')
  def check(page,s):assert s in panel(page).inner_text(),panel(page).inner_text()[:300]
  def submit(page,action):
   with page.expect_navigation(), page.expect_response(lambda r:r.request.method=='POST'):
    panel(page).get_by_role('button',name=action).tap()
   page.wait_for_load_state()
  a=new('alpha');c=new('second');other=new('beta')
  for p in [a,c,other]:check(p,'Start tracking changes')
  assert not t.checkpoint()
  submit(a,'Start tracking changes');c.reload();check(c,'Since your review')
  baseline=t.checkpoint()
  t.update()['players']['101']['injury_status']='Out'
  a.reload();c.reload()
  for p in [a,c]:check(p,'availability changed')
  panel(c).get_by_role('link',name='Check player availability').tap()
  c.wait_for_url('**/players/101?*');c.go_back();c.reload();check(c,'availability changed')
  assert baseline==t.checkpoint()
  submit(a,'Mark changes reviewed');assert baseline!=t.checkpoint()
  fresh=t.checkpoint();submit(c,'Mark changes reviewed')
  assert ('second','POST',409) in events and fresh==t.checkpoint()
  c.goto('http://testserver/');check(c,'Since your review');assert 'availability changed' not in panel(c).inner_text()
  other.reload();check(other,'Start tracking changes')
  t.store.activate(t.ids['alpha'],'200');a.reload();check(a,'Start tracking changes');assert t.checkpoint() is None
  t.store.activate(t.ids['alpha'],'100');a.reload();check(a,'Since your review');assert t.checkpoint()==fresh
  t.store.revoke_session(t.tokens['second']);c.reload();assert not panel(c).count()
  a.reload();check(a,'Since your review')
  assert [e[2] for e in events if e[1]=='POST']==[303,303,409]
  b.close()
  print(json.dumps(dict(events=events,contexts=3,accounts=2,leagues=2,review_preserved=True,revoked_session_blocked=True)))
finally:t.doCleanups()
