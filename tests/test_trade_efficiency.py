"""Counterfactual packages with identical legal assignments and independent variations."""
from copy import deepcopy
from types import SimpleNamespace
import unittest

from services.trade_efficiency import compare, conditional_cover, record_week


def week(gain=6, cost=0, backups=1, conditional=False):
    return dict(delta=gain, costs={'a': cost}, lost=not backups, conditional=conditional,
                starters=('a', 'b'), backups=backups)


def offer(reader, key, amount, benefit=6, partner=2, other=2, custom=None, picks=()):
    def asset(i):
        if '-R' in i:
            y, r, origin = i.split('-')
            return dict(asset_id=i, year=int(y), round=int(r[1:]), original_franchise=int(origin), kind='pick')
        return dict(kind='player', position='WR', asset_id=i, label=i)
    def horizon(value):
        return dict(weekly={'6': {}}, horizons={k:dict(delta=value, weeks_requested=[6])
                    for k in ['current_week', 'playoff_window']})
    def fit(mean):
        return dict(projection_coverage_complete=True, production_evidence=dict(mean_weekly_delta=mean),
                    manager_strategy=dict(strategy='WIN NOW'), reserve_quality=dict(material_loss=False))
    def value(sent):
        return dict(availability='full', sent=dict(total=sent), received=dict(total=400))
    identity = key + ''.join(picks)
    reader.offer_profiles[identity] = dict(active={6:week(benefit)}, partner={6:week(partner)})
    e = dict(legal=True, generated_trade_eligible=True, recommendation='WORTH PURSUING',
             provenance=dict(inputs=dict(league_id='here', market_generation=1, projection_generation='current'),
                             evaluation_id=identity),
             legality=dict(execution_status='NO IDENTIFIED OWNERSHIP OR CAPACITY BLOCKER'),
             dimensions=dict(strategic_fit=dict(active=fit(benefit), partner=fit(partner)),
                             counterparty_plausibility=dict(assessment='PLAUSIBLE')),
             market_evidence=value(amount),
             multi_horizon_impact=dict(sides=dict(active=horizon(benefit), partner=horizon(partner))))
    if custom is not None:
        e.update(personalization=dict(mode='custom', revision=2), personal_value_evidence=value(custom))
    return dict(evaluation=e, proposal=dict(active_roster_id=1, partner_roster_id=other, assets_sent=[key,*picks],
                assets_received=['target']), proposal_presentation=dict(send=[asset(i) for i in (key,*picks)]))


