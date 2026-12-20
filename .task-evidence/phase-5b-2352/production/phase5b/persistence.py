import json,secrets
from playwright.sync_api import sync_playwright
from tools.validation.browser_runtime import launch_chromium
from tests.test_personal_trade_browser import PersonalTradeBrowserTests
from tests.test_accounts_v11059 import AccountFoundationTests
from urllib.parse import urlparse
def page(b,client,token):
 ctx=b.new_context(viewport={'width':390,'height':640})
 ctx.add_cookies([dict(name='dtos_session',value=token,url='http://testserver',httpOnly=True)])
 p=ctx.new_page();p.set_default_timeout(7000)
 def send(route):
  req=route.request
  if urlparse(req.url).netloc!='testserver':return route.abort()
  headers={k:v for k,v in req.all_headers().items() if k in ('origin','content-type','cookie','x-csrf-token','accept')}
  r=client.request(req.method,req.url,content=req.post_data_buffer,headers=headers,follow_redirects=False)
  route.fulfill(status=r.status_code,headers={k:v for k,v in r.headers.items() if k not in ('content-length','transfer-encoding','content-encoding','connection')},body=r.content)
 p.route('**/*',send)
 return p
with sync_playwright() as pw:
 b=launch_chromium(pw,headless=True)
 x=PersonalTradeBrowserTests();f=x.fixture()
 try:
  t=f.editor
  one=page(b,t.client,t.tokens['account-a'][0]);second=page(b,t.client,t.service.new_session('account-a')[0]);other=page(b,t.client,t.tokens['account-b'][0])
  x.edit_rankings_in_browser(one)
  one.reload()
  for p in [one,second,other]:
   p.goto('http://testserver/account/my-dtos')
   if p==other:
    p.get_by_role('button',name='Create Custom Rankings',exact=True).wait_for()
   else:
    p.wait_for_function("document.querySelector('.personal-row')?.dataset.assetId==='player:a'")
    assert 'Personal 500' in p.locator('.personal-row').first.inner_text()
  print(json.dumps(dict(rank=1,custom=500,contexts=3,other_unmodified=True)),flush=True)
 finally:f.doCleanups()
 a=AccountFoundationTests();a.setUp()
 try:
  client=a._client()
  password=secrets.token_urlsafe(18)
  uid,_=a.service.create_account('customer.trial','Example',password)
  a.store.link_sleeper(uid,sleeper_user_id='fixture',username='fixture',display_name='Fixture')
  a.store.upsert_membership(uid,dict(league_id='100',name='League',season='2026'),'fixture',1,'Fixture','active')
  a.store.activate(uid,'100')
  token=secrets.token_urlsafe(30)
  a.store.create_session(account_id=uid,token=token,session_id=secrets.token_hex(10),csrf_token=secrets.token_hex(16),ttl_hours=-1)
  assert not a.store.context_for_session(token)
  p=page(b,client,token)
  p.goto('http://testserver/')
  print('expired',urlparse(p.url).path,flush=True)
  assert urlparse(p.url).path=='/account/sign-in'
  p.goto('http://testserver/account/sign-in')
  p.locator('[name=username]').fill('customer.trial');p.locator('[name=password]').fill(password)
  with p.expect_navigation():p.locator('[name=password]').press('Enter')
  renewed=next(c['value'] for c in p.context.cookies() if c['name']=='dtos_session')
  assert renewed!=token and a.store.context_for_session(renewed).account_id==uid
  assert p.goto('http://testserver/').status==200 and 'private' in p.locator('body').inner_text()
  print(json.dumps(dict(expired=True,reauthenticated=True)))
 finally:a.tearDown();b.close()
