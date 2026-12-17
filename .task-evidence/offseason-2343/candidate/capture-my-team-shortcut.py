"""Show the single existing planning shortcut beside the preserved outlook."""
import json
from pathlib import Path
from subprocess import check_output

from playwright.sync_api import sync_playwright
from tests.test_market_opportunities import AccountJourneys
from tools.validation.browser_runtime import launch_chromium

base=Path(__file__).resolve().parent
source=json.loads((base/'source.json').read_text())
assert check_output(['git','rev-parse','HEAD'],text=True).strip()==source['candidate']
out=base/'my-team-shortcut'
out.mkdir(exist_ok=True)
fixture=AccountJourneys()
observations=[]
try:
    helper, f=fixture.fixture(True)
    with sync_playwright() as p:
        browser=launch_chromium(p,headless=True)
        try:
            page, requests, _, _, errors=helper.page(browser,f,320,680)
            page.goto(helper.origin+'/teams/1')
            section=page.locator('#my-team-outlook')
            assert section.count()==1
            link=page.get_by_role('link',name='Offseason Plan',exact=True)
            assert link.count()==1
            for width,height in [(320,680),(390,844),(430,850),(1280,900)]:
                page.set_viewport_size({'width':width,'height':height})
                link.evaluate('e=>e.scrollIntoView({block:"center",behavior:"instant"})')
                assert page.evaluate('document.documentElement.scrollWidth') <= width
                box=link.bounding_box()
                assert box and box['y']>=0 and box['y']+box['height']<height-50
                path=out/f'original-{width}.png'
                page.screenshot(path=str(path))
                observations.append(dict(width=width,height=height,screenshot=path.name,link_rectangle=box,links=link.count()))
            with page.expect_navigation():
                link.press('Enter')
            assert page.get_by_role('heading',name='Offseason overview').count()==1
            assert not [r for r in requests if r[0]=='POST'] and not errors
        finally:
            browser.close()
finally:
    fixture.doCleanups()
(out/'original.json').write_text(json.dumps(dict(source=source,method='Disposable account, authenticated Chromium HTTP', observations=observations, physical_safari=False),indent=2)+'\n')
