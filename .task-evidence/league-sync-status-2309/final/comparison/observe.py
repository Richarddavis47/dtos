from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from released_fixture import LeagueSyncStatusTests, DAY_TRADERS, SECOND_LEAGUE
from tools.validation.browser_runtime import launch_chromium

f=LeagueSyncStatusTests()
f.setUp()
try:
    with sync_playwright() as pw:
        browser=launch_chromium(pw,headless=True)
        for width in (320,390):
            for league in (DAY_TRADERS,SECOND_LEAGUE):
                f.store.activate(f.identity,league)
                page=browser.new_page(viewport={'width':width,'height':844})
                def respond(route):
                    req=route.request
                    if urlsplit(req.url).hostname!='testserver':
                        return route.fulfill(status=404)
                    result=f.client.request(req.method,req.url,content=req.post_data,
                                        headers={k:v for k,v in req.headers.items() if k!='cookie'})
                    route.fulfill(status=result.status_code,body=result.content,
                                content_type=result.headers.get('content-type','text/html'))
                page.route('**/*',respond)
                for label,path in (('home','/'),('trade','/trades'),('market','/market'),('settings','/settings')):
                    assert page.goto('http://testserver'+path).status==200
                    assert not page.locator('.league-sync-summary').count()
                    if label=='settings':
                        page.locator('#sync-status > summary').click()
                        page.locator('#sync-status').scroll_into_view_if_needed()
                    elif league==DAY_TRADERS:
                        note=page.get_by_text('Refresh is waiting for capacity.',exact=False)
                        assert note.count()==1
                        note.scroll_into_view_if_needed()
                    assert page.evaluate('document.documentElement.scrollWidth')<=width
                    page.screenshot(path=f'/before/{label}-{league}-{width}.png')
                page.close()
        browser.close()
    print('Released baseline: queued warning and covered pages render, with no shared summary.')
finally:
    f.doCleanups()
assert len(list(Path('/before').glob('*.png')))==16
