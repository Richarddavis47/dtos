"""The customer's sparse changes are intent, never a second source of quotes."""
from copy import deepcopy
from unittest import TestCase

from services.personal_order import linked_order, remember_order
from services.personal_rankings import personal_values
from src.core.accounts.personal_store import (ABSOLUTE_METHOD, RELATIVE_METHOD, PersonalDocumentError,
                                              encode_ranking, load_personal)
from tests import test_personal_rankings as ranking, test_personal_rankings_partial as partial


def cohort(n):
    keys = [f'player:{i}' for i in range(1, n + 1)]
    return {'order': keys, 'baseline': {'ids': list(keys), 'source_generation': 'old'}}


def sample(prices, order):
    rows = [{'asset_id': k, 'market_value': v} for k, v in prices.items()]
    return {'source_generation': 'new', 'rows': sorted(rows, key=lambda r: -r['market_value']),
            'unavailable_rows': {key: {'asset_id': key} for key in order if key not in prices}}


class CurrentCurveTests(TestCase):
    def test_from_one_move_to_complete_manual_order_across_publications(self):
        doc = cohort(50)
        doc['market_order'] = linked_order(preserve=False)
        original = list(doc['order'])
        quotes = {k: 900 - i for i, k in enumerate(original)}
        expected = list(original)
        for i, key in enumerate(original, 1):
            expected.remove(key)
            expected.insert(12 if i % 2 else 2, key)
            remember_order(doc, list(expected), [], moved=key)
            self.assertEqual(len(doc['market_order']['slots']), i)
            result = personal_values(doc, sample(quotes, expected))
            self.assertEqual(result['current_order'], expected)
            self.assertEqual(list(result['values'].values()), list(quotes.values()))
            updated = {k: 700 + n for n, k in enumerate(original)}
            changed = personal_values(doc, sample(updated, original))['current_order']
            for moved in original[:i]:
                self.assertEqual(changed.index(moved), expected.index(moved))
            self.assertEqual([k for k in changed if k not in original[:i]], original[i:][::-1])

    def test_legacy_extreme_bounds_and_parked_slots_are_different_contracts(self):
        doc = cohort(592)
        old = doc['order']
        prices = {k: 900 - i if i < 511 else 100 for i, k in enumerate(old[:560])}
        prices.update({f'player:{i}': i for i in range(601, 735)})
        universe = sample(prices, old)
        before = personal_values(doc, universe)
        self.assertEqual(len(before['values']), 17)
        self.assertEqual(len(before['new_asset_ids']), 134)
        self.assertFalse(set(old[:38]) & before['values'].keys())
        doc['market_order'] = linked_order(preserve=True)
        saved = deepcopy(doc)
        after = personal_values(doc, universe)
        self.assertEqual(set(after['values']), set(prices))
        self.assertEqual(set(after['unavailable_ids']), set(old[560:]))
        self.assertEqual([k for k in after['values'] if k in set(old)], old[:560])
        self.assertEqual(prices, after['values'])
        self.assertEqual(after, personal_values(doc, universe))
        self.assertEqual(saved, doc)

    def test_no_extrapolation_through_unsupported_elite_middle_or_tail(self):
        doc = cohort(12)
        order = doc['order']
        doc['market_order'] = linked_order(preserve=False)
        doc['market_order']['slots'][order[7]] = 1
        prices = dict(zip(order, (995, 701, 600, 599, 599, 499, 200, 199, 199, 87, 1, 0)))
        for holes in ((0,), (4,), (2, 7), (7, 8, 9), (0, 1, 2, 3, 4, 5), (11,)):
            quotes = {k: v for i, (k, v) in enumerate(prices.items()) if i not in holes}
            result = personal_values(doc, sample(quotes, order))['values']
            expected = list(quotes)
            if 7 not in holes:
                expected.remove(order[7])
                expected.insert(0, order[7])
            self.assertEqual(list(result), expected)
            self.assertEqual(list(result.values()), sorted(quotes.values(), reverse=True))
            self.assertEqual(personal_values(doc, sample(prices, order))['values'][order[7]], 995)


