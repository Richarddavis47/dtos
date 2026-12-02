"""Replay a stale Home publication and selected-scope diagnostics in Chromium."""
from datetime import datetime, timezone
from pathlib import Path
import json
import os
from unittest.mock import AsyncMock

from playwright.sync_api import sync_playwright
from tools.validation.browser_runtime import launch_chromium
from tests.test_roster_diagnostic_http import DiagnosticHTTPTests
from routes.settings import create_settings_router
from src.core.history_context.transaction_periods import current_period_metadata, record_period
import dtos_app

baseline = os.environ['EVIDENCE_VARIANT'] == 'before'
out = Path('/evidence')
receipt = []
stamp = datetime.now(timezone.utc).isoformat()
fixture = DiagnosticHTTPTests()
fixture.setUp()
try:
    fixture.publish(stamp)
    fixture.f.seed()
    trade = fixture.f
    state = trade.f.data
    trade.f.client.get('/teams/1')
    trade.f.client.app.include_router(create_settings_router(
        ensure_fresh=AsyncMock(), require_data=lambda: state, page=dtos_app.page))
    with sync_playwright() as pw:
        browser = launch_chromium(pw, headless=True)
        for width, height in ((320,432),(390,844),(1280,900)):
            page = trade.browser_page(browser,width,height)
            try:
                generated=[]
                page.on('request', lambda request: generated.append(request.url) if '/api/trades/generate' in request.url else None)
                page.route('**/api/trades/home-opportunities?*',
                           lambda route: route.fulfill(status=409,content_type='application/json',body='{"detail":"controlled source revision"}'))
                page.goto('https://dtos.test/',wait_until='domcontentloaded')
                page.locator('#home-brief-details > summary').click()
                title=page.locator('#home-priority h3')
                expected='Team brief couldn’t load' if baseline else 'Team data changed'
                page.get_by_role('heading',name=expected,exact=True).wait_for()
                assert title.inner_text()==expected and not generated
                assert page.locator('#home-opportunity-cards article').count()==0
                assert page.evaluate('document.documentElement.scrollWidth-innerWidth')==0
                page.screenshot(path=str(out/f'home-source-change-{width}.png'),full_page=True)
                receipt.append(dict(screen='Home',width=width,source_status=409,headline=expected,trade_requests=len(generated)))
            finally:
                page.close()
        original = dict(state)
        for scope, positions in (('Superflex',['QB','SUPER_FLEX','FLEX']),('One QB',['QB','RB','WR','FLEX'])):
            state.update(week=9,season='2026',roster_positions=positions,league_settings={},scoring_settings={'pass_td':4,'rec':1})
            state['league'] = dict(original['league'], season='2026')
            state['season_transactions'] = {'9': []}
            state['transaction_acquisition'] = current_period_metadata(state,9,[],stamp)
            state['market_data'] = {'provider_status':{
                'FantasyCalc':{'status':'healthy','records_retrieved':0},
                'DynastyProcess':{'status':'failed','refresh_result':'cached_fallback','reason':'synthetic internal detail'}}}
            if scope=='One QB':
                state['transaction_acquisition']=record_period(state['transaction_acquisition'],9,[],observed_at=stamp,state='failed',retained=True)
            for width,height in ((320,432),(390,844),(1280,900)):
                page=trade.browser_page(browser,width,height)
                try:
                    page.goto('https://dtos.test/settings',wait_until='domcontentloaded')
                    details=page.locator('#sync-status')
                    details.locator('summary').focus()
                    page.keyboard.press('Enter')
                    assert details.evaluate('el=>el.open')
                    table=details.locator('table').last.inner_text()
                    empty='Sleeper returned no transactions for Week 9.' in table
                    failed='The latest Week 9 transaction check failed. Last checked evidence remains available.' in table
                    if baseline:
                        assert not empty and not failed
                    else:
                        assert (empty,failed)==(scope=='Superflex',scope=='One QB')
                        assert '0 records' in table and 'synthetic internal detail' not in table
                    assert page.evaluate('document.documentElement.scrollWidth-innerWidth')<=0
                    page.screenshot(path=str(out/f'settings-{scope.replace(" ","-")}-{width}.png'),full_page=True)
                    receipt.append(dict(screen='Settings',width=width,scope=scope,checked_empty=empty,failed_with_retained=failed))
                finally:
                    page.close()
        browser.close()
