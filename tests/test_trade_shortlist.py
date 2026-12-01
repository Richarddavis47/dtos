"""Authenticated shortlist writes and responsive read-only reopening."""
from contextlib import closing
from copy import deepcopy
import os
from pathlib import Path
import unittest

from playwright.sync_api import sync_playwright

from routes.trade_shortlist import create_trade_shortlist_router
from tests import test_offer_comparison_browser as comparison
from tools.validation.browser_runtime import launch_chromium


class TradeShortlistTests(unittest.TestCase):
    def test_save_reopen_and_remove_across_sessions(self):
        import dtos_app

        cases = comparison.OfferComparisonBrowserTests()
        self.addCleanup(cases.doCleanups)
        source, helper, fixture = cases.fixture()
        editor = fixture.editor
        editor.app.include_router(create_trade_shortlist_router(store=lambda: editor.store, page=dtos_app.page))

        engine = self.enterContext(sync_playwright())
        browser = launch_chromium(engine, headless=True)
        self.addCleanup(browser.close)
        first, _, _, _, _ = helper.page(browser, fixture, 320, 432)
        helper.ready(first, '/trades/trade-for?front_office=1&asset_id=d&choose_target=1')
        first.select_option('#trade-strategy', 'WIN NOW')
        first.locator('[data-side=sent]').click()
        first.locator('#trade-sent-board button[data-asset-id="2028-R1-3"]').click()
        first.locator('#trade-sent-board button[data-asset-id=a]').click()
        with first.expect_response(lambda r: r.url.endswith('/api/trades/evaluate')) as response:
            first.locator('#trade-run').click()
        self.assertEqual(response.value.status, 200)
        before = deepcopy(helper.draft(first)['currentProposal'])
        with first.expect_response(lambda r: r.url.endswith('/api/trade-shortlist')) as response:
            first.get_by_role('button', name='Save to Trade shortlist').click()
        self.assertEqual(response.value.status, 201)
        first.get_by_role('link', name='Open Trade shortlist').wait_for()
        with closing(editor.store.connect()) as db:
            identifier = db.execute('SELECT offer_id FROM account_trade_shortlist').fetchone()['offer_id']
        self.assertEqual(helper.draft(first)['currentProposal'], before)
        record_path = '/api/trade-shortlist/' + identifier
        first.close()

        editor.use_account('account-b')
        self.assertEqual(editor.client.get(record_path).status_code, 404)
        self.assertIn('No saved offers', editor.client.get('/front-offices/shortlist').text)
        editor.use_account('account-a')
        editor.store.upsert_membership('account-a', {'league_id': 'league-2', 'season': '2026'},
                                       'account-a', 1, 'Second league', 'active')
        editor.store.activate('account-a', 'league-2')
        self.assertEqual(editor.client.get(record_path).status_code, 404)
        editor.store.activate('account-a', 'league-1')
        editor.tokens['account-a'] = editor.service.new_session('account-a')
        editor.use_account('account-a')
        persisted = editor.client.get(record_path).json()
        self.assertEqual(persisted['snapshot']['proposal']['assets_sent'], ['2028-R1-3', 'a'])
        self.assertNotIn('binding', persisted['snapshot']['context']['identity'])
        self.assertEqual(editor.client.post('/api/trade-shortlist', json=persisted['snapshot'],
                                            headers={'X-CSRF-Token': 'wrong'}).status_code, 403)

        page, requests, _, _, errors = helper.page(browser, fixture, 390, 844)
        target_url = '/trades/trade-for?front_office=1&shortlist=' + identifier
        helper.ready(page, target_url)
        panel = page.locator('#trade-comparison')
        panel.get_by_role('heading', name='Compare with keeping your roster').wait_for()
        self.assertEqual(helper.draft(page)['currentProposal']['sent'], [])
        self.assertFalse(any(r[0] == 'POST' for r in requests))
        page.get_by_role('button', name='Load exact draft to reevaluate').click()
        self.assertEqual(helper.draft(page)['currentProposal']['sent'], ['2028-R1-3', 'a'])
        self.assertFalse(any(r[0] == 'POST' for r in requests))
        with page.expect_response(lambda r: r.url.endswith('/api/trades/evaluate')) as response:
            page.locator('#trade-run').click()
        self.assertEqual(response.value.status, 200)
        self.assertEqual(editor.client.get(record_path).json(), persisted)
        self.assertEqual(editor.post('mode', mode='neutral').status_code, 200)
        helper.ready(page, target_url)
        page.get_by_text('Valuation mode or method differs from the evaluation.').wait_for()
        self.assertNotIn('Saved asset protections changed', page.locator('body').inner_text())
        self.assertEqual(editor.post('preferences', asset_id='player:a', preferences={'protect': True}).status_code, 200)
        requests.clear()

        # A later session sees the recorded result and why it needs reevaluation.
        outgoing = next(p for p in editor.data['teams'][1]['players'] if p['id'] == 'd')
        editor.data['teams'][1]['players'].remove(outgoing)
        editor.data['teams'][0]['players'].append(outgoing)
        for row in source.rows:
            if row['player_id'] == 'a':
                row['stats'] = {'pass_yd': 21}
        source.publish(fixture)

        for width, height in ((320, 432), (390, 844)):
            page.set_viewport_size(dict(width=width, height=height))
            page.goto(helper.origin + '/front-offices/shortlist')
            self.assertIn('Evaluated', page.locator('.shortlist-offer').inner_text())
            page.get_by_text('Original assessment breakdown').press('Enter')
            self.assertIn('2028-R1-3', page.locator('.shortlist-offer').inner_text())
            self.assertEqual(page.evaluate('document.documentElement.scrollWidth'), width)
            if folder := os.environ.get('DTOS_SHORTLIST_EVIDENCE'):
                page.screenshot(path=str(Path(folder) / f'shortlist-{width}.png'), full_page=True)
            action = page.get_by_role('button', name='Remove saved offer')
            self.assertTrue(action.evaluate("""element => {
                element.scrollIntoView({block: 'center'});
                const box = element.getBoundingClientRect();
                return element.contains(document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2));
            }"""))
            if folder:
                page.screenshot(path=str(Path(folder) / f'shortlist-actions-{width}.png'))
        page.get_by_role('link', name='Open in Trade For comparison').click()
        panel = page.locator('#trade-comparison')
        panel.get_by_role('heading', name='Compare with keeping your roster').wait_for()
        self.assertIn('no longer tradeable', page.locator('body').inner_text())
        self.assertIn('projection basis changed', page.locator('body').inner_text())
        self.assertIn('Saved asset protections changed since evaluation', page.locator('body').inner_text())
        self.assertTrue(page.get_by_role('button', name='Load exact draft to reevaluate').is_disabled())
        self.assertIn('Original evaluation · NOT REVALIDATED', page.locator('body').inner_text())
        self.assertFalse(any(r[0] == 'POST' and r[1].startswith('/api/trades/') for r in requests))
        self.assertFalse(errors, errors)

        page.goto(helper.origin + '/front-offices/shortlist')
        page.get_by_role('button', name='Remove saved offer').click()
        page.get_by_text('No saved offers in this league.', exact=False).wait_for()
        self.assertEqual(editor.client.get(record_path).status_code, 404)
