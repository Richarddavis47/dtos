"""Compare released and final application bytes against the same disposable replay."""
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import json
import unittest

from playwright.sync_api import sync_playwright
from tests.test_history_followthrough import FollowThroughFixture, PICK, source
from tools.validation.browser_runtime import launch_chromium

target = Path('/output')
case = unittest.TestCase()
f = FollowThroughFixture(case)
data = f.data[source.DAY]
row = next(row for row in data['teams'] if row['roster_id'] == 7)
row['team_name'] = 'Fixture renamed after the draft'
facts = deepcopy(f.facts)
facts['transactions']['3'] = []
f.source.publish(facts)

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass
    def do_GET(self):
        response = f.client.get(self.path, follow_redirects=False)
        if response.status_code == 404 and self.path.startswith('/static/'):
            response = f.static.get(self.path)
        self.send_response(response.status_code)
        for key, value in response.headers.items():
            if key in {'content-type', 'cache-control', 'location'}:
                self.send_header(key, value)
        self.end_headers()
        try:
            self.wfile.write(response.content)
        except (BrokenPipeError, ConnectionResetError):
            pass

server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
thread = Thread(target=server.serve_forever, daemon=True)
thread.start()
evidence=[]
paths={'pick': ('/picks/'+PICK, '.pick-dossier'), 'empty': ('/transactions?scope=current_season&week=3', '.tx-table-wrap, .tx-archive-table'),
       'unqueried': ('/transactions?scope=current_season&week=2', '.tx-table-wrap, .tx-archive-table')}
try:
    with sync_playwright() as engine:
        browser = launch_chromium(engine, headless=True)
        for width,height in ((320,432),(390,844),(1280,900)):
            page = browser.new_page(viewport=dict(width=width,height=height))
            for label,(path,selector) in paths.items():
                result = page.goto(f'http://127.0.0.1:{server.server_port}'+path)
                assert result and result.status==200
                page.wait_for_load_state('networkidle')
                hit=page.locator(selector).first
                hit.wait_for()
                if width <= 390:
                    title = page.locator('.pick-dossier > h2') if label == 'pick' else page.get_by_role('heading', name='Historical Archive', exact=True)
                    title.evaluate('element => window.scrollTo(0, window.scrollY + element.getBoundingClientRect().top - 16)')
                overflow=page.evaluate('document.documentElement.scrollWidth > innerWidth')
                assert not overflow,(label,width)
                page.screenshot(path=str(target/f'{label}-{width}.png'))
                evidence.append(dict(scenario=label,width=width,overflow=overflow,text=page.locator('main').inner_text()))
            page.close()
        browser.close()
finally:
    server.shutdown()
    server.server_close()
    thread.join(3)
    case.doCleanups()
(target/'display.json').write_text(json.dumps(evidence,indent=2)+'\n')
