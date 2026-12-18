from hashlib import sha256
from pathlib import Path
from urllib.parse import urlparse
import json
from playwright.sync_api import sync_playwright
from tools.validation.browser_runtime import launch_chromium

root=Path(__file__).resolve().parent
widths=(320,375,390,1280)
receipt=[]
for phase in ('before','after'):
    path=root/phase
    source=root/'baseline' if phase=='before' else Path('/workspace/dtos')
    facts=json.loads((path/'result.json').read_text())
    with sync_playwright() as engine:
        browser=launch_chromium(engine,headless=True)
        try:
            for width in widths:
                with browser.new_context(viewport={'width':width,'height':844},has_touch=width<600) as context:
                    def transport(route):
                        parsed=urlparse(route.request.url)
                        if parsed.netloc!='dtos-fixture.test':
                            route.abort()
                            return
                        if parsed.path=='/players/11563':
                            route.fulfill(path=path/'player.html',content_type='text/html')
                        elif parsed.path.startswith('/static/') and parsed.path.endswith('.css'):
                            style=source/parsed.path.removeprefix('/')
                            if style.is_file():
                                route.fulfill(path=style,content_type='text/css')
                            else:
                                route.fulfill(status=404)
                        else:
                            route.fulfill(status=404)
                    context.route('**/*',transport)
                    page=context.new_page()
                    page.goto('https://dtos-fixture.test/players/11563')
                    if phase=='before':
                        item=page.locator('li').filter(has_text='Liquidity (0–100): Unavailable')
                    else:
                        item=page.locator('[data-trading-ease]')
                    assert item.count() == 1
                    for details in item.locator('xpath=ancestor::details').all():
                        if not details.evaluate('element=>element.open'):
                            details.locator(':scope > summary').press('Enter')
                    assert item.is_visible()
                    item.evaluate('element=>element.scrollIntoView({block:"center"})')
                    boundary=page.evaluate('document.documentElement.scrollWidth')
                    assert boundary<=width+1
                    file=path/f'player-{width}.png'
                    page.screenshot(path=file)
                    receipt.append(dict(phase=phase,viewport=width,horizontal_scroll_width=boundary,
                                       visible_value=item.inner_text(),application_tree=facts['application_tree'],
                                       matched_market_price=facts['market_value'],sha256=sha256(file.read_bytes()).hexdigest()))
        finally:
            browser.close()
(root/'pixel-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt))
