import json
from pathlib import Path
from tests.test_personal_rankings_partial import PartialTradeHTTPTests
from tests.test_personal_trade_browser import PersonalTradeBrowserTests
from playwright.sync_api import sync_playwright
from tools.validation.browser_runtime import launch_chromium
h=PersonalTradeBrowserTests()
f=PartialTradeHTTPTests()
f.setUp()
try:
    editor=f.f.editor
    t=f.f.fixture
    before=t.trade('custom',endpoint='calculate').json()
    print('INITIAL',before['personal']['sent']['total'],before['market']['sent']['total'])
    f.missing()
    state=editor.client.get('/api/trades/workspace').json()['personalization']
    print('PARTIAL',state['values'],state.get('price_gaps'))
    print('CALC',t.trade('custom',endpoint='calculate',assets_received=['c']).json()['personal'].get('unavailable_reason'))
    print('TRADE FOR',t.trade('custom',endpoint='generate',workflow='trade_for',asset_id='c',partner_roster_id=0).json().get('quiet_state'))
    with sync_playwright() as pw:
        browser=launch_chromium(pw,headless=True)
        try:
            page,records,errors=h.page(browser,t,390,844)
            page.goto('http://testserver/trades/calculator')
            page.locator('#trade-valuation-mode').wait_for()
            page.locator('#trade-partner').select_option('2')
            if not page.locator('#trade-received-board').is_visible():
                page.locator('[data-side="received"]').click()
            page.locator('#trade-received-board button[data-asset-id="c"]').click()
            print('ONE SIDE',page.locator('#trade-balance').inner_text())
            print('ROWS',page.locator('#calculator-received').inner_text()[:260])
            page.locator('#trade-balance').screenshot(path='/output/one-side.png')
            print('AUTOMATIC_REQUESTS',len(records),'ERRORS',errors)
        finally:browser.close()
finally:f.doCleanups()
