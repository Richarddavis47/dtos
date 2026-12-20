"""Full technical evidence stays selectable and viewport-bounded in Chromium."""
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright

from app_metadata import VERSION
from routes.draft import create_draft_router
from routes.market import create_market_router
from routes.transactions import create_transactions_router
from src.core.asset_market import AssetMarketCache
from src.core.data_platform import data_platform
from src.core.data_platform.storage import SnapshotWarehouse
from src.core.historical_memory.store import HistoricalStore
from src.ui.intelligence_presentation import technical_details
from tests.test_canonical_asset_facts import facts_fixture
from tests.test_market_render_cache import _Cache
from tools.validation.browser_runtime import launch_chromium


LONG_BRAIN = VERSION + ':' + 'a' * 64 + ':' + 'b' * 20
LONG_HASH = '0123456789abcdef' * 16
WIDTHS = (320, 375, 390, 1280, 1440)


class TechnicalDetailsBrowserTests(unittest.TestCase):
    def browse(self, pages, inspect):
        styles = {p.name: p.read_text() for p in Path('static/css').glob('*.css')}
        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                for width in WIDTHS:
                    for path in pages:
                        # These are independent prepared-page checks, not a return
                        # journey. Isolate focus, selection and native input state
                        # after each page's wheel/keyboard/touch gestures. Actual
                        # navigation continuity has separate normal-entry controls.
                        with browser.new_context(viewport={'width': width, 'height': 900}, has_touch=width < 600) as context:
                            def transport(route):
                                from urllib.parse import urlsplit
                                url = urlsplit(route.request.url)
                                key = url.path + ('?' + url.query if url.query else '')
                                if key in pages:
                                    route.fulfill(content_type='text/html', body=pages[key])
                                elif url.path.endswith('.css'):
                                    route.fulfill(content_type='text/css', body=styles.get(Path(url.path).name, ''))
                                else:
                                    route.fulfill(status=404)
                            context.route('**/*', transport)
                            page = context.new_page()
                            with self.subTest(width=width, route=path):
                                page.goto('https://dtos.test' + path)
                                inspect(page, width)
            finally:
                browser.close()

    def assert_bounded(self, page, width):
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width + 1)
        self.assertLessEqual(page.evaluate('document.body.scrollWidth'), width + 1)

    def open_ancestors(self, page, child):
        # Walk actual closed controls outer-to-inner; never mutate `open` in JS.
        # Keep locator membership stable as Enter changes the open attribute.
        for ancestor in child.locator('xpath=ancestor::details').all():
            if ancestor.evaluate('el=>el.open'):
                continue
            summary = ancestor.locator(':scope > summary')
            page.keyboard.press('Tab')
            summary.focus()
            summary.press('Enter')
            self.assertTrue(ancestor.evaluate('el=>el.open'))

    def assert_selectable(self, code):
        expected = code.text_content()
        selected = code.evaluate('''el => {
            const range=document.createRange(); range.selectNodeContents(el);
            const selection=getSelection(); selection.removeAllRanges(); selection.addRange(range);
            return selection.toString();
        }''')
        self.assertEqual(selected, expected)
        self.assertNotEqual(code.evaluate('el=>getComputedStyle(el).userSelect'), 'none')

    def test_real_market_and_player_disclosures_closed_and_open(self):
        import dtos_app
        data = facts_fixture()
        data['players']['11563'] = {'full_name': 'Bo Nix', 'position': 'QB', 'team': 'DEN', 'status': 'Active'}
        async def fresh():
            pass
        with tempfile.TemporaryDirectory() as folder:
            store = HistoricalStore(Path(folder) / 'history.sqlite3')
            cache = AssetMarketCache()
            try:
                market = cache.get(data, {'data': data}, store, 'league-1')
                original = market.detail
                def detail(*args, **kwargs):
                    row = original(*args, **kwargs)
                    # Exercise a production-shaped unbroken diagnostic value;
                    # pricing, ownership and canonical fact payloads are untouched.
                    row['recommendation']['brain_snapshot_id'] = LONG_BRAIN
                    return row
                market.detail = detail
                app = FastAPI()
                app.include_router(create_market_router(require_data=lambda: data, state={'data': data},
                    league_id='league-1', page=lambda title, body: dtos_app.page(title, body)))
                app.include_router(create_transactions_router(ensure_fresh=fresh, require_data=lambda: data,
                    refresh_transactions=fresh, state={}, page=lambda title, body: dtos_app.page(title, body)))
                with patch('routes.market.asset_market_cache', _Cache(market)), \
                        patch.object(data_platform, 'warehouse', SnapshotWarehouse()), TestClient(app) as client:
                    paths = ('/market?selected=player:10225', '/market?selected=player:4984', '/players/10225',
                             '/players/11563', '/market?selected=player:11563&sort=liquidity')
                    pages = {}
                    for path in paths:
                        response = client.get(path)
                        self.assertEqual(response.status_code, 200)
                        pages[path] = response.text
                def inspect(page, width):
                    # The outer evidence sections are now deliberate disclosure,
                    # not visible primary content. Exercise their real controls.
                    for label in ('Valuation and source evidence', 'Valuation, fit and source evidence', 'Observed trends and comparison details'):
                        control = page.get_by_text(label, exact=True)
                        if control.count():
                            control.click()
                    evidence_labels = (('Market and player sources',) if '/players/' in page.url
                                       else ('Saved evidence coverage', 'Full market evidence table'))
                    self.assert_bounded(page, width)
                    ease = page.locator('[data-trading-ease]')
                    self.assertTrue(ease.is_visible())
                    self.assertIn('DTOS has no validated score for how easily this asset can be traded.', ease.inner_text())
                    self.assertIn('No completed trade for this asset appears in saved league history', page.locator('body').inner_text())
                    if 'sort=liquidity' in page.url:
                        evidence = page.locator('#selected-asset').inner_text()
                        self.assertNotIn('Canonical Brain', evidence)
                        self.assertNotIn('Missing evidence: None reported', evidence)
                        self.assertIn('Linked for history lookup', evidence)
                        self.assertIn('DTOS never makes trades or roster moves for you', evidence)
                        self.assertRegex(evidence, r'confidence in this advice [0-9]+/100')
                        self.assertIn('data coverage', evidence)
                        self.assertIn('whether a trade will succeed', evidence)
                        self.assertTrue(page.locator('option[value="liquidity"]').is_disabled())
                        filters = page.get_by_text('Ownership and sorting', exact=False)
                        filters.click()
                        self.assertTrue(page.get_by_text('Ease of trading has no scores.', exact=False).is_visible())
                    if (folder := os.getenv('DTOS_EASE_SCREENSHOTS')) and '11563' in page.url:
                        directory = Path(folder)
                        directory.mkdir(parents=True, exist_ok=True)
                        ease.scroll_into_view_if_needed()
                        label = 'player' if '/players/' in page.url else 'market'
                        page.screenshot(path=directory / f'{label}-{width}.png')
                    for label in evidence_labels:
                        summary = page.locator('summary').filter(has_text=label)
                        self.assertEqual(summary.count(), 1)
                        disclosure = summary.locator('..')
                        self.assertFalse(disclosure.evaluate('el=>el.open'))
                        self.open_ancestors(page, disclosure)
                        summary.click()
                        self.assertTrue(disclosure.evaluate('el=>el.open'))
                        self.assert_bounded(page, width)
                    for disclosure in page.locator('.market-fact details').all():
                        self.open_ancestors(page, disclosure)
                        if not disclosure.evaluate('el=>el.open'):
                            summary = disclosure.locator(':scope > summary')
                            page.keyboard.press('Tab')
                            summary.focus()
                            summary.press('Enter')
                        self.assertTrue(disclosure.evaluate('el=>el.open'))
                    self.assert_bounded(page, width)
                    for code in page.locator('.technical-details code, .market-fact code').all():
                        self.assert_selectable(code)
                        self.assertLessEqual(code.evaluate('el=>el.getBoundingClientRect().right'), width + 1)
                    if page.locator('#selected-asset').count():
                        self.assertNotIn(LONG_BRAIN, page.locator('body').inner_text())
                        self.assertNotIn('Source generation:', page.locator('body').inner_text())
                        # Wide evidence tables retain local scroll, including at 320px.
                        table_wrap = page.get_by_role('region', name='Full Market evidence')
                        self.assertEqual(table_wrap.evaluate('el=>getComputedStyle(el).overflowX'), 'auto')
                        table = table_wrap.locator('table')
                        self.assertEqual(table.evaluate('el=>getComputedStyle(el).overflowWrap'), 'normal')
                        columns = table.locator('th').evaluate_all('''cells=>cells.map(el=>{
                            const style=getComputedStyle(el), canvas=document.createElement('canvas');
                            const ctx=canvas.getContext('2d'); ctx.font=style.font;
                            return {text:el.textContent, width:el.getBoundingClientRect().width,
                                minimum:ctx.measureText(el.textContent).width+parseFloat(style.paddingLeft)+parseFloat(style.paddingRight)};
                        })''')
                        for column in columns:
                            self.assertGreaterEqual(column['width'] + 1, column['minimum'], column['text'])
                        for cell in table.locator('td').all():
                            if cell.text_content().strip().replace(',', '').isdigit():
                                self.assertEqual(cell.evaluate('el=>getComputedStyle(el).overflowWrap'), 'normal')
                        if width < 600:
                            self.assertGreater(table_wrap.evaluate('el=>el.scrollWidth'), table_wrap.evaluate('el=>el.clientWidth'))
                            table_wrap.scroll_into_view_if_needed()
                            target = table_wrap.element_handle()
                            # Chromium may still animate a wheel or keyboard scroll
                            # after its first nonzero offset. Start each input at rest.
                            mark_scroll_end = '''el=>{
                                el.testScrollEnded = false;
                                el.addEventListener('scrollend', ()=>{el.testScrollEnded = true}, {once:true});
                            }'''
                            scroll_finished = '(el)=>el.testScrollEnded && el.scrollLeft>0'
                            reset_scroll = '''el=>new Promise(resolve=>{
                                el.addEventListener('scrollend', ()=>resolve(), {once:true});
                                el.scrollTo({left:0, behavior:'instant'});
                            })'''
                            table_wrap.hover()
                            table_wrap.evaluate(mark_scroll_end)
                            page.mouse.wheel(180, 0)
                            page.wait_for_function(scroll_finished, arg=target)
                            table_wrap.evaluate(reset_scroll)
                            table_wrap.focus()
                            self.assertEqual(table_wrap.evaluate('el=>el.scrollLeft'), 0)
                            table_wrap.evaluate(mark_scroll_end)
                            page.keyboard.press('ArrowRight')
                            page.wait_for_function(scroll_finished, arg=target)
                            table_wrap.evaluate(reset_scroll)
                            self.assertEqual(table_wrap.evaluate('el=>el.scrollLeft'), 0)
                            bounds = table_wrap.bounding_box()
                            session = page.context.new_cdp_session(page)
                            x = bounds['x'] + bounds['width'] * 0.8
                            y = (max(0, bounds['y']) + min(900, bounds['y'] + bounds['height'])) / 2
                            session.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]})
                            for distance in (25, 50, 75, 100, 125, 150):
                                session.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x-distance, 'y': y}]})
                            session.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
                            page.wait_for_function('(el)=>el.scrollLeft>0', arg=target)
                            session.detach()
                        else:
                            self.assertLessEqual(table_wrap.evaluate('el=>el.scrollWidth'), table_wrap.evaluate('el=>el.clientWidth') + 1)
                        print(f'Market evidence responsive Chromium: viewport={width}, table={table.evaluate("el=>el.getBoundingClientRect().width")}, container={table_wrap.evaluate("el=>el.clientWidth")}, readable/local scroll PASS')
                        self.assert_bounded(page, width)
                    print(f'Technical Details responsive Chromium: viewport={width}, page={page.evaluate("document.documentElement.scrollWidth")}, closed/open PASS')
                self.browse(pages, inspect)
            finally:
                cache.wait_for_background()
                cache.clear()

    def test_shared_definition_list_long_hash_and_short_values(self):
        import dtos_app
        rows = (('Brain snapshot', LONG_BRAIN), ('Source generation', 'f' * 64),
                ('Source identity / fingerprint', LONG_HASH), ('Model', '5.1'), ('Status', 'Available'))
        # Same helper/class used by dossier career evidence, GM profiles and pick identity.
        html = dtos_app.page('Technical evidence', '<section class="card">'
            + technical_details(rows) + '</section>')
        if not isinstance(html, str):
            html = html.body.decode()
        def inspect(page, width):
            self.assert_bounded(page, width)
            details = page.locator('.technical-details')
            details.locator('summary').click()
            self.assert_bounded(page, width)
            self.assertEqual(page.locator('dt').all_text_contents(), [label for label, _ in rows])
            self.assertEqual(page.locator('dd code').all_text_contents(), [value for _, value in rows])
            for code in page.locator('dd code').all():
                code.scroll_into_view_if_needed()
                self.assert_selectable(code)
                bounds = code.bounding_box()
                self.assertGreaterEqual(bounds['x'], 0)
                self.assertLessEqual(bounds['x'] + bounds['width'], width + 1)
            details.locator('summary').click()
            self.assert_bounded(page, width)
        self.browse({'/technical': html}, inspect)

    def test_shared_pick_evidence_table_preserves_words(self):
        import dtos_app
        data = facts_fixture()
        data['traded_picks'] = [{'season': '2028', 'round': 1, 'roster_id': 1, 'owner_id': 2}]
        async def fresh():
            pass
        app = FastAPI()
        app.include_router(create_draft_router(ensure_fresh=fresh, require_data=lambda: data,
            page=lambda title, body: dtos_app.page(title, body)))
        with TestClient(app) as client:
            response = client.get('/picks')
            self.assertEqual(response.status_code, 200)
        def inspect(page, width):
            self.assert_bounded(page, width)
            page.get_by_text('Compare all pick evidence', exact=True).click()
            self.assert_bounded(page, width)
            table = page.locator('.technical-details table')
            self.assertEqual(table.evaluate('el=>getComputedStyle(el).overflowWrap'), 'normal')
            for cell in table.locator('th,td').all():
                self.assertEqual(cell.evaluate('el=>getComputedStyle(el).wordBreak'), 'normal')
            wrapper = table.locator('..')
            if width < 600:
                self.assertGreater(wrapper.evaluate('el=>el.scrollWidth'), wrapper.evaluate('el=>el.clientWidth'))
                wrapper.evaluate('el=>el.scrollLeft=el.scrollWidth')
                self.assertGreater(wrapper.evaluate('el=>el.scrollLeft'), 0)
                self.assert_bounded(page, width)
        self.browse({'/picks': response.text}, inspect)
