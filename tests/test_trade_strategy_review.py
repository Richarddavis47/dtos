"""Independent decision examples. No provider, probability or price model."""
from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import patch

from services.trade_search_policy import rank_key
from services.trade_strategy_review import matchup, portfolio, review


class StrategyReviewTests(TestCase):
    def setUp(self):
        self.view = dict(league_id='L', season='2026', projection_generation='current',
                         scoring_profile_id='format', sides={})
        self.ours = dict(manager_strategy=dict(strategy='REBUILD', source='explicit_manager'),
                         competitive_window=dict(classification='Contender'),
                         production_evidence=dict(mean_weekly_delta=-4, material_loss=True),
                         projection_coverage_complete=True,
                         future_capital=dict(received=[{}], assessment=dict(meaningful_gain=True)))
        self.other = dict(projection_coverage_complete=True,
                          competitive_window=dict(classification='Contender'),
                          horizons=dict(playoff_window=dict(availability='complete', delta=-12)))
        self.result = dict(legality=dict(ownership_and_identity_valid=True),
                           provenance=dict(inputs=dict(active_roster_id=2, partner_roster_id=7, league_id='L')),
                           lineup_detail_context=self.view.copy(),
                           dimensions=dict(strategic_fit=dict(active=self.ours, partner=self.other)))
        self.data = dict(week=14, league=dict(season=2026, league_id='L'))

    def test_equal_pick_tie_ignores_provenance_and_respects_identity(self):
        def offer(origin, digest):
            return dict(proposal=dict(partner_roster_id=2, assets_sent=['a'],
                                      assets_received=['b', f'2029-R1-{origin}']),
                        evaluation=dict(provenance=dict(evaluation_id=digest)))
        for ids in [('a', 'z'), ('z', 'a')]:
            a, b = offer(2, ids[0]), offer(10, ids[1])
            self.assertLess(rank_key(a), rank_key(b))
            b['proposal']['assets_received'].reverse()
            self.assertLess(rank_key(a), rank_key(b))
            b['proposal_presentation'] = dict(receive=[dict(kind='pick', asset_id='2029-R1-10', exact_slot=3)])
            self.assertLess(rank_key(b), rank_key(a))

    def test_portfolio_requires_compatible_complete_ledger(self):
        raw = dict(league='L', roster=2, assessment_season=2026, seasons=[2027, 2029],
                   before=[[2027, 1, 2], [2027, 2, 7]], sent=[[2027, 1, 2]],
                   received=[[2029, 1, 7]], complete=True, generation='verified')
        def exercise(**changes):
            return portfolio(dict(parts=(json.dumps(raw | changes),)), 'L', 2, 2026)
        self.assertIn('last 2027 first', exercise()[0])
        self.assertIn('franchise #7', exercise()[-1])
        self.assertIn('All 2 remaining', ' '.join(exercise(received=[[2027, 2, 8]])))
        for change in [dict(complete=False), dict(roster=7), dict(league='other'),
                       dict(assessment_season=2025), dict(before=[None]), dict(sent=[[2027, 1, 8]])]:
            self.assertEqual(exercise(**change), [])

    def test_matched_margin_and_mutual_improvement(self):
        def side(pre, post):
            return {14: dict(phases=dict(pre=dict(state='complete', total=pre),
                                         post=dict(state='complete', total=post)))}
        self.view['sides'] = dict(active=side(104, 108), partner=side(100, 112))
        text, flips = matchup(self.view, 14, 'playoff')
        self.assertTrue(flips)
        self.assertIn('+4.00 → -4.00', text)
        self.view['sides']['partner'] = side(100, 103)
        self.assertIn('Both improve', matchup(self.view, 14, 'scheduled')[0])
        self.view['sides']['partner'][14]['phases']['pre']['state'] = 'partial'
        self.assertIsNone(matchup(self.view, 14, 'scheduled'))

    def test_rebuild_can_cost_cover_without_changing_prices_or_verdict(self):
        original = deepcopy(self.result)
        facts = review(self.result, self.view, self.data, dict(active=dict(lost_qb_weeks=(14,))))
        self.assertIn('QB cover', facts['lead'])
        self.assertIn('12.00', ' '.join(facts['lines']))
        self.assertIn('compete now', ' '.join(facts['lines']))
        self.assertEqual(original, self.result)

    def test_retool_insurance_depends_on_observed_loss(self):
        self.ours['manager_strategy']['strategy'] = 'RETOOL'
        self.other.clear()
        self.assertIsNone(review(self.result, self.view, self.data, {})['lead'])
        self.assertIn('playable QB', review(self.result, self.view, self.data,
                                             dict(active=dict(lost_qb_weeks=[16])))['lead'])

    def test_win_now_playoff_benefit_and_elimination(self):
        self.ours.update(manager_strategy=dict(strategy='WIN NOW'), future_capital=dict(sent=[{}]),
                         horizons=dict(playoff_window=dict(availability='complete', delta=11.125)))
        self.assertIn('11.12', ' '.join(review(self.result, self.view, self.data, {})['lines']))
        with patch('services.trade_strategy_review._schedule', return_value=({}, {2, 7})):
            result = review(self.result, self.view, self.data, {})
            self.assertIn('over', result['lead'])
            self.assertNotIn('11.12', str(result))
            self.assertNotIn('12.00', str(result))

    def test_optional_missing_stale_and_partial(self):
        for data in [None, {}, {'league': []}, {'league': {'season': 2025, 'league_id': 'L'}}]:
            self.assertEqual(review(self.result, self.view, data, {}), {})
        self.assertEqual(review(self.result, dict(self.view, projection_generation='old'), self.data, {}), {})
        self.ours['projection_coverage_complete'] = False
        self.assertNotIn('4.00', str(review(self.result, self.view, self.data, {})))