class CurrentRankingHTTPTests(TestCase):
    def setUp(self):
        self.f = ranking.PersonalRankingsHTTPTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)

    def post(self, command, **payload):
        response = self.f.post(command, **payload)
        self.assertEqual(response.status_code, 200, response.text[:250])
        return response.json()

    def doc(self):
        return load_personal(self.f.store, 'account-a', 'league-1', 1)

    def rookie(self):
        self.f.market.generation = 'Market-B'
        self.f.market.rows.append(self.f.market.row('player:6', 999, 'TE', 'Rookie'))

    def test_sparse_intent_displacement_refresh_stale_tabs_and_account_isolation(self):
        initial = self.post('initialize', ranking_list='market')
        self.assertEqual((initial['adjusted_count'], initial['personal_value_count']), (0, 6))
        key = 'pick:2028:1:5'
        for i, (asset, rank) in enumerate(((key, 1), ('player:2', 5), ('player:3', 2)), 1):
            state = self.post('reorder', asset_id=asset, to_position=rank)
            self.assertEqual(state['adjusted_count'], i)
            self.assertEqual(state['rows'][rank - 1]['asset_id'], asset)
        self.assertEqual(self.f.post('reorder', asset_id=key, to_position=4, state=initial).status_code, 409)
        original = self.doc()
        self.rookie()
        rows = self.f.state()['rows']
        self.assertEqual([r['asset_id'] for r in rows], [key, 'player:3', 'player:6', 'player:1',
                                                         'player:2', 'pick:2028:1:4', 'player:4'])
        self.assertEqual([r['personal_value'] for r in rows], [999, 900, 600, 500, 300, 250, 0])
        self.assertEqual(rows, self.f.state()['rows'])
        self.assertEqual(self.doc(), original)
        self.f.use_account('account-b')
        self.assertFalse(self.f.state()['initialized'])
        second = self.post('initialize', ranking_list='market')
        self.assertEqual(second['rows'][0]['asset_id'], 'player:6')
        self.assertEqual(self.doc(), original)
        self.assertIsNone(load_personal(self.f.store, 'account-a', 'league-2', 1))

    def test_method_preview_tracks_newcomers_and_relative_displacement(self):
        self.post('initialize', ranking_list='market')
        self.post('reorder', asset_id='player:3', to_position=1)
        self.rookie()
        for method, top in ((RELATIVE_METHOD, 'player:6'), (ABSOLUTE_METHOD, 'player:3')):
            preview = self.post('method_preview', valuation_method=method)['method_preview']
            self.assertEqual(preview['proposed']['personal_value_count'], 7)
            state = self.post('valuation_method', valuation_method=method,
                              confirmation='APPLY VALUATION METHOD', preview_token=preview['preview_token'])
            self.assertEqual(state['rows'][0]['asset_id'], top)
            self.assertEqual(self.f.state()['rows'], state['rows'])

    def test_adopt_old_sequence_and_recover_missing_asset_without_record_replacement(self):
        self.f.initialize()
        self.post('reorder', asset_id='player:3', to_position=1)
        saved = self.doc()
        self.rookie()
        missing = self.f.market.rows.pop(0)
        self.assertFalse(self.f.state()['follows_market'])
        self.assertEqual(self.doc(), saved)
        self.assertNotEqual(self.f.post('link_market').status_code, 200)
        state = self.post('link_market', confirmation='KEEP SAVED ORDER')
        self.assertEqual(self.doc()['order'], saved['order'])
        self.assertEqual(state['personal_value_count'], 6)
        self.assertEqual(state['rows'][0]['asset_id'], 'player:6')
        self.assertEqual(state['rows'][1]['asset_id'], 'player:3')
        self.assertTrue(state['rows'][-1]['parked'])
        self.post('reorder', asset_id='player:6', to_position=3)
        self.f.market.rows.append(missing)
        self.f.market.generation = 'Market-C'
        restored = self.f.state()
        self.assertEqual(restored['rows'][2]['asset_id'], 'player:6')
        self.assertEqual(restored['personal_value_count'], 7)
        self.assertEqual(restored['rows'][1]['asset_id'], 'player:1')

    def test_removed_pick_stays_excluded_across_class_rollover(self):
        self.post('initialize', ranking_list='market')
        key = 'pick:2028:1:4'
        self.post('reorder', asset_id=key, to_position=1)
        self.post('remove_asset', asset_id=key, confirmation='REMOVE FROM CUSTOM ORDER')
        self.f.market.generation = 'next'
        self.f.data['teams'][0]['picks_owned'].append(
            dict(year=2029, round=1, original_roster_id=4, current_owner_id=1))
        self.f.market.rows.append(self.f.market.row('pick:2029:1:4', 500, 'PICK', 'Next draft'))
        state = self.f.state()
        rows = {row['asset_id']: row for row in state['rows']}
        self.assertTrue(rows[key]['excluded'])
        self.assertIsNone(rows[key]['personal_value'])
        self.assertEqual(rows['pick:2029:1:4']['personal_value'], 500)
        self.assertEqual(rows['pick:2028:1:5']['personal_value'], 250)
        self.assertEqual(self.doc()['market_order']['slots'], {})

    def test_no_raw_prices_unknown_keys_or_foreign_membership_in_saved_intent(self):
        self.post('initialize', ranking_list='market')
        body = {k: v for k, v in self.doc().items() if k not in ('revision', 'created_at', 'updated_at')}
        for changes in ({'slots': {'player:1': False}}, {'slots': {'player:99': 3}},
                        {'excluded': ['player:1']}, {'prices': {'player:3': 950}}):
            with self.assertRaises(PersonalDocumentError):
                encode_ranking({**body, 'market_order': {**body['market_order'], **changes}})