class PackageEfficiencyTests(unittest.TestCase):
    def setUp(self):
        self.reader = SimpleNamespace(offer_profiles={}, timing_rows=[])
        self.large = offer(self.reader, 'receiver', 450)
        self.small = offer(self.reader, 'reserve', 390)

    def compare(self):
        return compare([self.large, self.small], self.reader, {})

    def test_preferred_package_and_separate_facts(self):
        original = deepcopy(self.large['evaluation'])
        self.assertIs(self.compare()[0], self.small)
        self.assertIn('60 less', self.small['offer_comparison']['reason'])
        self.assertIn('reserve', self.large['offer_comparison']['reason'])
        self.assertEqual(original, self.large['evaluation'])

    def test_expensive_improvement_and_partner_incentive(self):
        for fields in ({'benefit': 10}, {'partner': 3}, {'other': 4}):
            self.large = offer(self.reader, 'receiver', 450, **fields)
            self.assertIs(self.compare()[0], self.large)

    def test_equal_prices_do_not_reassign_owner(self):
        a = offer(self.reader, 'reserve', 390, picks=('2028-R3-3',))
        b = offer(self.reader, 'reserve', 390, picks=('2028-R3-4',))
        self.assertEqual(compare([a, b], self.reader, {}), [a, b])
        self.assertNotIn('offer_comparison', b)

    def test_keep_the_first_if_fourth_works(self):
        self.large = offer(self.reader, 'reserve', 520, picks=('2028-R1-3',))
        self.small = offer(self.reader, 'reserve', 390, picks=('2028-R4-2',))
        self.assertIs(self.compare()[0], self.small)
        self.assertIn('2028 round 1 (original club 3)', self.small['offer_comparison']['reason'])

    def test_timing_tradeoff_retained(self):
        self.small = offer(self.reader, 'reserve', 390, picks=('2027-R3-2',))
        self.large = offer(self.reader, 'reserve', 410, picks=('2029-R2-3',))
        self.assertIs(self.compare()[0], self.large)

    def test_custom_cost_and_preferences(self):
        a = offer(self.reader, 'star', 450, custom=350)
        b = offer(self.reader, 'bench', 400, custom=405)
        self.assertIs(compare([b,a], self.reader, {})[0], a)
        self.assertEqual(a['evaluation']['market_evidence']['sent']['total'], 450)
        self.assertIn('Custom', a['offer_comparison']['reason'])
        self.assertIs(compare([self.large, self.small], self.reader, {'preferences':{'reserve':{'target':True}}})[0], self.large)

    def test_timing_replacement_must_earn_premium(self):
        e = self.small['evaluation']
        e.update(generated_trade_eligible=False, franchise_decision=dict(withhold=True, headline='CHECK THE TIMING'))
        self.reader.timing_rows.append(self.small)
        self.assertEqual(compare([self.large], self.reader, {}), [self.large])
        self.assertIn('60 more', self.large['offer_comparison']['reason'])

    def test_invalid_and_missing_components(self):
        for change in ({'generated_trade_eligible':False}, {'legal':False}, {'market_evidence':{}},
                       {'franchise_decision':{'withhold':True}}, {'multi_horizon_impact':None}):
            self.small = offer(self.reader, 'reserve', 390)
            self.small['evaluation'].update(change)
            self.assertIs(self.compare()[0], self.large)
            self.assertNotIn('offer_comparison', self.large)

    def test_scope_and_stale_evidence(self):
        for field in ('projection_generation','league_id','market_generation'):
            self.small = offer(self.reader, 'reserve', 390)
            self.small['evaluation']['provenance']['inputs'][field] = 'different'
            self.assertIs(self.compare()[0], self.large)

    def test_protect_insurance_on_either_side(self):
        for side in ('active', 'partner'):
            self.small = offer(self.reader, 'reserve', 390)
            self.reader.offer_profiles['reserve'][side][6] = week(backups=0)
            self.assertIs(self.compare()[0], self.large)
            self.assertIn('QB', self.small['offer_comparison']['title'])

    def test_conditional_cost_is_not_a_prediction(self):
        weeks = {6:week(8.641, 28.55, 0, True)}
        for slots in [('QB', 'SUPER_FLEX'), ('QB','QB')]:
            note = conditional_cover(weeks, {'a':'Starter'}, slots, 'WIN NOW', False)
            self.assertIn('19.91', note)
            self.assertIn('assumes', note)
        for slots, goal, eliminated in [(['QB'],'WIN NOW', False), (['QB','SF'],'REBUILD',False), (['QB','QB'],'WIN NOW',True)]:
            self.assertIsNone(conditional_cover(weeks, {}, slots, goal, eliminated))

    def test_unavailable_and_missing_are_not_zero(self):
        def phase(loss, backups):
            return dict(effects={'a':dict(loss=loss)}, starting_qbs=('a',), quarterbacks=backups, conditional=True)
        for status, loss in [('active',None), ('out',30)]:
            record = record_week(phase(0,['b']),phase(loss,()),6,{'a':dict(availability=status)})
            self.assertEqual(record['costs'], {})
        for risk in (week(10,19,0,True), week(10,21,1,True), week(10,21,0,False), None):
            self.assertIsNone(conditional_cover({6:risk}, {}, ['QB','SF'], 'RETOOL',False))

    def test_no_price_penalty_for_equal_cost_safer_cover(self):
        high_risk = offer(self.reader, 'backup', 390)
        self.reader.offer_profiles['backup']['active'][6] = week(backups=0)
        self.assertIs(compare([high_risk, self.small], self.reader, {})[0], self.small)
        self.assertIn('cover', self.small['offer_comparison']['title'])

    def test_identical_spend_with_different_partners(self):
        b = offer(self.reader, 'reserve', 390, benefit=8, partner=-1, other=4)
        for r, name in [(self.small,'one'), (b,'two')]:
            r['proposal']['assets_received'] = [name]
            r['proposal_presentation']['receive'] = [dict(asset_id=name, kind='player', position='TE', label=name)]
        self.assertIs(compare([self.small, b], self.reader, {})[0], self.small)
        self.assertIn('2.00 more', self.small['offer_comparison']['reason'])
        self.assertIn('1.00 per week', self.small['offer_comparison']['reason'])

    def test_timing_choice_keeps_exact_original(self):
        a = deepcopy(self.small)
        for r, year, n in [(self.small,2027,2), (a,2029,1)]:
            name = f'{year}-R{n}-8'
            r['proposal']['assets_received'] = [name]
            r['proposal_presentation']['receive'] = [dict(kind='pick', asset_id=name, year=year, round=n, original_franchise=8)]
        self.assertEqual(compare([self.small, a], self.reader, {}), [self.small, a])
        self.assertIn('2029 round 1 (original club 8)', self.small['offer_comparison']['reason'])

    def test_real_two_sided_comparison(self):
        from unittest.mock import patch
        from services.trade_intelligence import compare_trade_requests
        from tests.test_capital_strategy_reconciliation import CapitalStrategyTests
        fixture = CapitalStrategyTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        d = fixture.data
        d['league'].update(status='in_season')
        d['league']['settings'].update(trade_deadline=7, disable_trades=0)
        for player in d['players'].values():
            player.update(status='Active')
        fixture.publish()
        requests = [dict(active_roster_id=2, partner_roster_id=1, strategy='WIN NOW',
                         assets_sent=['2028-R1-4', *extra], assets_received=['a'])
                    for extra in [('2028-R4-4',), ()]]
        with patch('services.trade_intelligence._trade_projection_service', return_value=fixture.reader):
            result = compare_trade_requests(d, requests)
        terms = result['comparisons']
        self.assertEqual([t['evaluation']['market_evidence']['sent']['total'] for t in terms], [250,270])
        self.assertEqual(result['preferred_evaluation_id'], terms[0]['evaluation']['provenance']['evaluation_id'])
        self.assertIn('round 4', terms[0]['offer_comparison']['reason'])

    def test_relevant_premium_and_no_invented_cover(self):
        self.large = offer(self.reader, 'premium', 450, benefit=9)
        self.assertIs(self.compare()[0], self.large)
        self.assertIn('3.00 more points', self.large['offer_comparison']['reason'])
        snapshot = dict(starting_qbs=['absent'], effects={}, conditional=True, quarterbacks=[])
        self.assertEqual(record_week(snapshot, snapshot, 5, {})['costs'], {})

    def test_regrouping_a_preferred_variant_keeps_results_serializable(self):
        import json
        from services.trade_search_policy import diverse_rows
        assets = {a: SimpleNamespace(asset_id=a, kind='player', trade_value=400) for a in ('starter', 'target')}
        assets['2028-R4-3'] = SimpleNamespace(asset_id='2028-R4-3', kind='pick', trade_value=20)
        first = offer(self.reader, 'starter', 420, picks=('2028-R4-3',))
        second = offer(self.reader, 'starter', 400)
        rows = [first, second]
        self.assertEqual(diverse_rows(rows, assets, ranker=lambda row: row is second), [first])
        self.assertIs(first['variants'][0], second)
        ordered = compare(rows, self.reader, {})
        self.assertIs(ordered[0], second)
        grouped = diverse_rows(ordered, assets, ranker=lambda row: row is first)
        self.assertIs(grouped[0], second)
        self.assertEqual(grouped[0]['variants'], [first])
        self.assertFalse(first.get('variants'))
        self.assertEqual(json.loads(json.dumps(grouped))[0]['offer_comparison']['title'], 'Start here')

    def test_scenario_terms_respect_origin_and_legacy_absence(self):
        from routes.scenarios import incoming
        base = dict(league='league', season=2026)
        proposal = dict(active_roster_id=1, partner_roster_id=2, assets_sent=['a'], assets_received=['b'])
        summary = dict(verdict='WORTH PURSUING', partnerReason='They need cover.', mode='neutral')
        entry = dict(proposal=proposal, summary=summary, baseline=base)
        member = SimpleNamespace(league_id='league', roster_id=1)
        original = incoming(entry, member, 2026)
        self.assertNotIn('original_advice', original)
        entry['evaluation'] = dict(provenance=dict(evaluation_id='1'*24),
            decision_context=dict(franchise_decision=dict(headline='SECURE QB COVER FIRST',
                reason='Assumes the starter plays.', next_step='Keep the backup.')),
            decision_depth=dict(active=dict(lines=['Without the starter, no full lineup.'])))
        move = incoming(entry, member, 2026)
        self.assertEqual(original['original'], move['original'])
        advice = move['original_advice']
        self.assertEqual(advice['source_id'], '1'*24)
        self.assertEqual(advice['decision']['next_step'], 'Keep the backup.')
        self.assertEqual(advice['partner'], summary['partnerReason'])
        self.assertIn('Without the starter', advice['decision_depth']['active']['lines'][0])

    def test_durable_terms_are_bounded_and_source_scoped(self):
        from src.core.accounts.trade_shortlist import recorded_terms, recorded_depth
        source, other = 'a' * 24, 'b' * 24
        good = dict(version='offer_terms_v1', source_id=source, alternative_id=other,
                    retained=['2028-R4-3'], mode='neutral', alternative_extra_cost=20,
                    title='Start here', reason='Keep the pick.', stop='Protect the return.')
        def check(value):
            return recorded_terms(value, source, ['2028-R1-3'], 'neutral')
        self.assertEqual(check(good), good)
        for invalid in [dict(version='future'), dict(source_id=other), dict(alternative_id=source),
                        dict(alternative_id=None), dict(retained=['2028-R1-3']), dict(mode='custom'),
                        dict(alternative_extra_cost=float('inf')), dict(retained=['a', 'a']),
                        dict(reason='<b>raw markup</b>'), dict(reason='x'*1601), dict(stop=''),
                        dict(binding='session'), dict(metadata={}), dict(title=['title']),
                        dict(retained=['x'*257]), dict(alternative_extra_cost=True)]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                check(dict(good, **invalid))
        mapping = dict(active=dict(lines=['Without the starter, depth is unconfirmed.'],
                                   alert='Last backup lost.', raw_data='discard'),
                       partner=dict(lines=['Replacement available.']), binding='discard')
        clean = recorded_depth(mapping)
        self.assertEqual(clean['active']['alert'], mapping['active']['alert'])
        self.assertEqual(clean['partner']['lines'], mapping['partner']['lines'])
        self.assertNotIn('discard', str(clean))
        for bad in [[], dict(active=dict(lines=['a']*33)), dict(partner=dict(lines=['<a>link']))]:
            with self.assertRaises(ValueError):
                recorded_depth(bad)

    def test_qualified_terms_across_saved_sessions(self):
        import dtos_app
        import routes.trades as routes
        from playwright.sync_api import sync_playwright
        from routes.trade_shortlist import create_trade_shortlist_router
        from services.trade_intelligence import compare_trade_requests
        from tests.test_contextual_back import ContextualBackTests
        from tools.validation.browser_runtime import launch_chromium
        from unittest.mock import patch

        helper = ContextualBackTests()
        self.addCleanup(helper.doCleanups)
        f = helper.fixture()
        editor = f.editor
        editor.app.include_router(create_trade_shortlist_router(store=lambda: editor.store, page=dtos_app.page))
        from routes.scenarios import create_scenario_router
        editor.app.include_router(create_scenario_router(storage=lambda: editor.store,
            page=dtos_app.page, require_data=lambda: editor.data, market_reader=None))
        data = editor.data
        data['league'].update(status='in_season')
        data['league']['settings'].update(trade_deadline=7, disable_trades=0)
        for player in data['players'].values():
            player.update(status='Active')
        data['teams'][0]['strategy'] = 'WIN NOW'
        data['teams'][1]['strategy'] = 'REBUILD'
        # Both consumers need the same ownership. Planner resolves original franchises in the ledger.
        data['teams'].extend(dict(roster_id=i, team_name=f'Original {i}', players=[], picks_owned=[])
                             for i in (3, 4))
        data['pick_ledger'] = [dict(pick) for team in data['teams'] for pick in team['picks_owned']]
        f.capital.prices()
        f.capital.points.update(a=8, c=10)
        f.capital.publish()
        generate = routes.generate_trade_workflow

        def matched(*args, **kwargs):
            result = generate(*args, **kwargs)
            offers = [dict(active_roster_id=1, partner_roster_id=2, strategy='WIN NOW',
                           assets_sent=['2028-R1-3', *extra], assets_received=['c'])
                      for extra in [('2028-R4-3',), ()]]
            choices = compare_trade_requests(data, offers)['comparisons']
            for row in choices:
                self.assertTrue(row['evaluation']['generated_trade_eligible'])
                row.update(workflow='trade_for', family_id=row['evaluation']['provenance']['evaluation_id'],
                           workflow_eligibility=dict(workflow='trade_for', eligible=True))
            return dict(result, results=choices, count=2, exploratory_results=[], has_more=False)

        self.enterContext(patch.object(routes, 'generate_trade_workflow', side_effect=matched))
        pw = self.enterContext(sync_playwright())
        browser = launch_chromium(pw, headless=True)
        self.addCleanup(browser.close)
        page, requests, _, _, errors = helper.page(browser, f, 390, 844)
        helper.ready(page, '/trades/trade-for?front_office=1&asset_id=c&choose_target=1')
        page.select_option('#trade-valuation-mode', 'neutral')
        page.select_option('#trade-strategy', 'WIN NOW')
        with page.expect_response(lambda r: r.url.endswith('/api/trades/generate')) as search:
            page.locator('#trade-find').click()
        self.assertEqual(search.value.status, 200)
        choices = search.value.json()['results']
        terms = choices[0]['offer_comparison']
        self.assertEqual(terms['title'], 'Start here')
        self.assertEqual(terms['alternative_id'], choices[1]['evaluation']['provenance']['evaluation_id'])
        card = page.locator('.tw-offer-summary').first
        self.assertIn('20 less', card.inner_text())
        decision = choices[0]['evaluation']['decision_context']
        self.assertIn(decision['decisive_reason'].replace('optimal legal lineup', 'best projected lineup'),
                      card.locator('.tw-offer-reason').inner_text())
        card.get_by_role('button', name='Review trade').first.click()
        review = page.locator('.tw-offer-review').first
        self.assertIn(decision['verdict'], review.inner_text())
        self.assertIn(terms['reason'], review.inner_text())
        with page.expect_response(lambda r: r.url.endswith('/api/trade-shortlist')) as saved:
            page.get_by_role('button', name='Save to Trade shortlist').first.click()
        self.assertEqual(saved.value.status, 201)
        page.get_by_role('link', name='Open Trade shortlist').first.wait_for()
        request = saved.value.request.post_data_json
        self.assertEqual(request['context']['evaluation']['offer_comparison'], terms)
        from contextlib import closing
        with closing(editor.store.connect()) as db:
            first = db.execute('SELECT offer_id FROM account_trade_shortlist').fetchone()['offer_id']
        record = editor.client.get('/api/trade-shortlist/' + first).json()['snapshot']
        self.assertEqual(record['context']['evaluation']['offer_comparison'], terms)
        self.assertEqual(terms['retained'], ['2028-R4-3'])
        self.assertEqual(terms['alternative_extra_cost'], 20)
        self.assertEqual(record['summary']['partnerReason'], request['summary']['partnerReason'])
        self.assertEqual(record['context']['evaluation']['decision_depth']['active']['lines'],
                         request['context']['evaluation']['decision_depth']['active']['lines'])
        self.assertNotIn('binding', record['context']['identity'])
        self.assertFalse(errors)
        page.get_by_role('button', name='Back to offers').first.click()
        page.locator('.tw-offer-summary').nth(1).get_by_role('button', name='Review trade').click()
        with page.expect_response(lambda r: r.url.endswith('/api/trade-shortlist')) as second:
            page.get_by_role('button', name='Save to Trade shortlist').first.click()
        self.assertEqual(second.value.status, 201)
        page.get_by_role('link', name='Open Trade shortlist').first.wait_for()
        with closing(editor.store.connect()) as db:
            second_id = db.execute('SELECT offer_id FROM account_trade_shortlist WHERE offer_id!=?', (first,)).fetchone()['offer_id']
        self.assertNotEqual(first, second_id)
        self.assertEqual([r[1] for r in requests if r[0] == 'POST' and r[1].startswith('/api/trades/')],
                         ['/api/trades/generate'])
        page.get_by_role('button', name='Add to scenario').first.click()
        page.get_by_text('Recorded trade advice', exact=True).first.click()
        self.assertIn(choices[1]['offer_comparison']['stop'], page.locator('body').inner_text())
        page.get_by_role('button', name='Start new scenario').click()
        self.assertNotIn('Check earlier moves', page.locator('body').inner_text())
        page.locator('.sp-step').first.wait_for()
        self.assertIn(choices[1]['offer_comparison']['reason'], page.locator('.sp-step').first.text_content())
        plan_url = page.url
        self.assertFalse(errors)
        page.close()

        editor.use_account('account-b')
        self.assertEqual(editor.client.get('/api/trade-shortlist/' + first).status_code, 404)
        editor.tokens['account-a'] = editor.service.new_session('account-a')
        editor.use_account('account-a')
        page, requests, _, _, errors = helper.page(browser, f, 320, 432)
        helper.ready(page, '/trades/trade-for?front_office=1&shortlist=' + first)
        panel = page.locator('#trade-comparison')
        panel.get_by_text('Exact offer and original assessment', exact=True).first.click()
        self.assertIn(terms['reason'], panel.inner_text())
        self.assertIn(terms['stop'], panel.inner_text())
        self.assertTrue(page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        page.goto(helper.origin + '/front-offices/shortlist')
        saved_card = page.locator('.shortlist-offer').filter(has=page.locator(f'input[name=offer_id][value="{first}"]'))
        saved_card.get_by_text('Original evaluation details', exact=True).click()
        self.assertIn(terms['stop'], saved_card.inner_text())
        page.go_back()
        panel.get_by_text('Exact offer and original assessment', exact=True).first.wait_for()
        self.assertIn(terms['reason'], panel.text_content())
        self.assertFalse(any(r[0] == 'POST' for r in requests), requests)
        helper.ready(page, '/trades/trade-for?front_office=1&shortlist=' + second_id)
        panel.get_by_text('Exact offer and original assessment', exact=True).nth(1).wait_for()
        for row in choices:
            self.assertIn(row['offer_comparison']['stop'], panel.text_content())
        self.assertFalse(any(r[0] == 'POST' for r in requests))
        page.goto(helper.origin + '/front-offices/scenarios?' + plan_url.split('?', 1)[1] + '&kind=trade&other=2&edit=0')
        page.get_by_text('Use a saved Trade For offer', exact=True).first.click()
        page.select_option('select[name=offer]', first)
        page.get_by_role('button', name='Preview offer').click()
        page.get_by_text('Recorded trade advice', exact=True).first.click()
        self.assertIn(terms['reason'], page.locator('body').inner_text())
        page.get_by_role('button', name='Save to this scenario').click()
        page.locator('.sp-step').first.wait_for()
        page.reload()
        self.assertIn(terms['stop'], page.locator('.sp-step').first.text_content())
        self.assertFalse(any(r[0] == 'POST' and r[1].startswith('/api/trades/') for r in requests))
        self.assertFalse(errors)
        page.close()
