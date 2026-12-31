"""Real disposable authenticated routes, source evaluation and contextual Back.

No seeded recommendation, fake admission or provider acquisition. Chromium
touch emulation is not physical iPhone/Safari acceptance.
"""
import json
import os
import re
from pathlib import Path
import subprocess
import tempfile
from unittest import TestCase
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from tools.validation.browser_runtime import launch_chromium
from tests import test_contextual_back as contextual_back
from tests import test_trade_package_adjustment as package_replay


class TradePartnerHistoryBrowserTests(TestCase):
    def fixture(self):
        from routes.history import create_history_router
        from src.core.history_context.store import CanonicalHistoryStore
        from src.core.history_context.season_cache import SleeperSeasonCache
        import dtos_app
        helper = contextual_back.ContextualBackTests()
        self.addCleanup(helper.doCleanups)
        f = helper.fixture()
        directory = self.enterContext(tempfile.TemporaryDirectory())
        cache = SleeperSeasonCache(Path(directory))
        store = CanonicalHistoryStore()
        self.enterContext(patch('src.core.history_context.store.sleeper_season_cache', cache))
        self.enterContext(patch('services.history.historical_store', store))
        self.enterContext(patch('services.history.canonical_history_store', store))
        store.update_current('league-1', f.editor.data)
        f.editor.app.include_router(create_history_router(
            league_id='league-1', page=dtos_app.page, require_data=lambda: f.editor.data,
            league_resolver=lambda: f.editor.data['league']['league_id']))
        return helper, f

    def record(self, name, rows):
        folder = os.environ.get('DTOS_PARTNER_HISTORY_EVIDENCE')
        if folder:
            destination = Path(folder)
            destination.mkdir(parents=True, exist_ok=True)
            identity = {key: subprocess.check_output(command, text=True).strip() for key, command in (
                ('commit', ['git', 'rev-parse', 'HEAD']), ('tree', ['git', 'rev-parse', 'HEAD^{tree}']))}
            (destination / (name + '.json')).write_text(json.dumps({
                **identity, 'source': 'disposable prepared league; real authenticated HTTP and evaluator',
                'physical_safari_tested': False, 'checks': rows}, indent=2) + '\n')

    def round_trip(self, helper, page, requests, path, *, touch=False):
        link = page.locator('#trade-result .tw-partner-history').first
        self.assertEqual(link.inner_text(), 'See franchise trade history')
        self.assertIn('league-1%3Afranchise%3A2', link.get_attribute('href'))
        link.scroll_into_view_if_needed()
        box = link.bounding_box()
        self.assertGreaterEqual(box['height'], 40)
        before_posts = [r for r in requests if r[0] == 'POST']
        if touch:
            cdp = page.context.new_cdp_session(page)
            cdp.send('Emulation.setTouchEmulationEnabled', {'enabled': True})
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': box['x'] + box['width']/2, 'y': box['y'] + box['height']/2}]})
            cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
            cdp.send('Emulation.setTouchEmulationEnabled', {'enabled': False})
            cdp.detach()
        else:
            page.keyboard.press('Tab')
            link.focus()
            self.assertNotEqual(link.evaluate('e=>getComputedStyle(e).outlineStyle'), 'none')
            page.keyboard.press('Enter')
        page.wait_for_url('**/history/team/league-1%3Afranchise%3A2')
        self.assertIn('Completed trade observations', page.locator('body').inner_text())
        self.assertIn('totals are unknown', page.locator('body').inner_text())
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), page.viewport_size['width'])
        folder = os.environ.get('DTOS_PARTNER_HISTORY_EVIDENCE')
        if folder:
            output = Path(folder)
            output.mkdir(parents=True, exist_ok=True)
            stem = path.rsplit('/', 1)[-1] + '-' + str(page.viewport_size['width'])
            page.screenshot(path=str(output / (stem + '-history.png')), full_page=True)
        helper.back(page, path)
        page.wait_for_function("!document.querySelector('#trade-context').textContent.includes('Loading')")
        page.locator('#trade-result .tw-partner-history').first.wait_for()
        self.assertEqual([r for r in requests if r[0] == 'POST'], before_posts)
        if folder:
            page.screenshot(path=str(output / (stem + '-returned.png')), full_page=True)
        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), page.viewport_size['width'])

    def test_manual_evaluation_keeps_visible_recorded_asset_prices(self):
        helper, fixture = self.fixture()
        replay = package_replay.TradePackageAdjustmentTests()
        replay.setUp()
        self.addCleanup(replay.doCleanups)
        fixture.editor.data.clear()
        fixture.editor.data.update(replay.data)
        fixture.capital.reader = replay.projections
        self.enterContext(patch('services.trade_intelligence._trade_projection_service',
                                return_value=replay.projections))
        self.enterContext(patch('src.core.projection_intelligence.projection_service', replay.projections))
        self.enterContext(patch('services.sleeper.sleeper_get', side_effect=AssertionError('Trade review must use prepared data')))

        engine = self.enterContext(sync_playwright())
        browser = launch_chromium(engine, headless=True)
        self.addCleanup(browser.close)
        folder = os.environ.get('DTOS_TRADE_RESTORATION_EVIDENCE')
        for width, height in ((320, 560), (375, 667), (390, 844), (430, 932), (1280, 900)):
            with self.subTest(width=width):
                page, requests, _, _, errors = helper.page(browser, fixture, width, height)
                try:
                    helper.ready(page)
                    partner = page.locator('#trade-partner')
                    partner.select_option('2')
                    self.assertEqual(partner.locator('option:checked').inner_text(), 'Crayon Eaters')
                    page.select_option('#trade-strategy', 'WIN NOW')
                    for side, ids in (('sent', ('nix', 'young', package_replay.PICK)),
                                      ('received', ('burrow', 'skattebo'))):
                        tab = page.locator(f'[data-side={side}]')
                        if tab.is_visible():
                            tab.click()
                        for asset in ids:
                            page.locator(f'#trade-{side}-board button[data-asset-id="{asset}"]').click()
                    with page.expect_response(lambda response: response.url.endswith('/api/trades/evaluate')) as evaluated:
                        page.locator('#trade-run').click()
                    self.assertEqual(evaluated.value.status, 200)
                    report = evaluated.value.json()['evaluation']
                    self.assertEqual(report['values'], {'sent': 1166, 'received': 1166, 'ratio': 1})
                    self.assertAlmostEqual(report['lineup_impact']['active']['delta'], 15.10)
                    self.assertAlmostEqual(report['lineup_impact']['partner']['delta'], -20.05)

                    result = page.locator('#trade-result')
                    labels = result.locator('.tw-review-packages li')
                    prices = result.get_by_text('Individual asset prices', exact=True)
                    drawer = prices.locator('..')
                    def price_rows(review=result):
                        disclosure = review.get_by_text('Individual asset prices', exact=True)
                        details = disclosure.locator('..')
                        if not details.evaluate('element => element.open'):
                            disclosure.press('Enter')
                        items = details.locator('li')
                        self.assertEqual(items.count(), 5)
                        self.assertTrue(all(item.is_visible() for item in items.all()))
                        return items.all_inner_texts()

                    def assert_visible_decisions(review):
                        overview = review.locator('.tw-evaluation-overview').first
                        depth = overview.locator('.tw-decision-depth')
                        self.assertEqual(depth.count(), 1)
                        plan = overview.locator('.tw-strategy-review')
                        self.assertEqual(plan.count(), 1)
                        if not plan.evaluate('element => element.open'):
                            plan.locator('summary').press('Enter')
                        self.assertIn('future choices', plan.inner_text())
                        plan.locator('summary').press('Enter')
                        self.assertIn('Without Joe Burrow, Cam Skattebo enters (-25.10 points)', depth.text_content())
                        self.assertIn('Bryce Young (15.00)', depth.text_content())
                        gauge = overview.locator('.tw-gauge-totals dd')
                        self.assertEqual(gauge.all_inner_texts(), ['1166', '1166'])
                        self.assertEqual(overview.locator('.tw-price-line strong').all_inner_texts(),
                                         ['Market 480', 'Market 475', 'Market 211', 'Market 776', 'Market 390'])
                        self.assertTrue(all(amount.is_visible() for amount in gauge.all()))
                        effects = overview.locator('.tw-offer-effects')
                        self.assertRegex(effects.inner_text(), r'\+15\.10')
                        self.assertRegex(effects.inner_text(), r'[-−]20\.05')
                        self.assertEqual(overview.locator('.tw-offer-verdict').inner_text(), 'Difficult sell')
                        warning = overview.get_by_text('Why they may say no:', exact=False)
                        self.assertTrue(warning.is_visible())
                        self.assertIn('Joe Burrow', warning.inner_text())
                        owner_side = review.locator('.tw-side-assessment').first
                        self.assertTrue(owner_side.is_visible())
                        self.assertIn(report['decision_context']['final_decision']['side_assessment'], owner_side.inner_text())

                    negotiation = result.locator('.tw-evaluation-overview .tw-negotiation').first
                    toggle = negotiation.locator('summary')
                    self.assertIn('Their lineup is the obstacle', toggle.inner_text())
                    toggle.press('Enter')
                    self.assertIn('When to stop', negotiation.inner_text())
                    self.assertIn('Confirm the projections', negotiation.inner_text())
                    self.assertIn('Joe Burrow', negotiation.inner_text())
                    self.assertIn('Joe Burrow → Bo Nix', negotiation.inner_text())
                    self.assertIn('Best Ball', negotiation.inner_text())
                    self.assertIn('211', negotiation.inner_text())
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                    if folder:
                        toggle.evaluate('element => element.scrollIntoView({block: "start"})')
                        page.screenshot(path=Path(folder) / f'negotiation-{width}.png')
                        negotiation.locator('small').last.evaluate('element => element.scrollIntoView({block: "center"})')
                        page.screenshot(path=Path(folder) / f'negotiation-costs-{width}.png')
                    toggle.press('Enter')
                    before = price_rows()
                    self.assertIn('The tankers', before[2])
                    assert_visible_decisions(result)
                    for line, name, cost in zip(before, ('Bo Nix', 'Bryce Young', '2028', 'Joe Burrow', 'Cam Skattebo'),
                                               (480, 475, 211, 776, 390), strict=True):
                        self.assertIn(name, line)
                        self.assertIn(f'Market {cost}', line)
                    before_labels = labels.all_inner_texts()
                    posts = [row for row in requests if row[0] == 'POST']
                    self.assertEqual(posts, [('POST', '/api/trades/evaluate', 200)])
                    if folder:
                        prices.evaluate('element => element.scrollIntoView({block: "start"})')
                        page.screenshot(path=Path(folder) / f'manual-{width}-evaluated.png')

                    result.locator('.tw-partner-history').click()
                    page.wait_for_url('**/history/team/**')
                    helper.back(page, '/trades/create')
                    result.locator('.tw-partner-history').wait_for()
                    self.assertEqual([row for row in requests if row[0] == 'POST'], posts)
                    if folder:
                        result.locator('.tw-review-packages').evaluate('element => element.scrollIntoView({block: "start"})')
                        page.screenshot(path=Path(folder) / f'manual-{width}-returned.png')
                        (Path(folder) / f'manual-{width}-observations.json').write_text(json.dumps({
                            'before_labels': before_labels, 'returned_labels': labels.all_inner_texts(),
                            'before_prices': before, 'returned_disclosure_count': prices.count(), 'posts': posts,
                        }, indent=2) + '\n')
                    self.assertEqual(labels.all_inner_texts(), before_labels)
                    self.assertEqual(prices.count(), 1, 'The recorded prices must be reachable after contextual Back')
                    self.assertTrue(drawer.evaluate('element => element.open'), 'Keep the opened price disclosure on return')
                    self.assertEqual(price_rows(), before)
                    assert_visible_decisions(result)
                    self.assertIn('Package adjustment', result.inner_text())
                    if folder:
                        prices.evaluate('element => element.scrollIntoView({block: "start"})')
                        page.screenshot(path=Path(folder) / f'manual-{width}-returned-prices.png')
                    if width == 390:
                        # A later publication changes only the current player and price.
                        # Reloading a saved evaluation must still show the original rows.
                        current_name = fixture.editor.data['players']['nix']
                        current_market = fixture.editor.data['market_data']
                        quote = current_market['providers']['FantasyCalc']['nix']
                        with patch.dict(current_name, full_name='Renamed Fixture QB'), \
                             patch.dict(quote, value=600 * 12), \
                             patch.dict(current_market, generation='another-market-publication'):
                            page.reload()
                            result.locator('.tw-partner-history').wait_for()
                            self.assertEqual(price_rows(), before)
                            self.assertEqual(labels.all_inner_texts(), before_labels)
                            # Initial pageshow may happen after workspace hydration.
                            # A redundant rankings read can mask the restored prices.
                            page.evaluate('''async () => {
                              const fetch = window.fetch, reads = [];
                              try {
                                window.fetch = (...args) => { reads.push(String(args[0])); return fetch(...args); };
                                dispatchEvent(new PageTransitionEvent("pageshow", {persisted:false}));
                                if (reads.some(path => path.includes("/api/my-dtos"))) throw Error("Duplicate rankings request");
                              } finally { window.fetch = fetch; }
                            }''')
                            self.assertNotIn('Market 600', drawer.inner_text())
                            self.assertNotIn('Renamed Fixture QB', drawer.inner_text())
                        result.locator('.tw-partner-history').click()
                        page.wait_for_url('**/history/team/**')
                        page.go_back()
                        result.locator('.tw-partner-history').wait_for()
                        self.assertEqual(price_rows(), before)
                        page.go_forward()
                        page.wait_for_url('**/history/team/**')
                        helper.back(page, '/trades/create')
                        self.assertEqual(price_rows(), before)
                        self.assertEqual([row for row in requests if row[0] == 'POST'], posts)

                        # Balance is correctly disabled for the original equal
                        # totals. A later quote makes the current draft eligible
                        # without rewriting the recorded evaluation.
                        with patch.dict(quote, value=600 * 12), patch.dict(current_market, generation='balance-publication'):
                            page.reload()
                            result.locator('.tw-partner-history').wait_for()
                            balance = page.locator('#trade-balance-offer')
                            self.assertTrue(balance.is_enabled())
                            with patch('routes.trades.balance_trade_market', side_effect=RuntimeError('controlled failure')) as failed_balance:
                                with page.expect_response(lambda response: response.url.endswith('/api/trades/balance')) as balanced:
                                    balance.click()
                            failed_balance.assert_called_once()
                            self.assertEqual(balanced.value.status, 503)
                            page.locator('#calculator-balance-status').get_by_text('proposal is still intact', exact=False).wait_for()
                            retained = page.locator('#trade-evaluation-retained')
                            self.assertEqual(price_rows(retained), before)
                            assert_visible_decisions(retained)
                            if folder:
                                retained.locator('.tw-asset-prices').first.scroll_into_view_if_needed()
                                page.screenshot(path=Path(folder) / f'manual-{width}-failed-balance.png')

                        with patch.dict(fixture.editor.data, market_data={}):
                            with page.expect_response(lambda response: response.url.endswith('/api/trades/evaluate')) as rerun:
                                page.get_by_role('button', name='Reevaluate Trade', exact=True).first.click()
                            self.assertEqual(rerun.value.status, 200)
                            page.wait_for_function("document.querySelector('#trade-result').dataset.assessmentState === 'fresh_incomplete'")
                            earlier = result.get_by_text('Previous assessment · NOT REVALIDATED', exact=True).locator('..')
                            earlier.locator(':scope > summary').press('Enter')
                            self.assertEqual(price_rows(earlier), before)
                            assert_visible_decisions(earlier)
                            self.assertTrue(result.get_by_text('Current evaluation completed', exact=False).first.is_visible())
                            if folder:
                                earlier.locator('.tw-asset-prices').first.scroll_into_view_if_needed()
                                page.screenshot(path=Path(folder) / f'manual-{width}-previous-after-incomplete.png')
                        expected_posts = posts + [('POST', '/api/trades/balance', 503), ('POST', '/api/trades/evaluate', 200)]
                        self.assertEqual([row for row in requests if row[0] == 'POST'], expected_posts)
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                    self.assertFalse(errors, errors)
                finally:
                    page.close()

    def test_evaluation_round_trip_retains_custom_draft_and_filters_at_four_sizes(self):
        helper, f = self.fixture()
        pw = self.enterContext(sync_playwright())
        browser = launch_chromium(pw, headless=True)
        self.addCleanup(browser.close)
        page, requests, _, _, errors = helper.page(browser, f)
        helper.ready(page)
        helper.choose(page)
        page.select_option('#trade-valuation-mode', 'custom')
        page.locator('[data-side=sent]').click()
        page.get_by_role('searchbox', name='Search my assets').fill('a')
        page.locator('#trade-run').click()
        page.locator('#trade-result .tw-partner-history').wait_for()
        before = helper.draft(page)
        saved = f.editor.state()
        rows = []
        with patch('services.sleeper.sleeper_get', side_effect=AssertionError('navigation must not acquire a provider')):
            for width, height in [(320,432), (375,667), (390,844), (1280,900)]:
                page.set_viewport_size({'width': width, 'height': height})
                self.round_trip(helper, page, requests, '/trades/create', touch=width==390)
                self.assertIn('Your Custom values · Absolute slot', page.locator('#trade-result').inner_text())
                after = helper.draft(page)
                for key in ('currentProposal', 'valuationMode', 'strategy'):
                    self.assertEqual(after[key], before[key])
                self.assertEqual(after['navigationView']['filters'], before['navigationView']['filters'])
                self.assertEqual(after['currentAssessment']['identity']['package'], before['currentAssessment']['identity']['package'])
                rows.append({'viewport': [width,height], 'mode': after['valuationMode'], 'draft': after['currentProposal'], 'filters': after['navigationView']['filters'], 'post_requests': [r for r in requests if r[0]=='POST']})
        self.assertEqual(f.editor.state(), saved)
        self.assertFalse(errors, errors)
        self.record('evaluation-round-trip', rows)

    def test_recommendation_round_trip_retains_clicked_offer_without_adopting(self):
        helper, f = self.fixture()
        pw = self.enterContext(sync_playwright())
        browser = launch_chromium(pw, headless=True)
        self.addCleanup(browser.close)
        page, requests, _, _, errors = helper.page(browser, f)
        helper.ready(page, '/trades/recommended')
        initial = helper.draft(page)
        original = initial['currentProposal']
        page.select_option('#trade-strategy', 'REBUILD')
        page.locator('#trade-find').click()
        offer = page.locator('#trade-result .tw-offer').first
        review = offer.get_by_role('button', name='Review trade', exact=True)
        review.wait_for(timeout=30000)
        package = offer.locator(':scope > p').filter(has_text=re.compile(r'^You (send|receive):')).all_text_contents()
        self.assertTrue(package)
        # Partner history belongs to the organized review, not every compact
        # offer card. Opening that prepared review does not adopt or evaluate.
        self.assertEqual(offer.locator('.tw-partner-history').count(), 0)
        before_review_posts = [r for r in requests if r[0] == 'POST']
        review.focus()
        page.keyboard.press('Enter')
        page.locator('#trade-result .tw-offer-review .tw-partner-history').first.wait_for()
        self.assertEqual([r for r in requests if r[0] == 'POST'], before_review_posts)
        self.assertEqual(helper.draft(page)['currentProposal'], original)
        clicked = helper.draft(page)['previewProposal']
        self.assertIsNotNone(clicked)
        expected = {k: clicked[k] for k in ('partner_roster_id','assets_sent','assets_received')}
        recorded = clicked['preview_presentation']
        for side, ids in (('send', expected['assets_sent']), ('receive', expected['assets_received'])):
            self.assertEqual([item['asset_id'] for item in recorded[side]], ids)
            for item in recorded[side]:
                self.assertIn(item['kind'], ('player', 'pick'))
                self.assertTrue(item['label'])
                if item['kind'] == 'pick':
                    self.assertEqual(item['asset_id'], f"{item['year']}-R{item['round']}-{item['original_franchise']}")
        def reviewed_package():
            sections = page.locator('#trade-result .tw-offer-review').first.locator('.tw-review-packages > section')
            return [
                f"{section.locator('h4').inner_text()}: " + ' + '.join(section.locator('li .tw-asset-label').all_text_contents())
                for section in sections.all()
            ]
        self.assertEqual(reviewed_package(), package)
        def assert_recorded_prices():
            prices = page.locator('#trade-result .tw-offer-review').first.get_by_text('Individual asset prices', exact=True)
            prices.press('Enter')
            drawer = prices.locator('..')
            self.assertTrue(drawer.evaluate('e => e.open'))
            for item in recorded['send'] + recorded['receive']:
                self.assertIsNotNone(item['market_value'])
                self.assertIn(f"Market {item['market_value']:g}", drawer.inner_text())
                self.assertIn(f"Custom {item['personal_value']:g}", drawer.inner_text())
            prices.press('Enter')

        assert_recorded_prices()
        rows = []
        with patch('services.sleeper.sleeper_get', side_effect=AssertionError('navigation must not acquire a provider')):
            for width, height in [(320,432), (375,667), (390,844), (1280,900)]:
                page.set_viewport_size({'width': width, 'height': height})
                self.round_trip(helper, page, requests, '/trades/recommended', touch=width==375)
                after = helper.draft(page)
                self.assertEqual(after['currentProposal'], original)
                self.assertEqual(after['strategy'], 'REBUILD')
                self.assertEqual(after['valuationMode'], initial['valuationMode'])
                self.assertTrue(after['navigationView']['includePicks'])
                self.assertEqual(after['navigationView']['typeFilter'], 'all')
                proposal = after['previewProposal']
                exact = {k:proposal[k] for k in ('partner_roster_id','assets_sent','assets_received')}
                self.assertEqual(exact, expected)
                self.assertEqual(proposal['preview_presentation'], recorded)
                assert_recorded_prices()
                retained_package = reviewed_package()
                self.assertEqual(len(retained_package), 2)
                for index, (side, prefix) in enumerate((('send', 'You send: '), ('receive', 'You receive: '))):
                    text = retained_package[index]
                    self.assertTrue(text.startswith(prefix))
                    # Keep the recorded asset labels and their order on screen.
                    # The proposal above checks each exact original franchise.
                    positions = [text.find(item['label']) for item in recorded[side]]
                    self.assertTrue(all(position >= 0 for position in positions))
                    self.assertEqual(positions, sorted(positions))
                    for item in recorded[side]:
                        if item['kind'] == 'pick':
                            self.assertIn(f"{item['year']} round {item['round']}", text.casefold())
                            self.assertNotIn(f"original franchise #{item['original_franchise']}", text)
                self.assertIn('not revalidated', page.locator('#trade-result').inner_text().lower())
                rows.append({'viewport':[width,height], 'preview':exact, 'draft':after['currentProposal'], 'fresh_package':package, 'retained_package':retained_package, 'recorded_presentation':recorded, 'post_requests':[r for r in requests if r[0]=='POST']})
        self.assertFalse(errors, errors)
        self.record('recommendation-round-trip', rows)

    def test_league_switch_reauthorizes_and_discards_stale_return(self):
        helper, f = self.fixture()
        pw = self.enterContext(sync_playwright())
        browser = launch_chromium(pw, headless=True)
        self.addCleanup(browser.close)
        page, _, _, _, errors = helper.page(browser, f)
        helper.ready(page)
        helper.choose(page)
        page.locator('#trade-run').click()
        page.locator('#trade-result .tw-partner-history').click()
        page.wait_for_url('**/history/team/**')
        f.editor.store.upsert_membership('account-a', {'league_id':'league-2', 'name':'Other'}, 'account-a', 1, 'Other', 'active')
        f.editor.store.activate('account-a', 'league-2')
        f.editor.data['league']['league_id'] = 'league-2'
        page.locator('#dtos-back').click()
        page.wait_for_url(helper.origin + '/')
        self.assertEqual(page.locator('#trade-builder').count(), 0)
        self.assertEqual(f.editor.client.get('/history/team/league-1:franchise:2').status_code, 404)
        self.assertFalse(errors, errors)