finally:
    fixture.doCleanups()
(out/'observations.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))

# Same SQLite evidentiary shape and authenticated route on both app sources.
from dataclasses import asdict, replace
import copy
import tempfile
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.testclient import TestClient
from routes.fois import create_fois_router
from src.core.accounts import AccountService, AccountStore
from src.core.fois.engine import FOISEngine
from src.core.fois.facts import FOISFacts, SeasonResult
from src.core.fois.repository import FOISRepository
from src.core.fois.service import FOISService
from src.platform.account_context import AccountContextMiddleware, SESSION_COOKIE
from tests.test_fois_delta_integrity import forge

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    store = AccountStore(root/'accounts.db')
    accounts = AccountService(store)
    account, _ = accounts.create_account('archive-reader','Archive reader','fixture evidence password')
    store.link_sleeper(account,sleeper_user_id='local-manager',username='archive-reader',display_name='Archive reader')
    store.upsert_membership(account,{'league_id':'A','name':'Fixture','season':'2026'},'local-manager',1,'Fixture franchise','active')
    store.activate(account,'A')
    token, _ = accounts.new_session(account)
    scores = FOISRepository(root/'fois.db')
    score = FOISEngine().evaluate(FOISFacts('A','A:1','local-manager',
        (SeasonResult(2025,9,5,2,league_size=10),),gm_id='local-manager',gm_name='Fixture Manager',tenure_id='A:local-manager'))
    score = replace(score,evidence_integrity_version=None,
                    front_office_evidence={'refs':[{'id':str(n)} for n in range(80)]})
    scores.save(score,'fixture-source')
    before = json.loads(json.dumps(asdict(score)))
    target = copy.deepcopy(before)
    target['front_office_evidence']['object'] = {'123':0}
    with scores._connection() as db:
        envelope = forge(db,before,target,[['set',['front_office_evidence','object'],{}],
                                        ['set',['front_office_evidence','object',123],0]])
        db.execute('UPDATE fois_snapshot_history SET payload=?',(envelope,))
        db.commit()
    app = FastAPI()
    app.add_middleware(AccountContextMiddleware,service=accounts,required=True)
    app.include_router(create_fois_router(service=FOISService(scores),require_data=lambda:{},page=dtos_app.page))
    with TestClient(app,raise_server_exceptions=False) as client, sync_playwright() as pw:
        client.cookies.set(SESSION_COOKIE,token)
        browser = launch_chromium(pw,headless=True)
        path='/fois/gms/local-manager?league_id=A'
        observed = client.get(path)
        assert observed.status_code==(503 if baseline else 200), observed.status_code
        assets = {'/static/css/contextual_navigation.css': 'text/css',
                  '/static/js/contextual_navigation.js': 'text/javascript'}
        def deliver(route):
            request_path = urlsplit(route.request.url).path
            if request_path in assets:
                return route.fulfill(status=200,content_type=assets[request_path],
                                     body=(Path('/app')/request_path.lstrip('/')).read_bytes())
            if request_path=='/fois/gms/local-manager':
                return route.fulfill(status=observed.status_code,content_type=observed.headers['content-type'],body=observed.content)
            return route.fulfill(status=404,body='')
        for width,height in ((320,432),(390,844),(1280,900)):
            page=browser.new_page(viewport={'width':width,'height':height})
            page.route('**/*',deliver)
            page.goto('https://dtos.test'+path)
            content=page.locator('body').inner_text()
            if baseline:
                assert 'invalid retained delta' in content
            else:
                assert 'RETAINED / NOT REVALIDATED' in content
                assert 'Earlier manager grades could not be verified' in content
                assert page.locator('[data-fois-history-count]').count()==0
                assert page.evaluate('document.documentElement.scrollWidth-innerWidth')<=0
            page.screenshot(path=str(out/f'manager-profile-{width}.png'),full_page=True)
            receipt.append(dict(screen='Manager Profile',scope='Disposable account',width=width,source_status=observed.status_code,
                                earlier_grades_shown=False,retained_grade_shown=not baseline))
            page.close()
        browser.close()
(out/'observations.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps(receipt,indent=2))
