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