class CurrentRankingTradeTests(TestCase):
    def test_all_trade_operations_use_same_partial_curve_and_leave_neutral_untouched(self):
        setup = partial.PartialTradeHTTPTests()
        setup.setUp()
        self.addCleanup(setup.doCleanups)
        setup.missing()
        f = setup.f
        neutral = f.fixture.trade('neutral').json()['evaluation']
        response = f.editor.post('link_market', confirmation='KEEP SAVED ORDER')
        self.assertEqual(response.status_code, 200)
        response = f.editor.post('reorder', asset_id='player:a', to_position=1)
        self.assertEqual(response.status_code, 200)
        bootstrap = f.editor.client.get('/api/trades/workspace').json()['personalization']
        self.assertNotIn('b', bootstrap['values'])
        self.assertEqual(bootstrap['values']['a'], 500)
        for endpoint, kwargs in f.operations:
            result = f.fixture.trade('custom', endpoint=endpoint, **kwargs)
            self.assertEqual(result.status_code, 200, result.text[:250])
        after = f.fixture.trade('neutral').json()['evaluation']
        for field in ('market_evidence', 'lineup_impact', 'recommendation', 'generated_trade_eligible'):
            self.assertEqual(neutral[field], after[field])

    def test_browser_default_market_list_and_persisted_move(self):
        from tests import test_personal_trade_browser as browser_tests
        from tools.validation.browser_runtime import launch_chromium
        from playwright.sync_api import sync_playwright
        helper = browser_tests.PersonalTradeBrowserTests()
        fixture = helper.fixture()
        self.addCleanup(fixture.doCleanups)
        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                page, calls, errors = helper.page(browser, fixture, 320, 432)
                helper.edit_rankings_in_browser(page)
                page.reload()
                page.locator('#personal-active-method').click()
                page.locator('#personal-follow-help').wait_for()
                self.assertIn('Personal 500', page.locator('.personal-row').first.inner_text())
                self.assertEqual(fixture.editor.state()['adjusted_count'], 1)
                self.assertFalse(calls)
                self.assertFalse(errors)
            finally:
                browser.close()
