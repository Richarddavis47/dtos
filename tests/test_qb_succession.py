"""Paired availability scenarios on pinned evidence and the full bilateral evaluator."""
from unittest import TestCase

from services.trade_depth import phase_depth
from services.trade_franchise import _succession
from services.trade_intelligence import _trade_for_eligible
from services.trade_search_policy import classify
from services.trade_strategy_review import _season_context
from src.core.projection_intelligence.service import player_availability
from tests.test_trade_franchise import check, side


def sale(test, *, uncertain='', slot='SUPER_FLEX', best_ball=0, score=5, rd=3,
         position=None, status='Questionable', missing=None):
    from tests.test_capital_strategy_reconciliation import CapitalStrategyTests
    fx = CapitalStrategyTests()
    test.addCleanup(fx.doCleanups)
    fx.setUp()
    data = fx.data
    slots = ['QB'] + ([slot] if slot else []) + ([position] if position else [])
    data['league'].update(status='in_season', roster_positions=slots + ['BN'] * 4)
    data['league']['settings'].update(trade_deadline=7, disable_trades=0, best_ball=best_ball)
    fx.points.update(a=28, b=21, e=9, c=score, d=18, f=12)
    if position:
        for t, pid in zip(data['teams'], ('x', 'y')):
            t['players'].append(dict(id=pid, position=position, name=pid, roster_slot='Starter'))
            data['players'][pid] = dict(position=position, full_name=pid, age=26)
            fx.points[pid] = 12
    for pid, row in data['players'].items():
        row.update(status='Active', injury_status=status if pid in uncertain else None)
    fx.prices(a=300, e=50)
    data['teams'][1]['picks_owned'][1].update(year=2027, round=rd)
    data['market_data']['pick_quotes']['FantasyCalc'][1].update(year=2027, round=rd)
    if missing:
        del fx.points[missing]
    fx.publish()
    return fx.evaluate(['a', 'e'], ['c', f'2027-R{rd}-4'])


def phase(status='active', points=8, *, compatible=True, byes=(), position='QB'):
    players = {p: dict(position='QB', compatible=True, availability='active', canonical_projection=15)
               for p in ('a', 'b')}
    players['b'].update(position=position, canonical_projection=points, availability=status, compatible=compatible)
    context = dict(rosters={'active': dict(pre=list(players))}, weeks={'1': dict(players=players)})
    entries = [dict(asset_id='a', slot='QB', position='QB', projected_points=15)]
    return phase_depth(context, 'active', 1, 'pre', dict(state='complete', entries=entries),
                       dict(known_bye_player_ids=byes))


class SuccessionTests(TestCase):
    def held(self, r):
        self.assertEqual(r['decision_context']['verdict'], 'HOLD YOUR QB', r.get('reason_codes'))
        self.assertEqual(classify(r), 'STRATEGICALLY POOR')
        self.assertFalse(r['generated_trade_eligible'])
        self.assertFalse(_trade_for_eligible(r))

    def test_retained_outgoing_incoming_and_multiple_starters(self):
        for slot, bb in [('SUPER_FLEX', 0), ('QB', 0), ('SUPER_FLEX', 1)]:
            for ids in ('', 'b', 'a', 'c', 'abc'):
                with self.subTest(slot=slot, bb=bb, ids=ids):
                    r = sale(self, uncertain=ids, slot=slot, best_ball=bb)
                    self.assertEqual(r['lineup_impact']['active']['delta'], -23)
                    self.held(r)
                    self.assertEqual('assumes' in r['franchise_decision']['reason'], bool(ids))

    def test_unrelated_starters(self):
        for pos in ('WR', 'TE', 'RB'):
            for ids in ('', 'x', 'xb'):
                with self.subTest(position=pos, ids=ids):
                    r = sale(self, position=pos, uncertain=ids)
                    self.held(r)
                    self.assertEqual(r['lineup_impact']['active']['delta'], -23)
                    if ids == 'x':
                        self.assertIn('starters play', r['franchise_decision']['reason'])

    def test_supported_successor_premium_and_one_qb(self):
        for options in [dict(score=25), dict(rd=1), dict(slot=None)]:
            with self.subTest(options=options):
                result = sale(self, uncertain='b', **options)
                self.assertTrue(_trade_for_eligible(result), result['recommendation'])
                self.assertNotEqual(result['recommendation'], 'HOLD YOUR QB')

    def test_questionable_acquisition_cannot_prove_repeated_succession(self):
        from types import SimpleNamespace
        for pending in ((), ('n',), ('wr',)):
            obs = {w: (side(['q','s'], ['b'], 3), dict(side(['q','n'], [], 8),
                       conditional=bool(pending), conditional_starters=pending), -8) for w in (1, 2)}
            players = {k: dict(canonical_projection=v) for k,v in dict(q=17,n=19,b=7).items()}
            context = dict(weeks={str(w): dict(players=players) for w in obs})
            outcome = _succession(obs, context, {'n': SimpleNamespace(age=25)},
                                  [SimpleNamespace(position='QB', asset_id='player:s', age=31)])
            self.assertEqual(outcome['proven_role'], 'n' not in pending)

    def test_bench_uncertainty_is_not_insurance(self):
        for status in ('questionable', 'doubtful'):
            pre = phase(status)
            self.assertEqual(pre['quarterbacks'], [])
            self.assertEqual(pre['conditional_bench'], {'b'})
            post = side(['q'], [], None)
            self.assertTrue(check(weeks={1: (pre, post, -8)}, competitive=False)['withhold'])
            self.assertIsNone(check(weeks={1: (pre, post, -8)}, competitive=False, picks=((2027,1),)))
            self.assertFalse(phase(status, position='WR')['conditional_bench'])

    def test_out_unprojected_bye_stale_and_recovery(self):
        for unavailable in [phase('out'), phase('unknown'), phase('ir'), phase('suspended'),
                            phase('pup'), phase('inactive'), phase('retired'), phase(points=None),
                            phase('questionable', compatible=False), phase(byes=['b'])]:
            self.assertFalse(unavailable['conditional_bench'])
            self.assertFalse(unavailable['quarterbacks'])
        for pts in (8, 0, -1):
            self.assertEqual(phase(points=pts)['quarterbacks'], ['b'])

    def test_status_conflict_and_unknown(self):
        for status in ('Out', 'IR', 'PUP', 'Suspended'):
            self.assertEqual(player_availability(dict(status=status, injury_status='Q'), {}), status.lower())
        self.assertEqual(player_availability(dict(team='ABC'), {}), 'unknown')
        self.assertEqual(player_availability(dict(status='Active', injury_status='D'), {}), 'doubtful')

    def test_every_week_must_be_checked(self):
        a = side(['q','s'], ['b'], 1)
        after = side(['q','n'], [], 3)
        weeks = {1:(a,after,-8), 2:(a,side(['q','b'], [], 4),-9)}
        facts = dict(younger_starter=True)
        self.assertEqual(check(weeks=weeks, picks=((2027,2),), facts=facts)['headline'], 'HOLD YOUR QB')

    def test_risk_and_bilateral_upside_are_distinct(self):
        for goal in ('RETOOL', 'WIN NOW'):
            for cost, held in ((14, True), (8, False)):
                pre = side(['q','s'], ['b'], 2)
                post = dict(side(['q','n'], [], cost), conditional=True, conditional_starters=('wr',))
                plan = check(weeks={8:(pre, post, 6)}, goal=goal, mean=6)
                self.assertEqual(plan['withhold'], held)
                self.assertIn('assumes', plan['reason'])

    def test_contradictory_record_and_scoring_are_both_visible(self):
        teams = [dict(roster_id=i, wins=i, losses=5-i, ties=0, points_for=100-i) for i in range(1,5)]
        data = dict(teams=teams, week=6, league=dict(status='in_season', total_rosters=4,
                    settings=dict(last_scored_leg=5)))
        self.assertIn('1–4 and #1', _season_context(data, 1, 'REBUILD'))
        self.assertIn('4–1 and #4', _season_context(data, 4, 'WIN NOW'))
        self.assertIsNone(_season_context(data, 1, 'WIN NOW'))
        self.assertIsNone(_season_context(data, 4, 'RETOOL'))
        teams[1]['points_for'] = 99
        self.assertIn('tied for #1', _season_context(data, 1, 'REBUILD'))
        teams[2]['wins'] = 1
        self.assertIsNone(_season_context(data, 1, 'REBUILD'))
        self.assertIsNone(_season_context(dict(data, teams=teams[:-1]), 1, 'REBUILD'))

    def test_retool_tradeoff_preserves_the_lead(self):
        from tests.test_trade_strategy_review import StrategyReviewTests
        fixture = StrategyReviewTests()
        fixture.setUp()
        fixture.other.clear()
        fixture.ours['manager_strategy']['strategy'] = 'RETOOL'
        for mean, text in [(-4, '4.00'), (0, 'level'), (1, '+1.00')]:
            fixture.admitted['active']['mean_weekly_delta'] = mean
            review = fixture.exercise(fixture.result, fixture.view, fixture.data, {})
            self.assertIsNone(review['lead'])
            self.assertIn(text, ' '.join(review['lines']))
            self.assertIn('Retool', ' '.join(review['lines']))

    def test_missing_starter_cannot_support_a_scenario(self):
        for exclusion in [dict(known_bye_player_ids=['q']), dict(coverage=dict(excluded_player_ids=['q'])), {}]:
            player = dict(position='QB', compatible=True, availability='active',
                          canonical_projection=12 if exclusion else None)
            context = dict(rosters={'active':dict(pre=['q'])}, weeks={'6':dict(players={'q':player})})
            entries = [dict(asset_id='q', slot='QB', position='QB', projected_points=12)]
            self.assertIsNone(phase_depth(context, 'active', 6, 'pre',
                                         dict(state='complete', entries=entries), exclusion))

    def test_recovering_and_unavailable_qbs(self):
        for pid in ('b', 'c', 'a'):
            self.held(sale(self, uncertain=pid, status='Doubtful'))
        for pid in ('x', 'c'):
            r = sale(self, uncertain=pid, status='Out', position='WR')
            self.assertFalse(_trade_for_eligible(r))
        self.held(sale(self))

    def test_conditional_reserve_play_scenario_and_better_return(self):
        for slot in ('QB', 'SUPER_FLEX'):
            r = sale(self, uncertain='e', slot=slot, rd=2)
            self.held(r)
            self.assertIn('If your backup plays', r['franchise_decision']['reason'])
            self.assertTrue(_trade_for_eligible(sale(self, uncertain='e', slot=slot, score=22, rd=2)))

    def test_missing_departing_reserve_cannot_improve_the_offer(self):
        for slot in ('SUPER_FLEX', 'QB'):
            result = sale(self, slot=slot, missing='e')
            self.held(result)
            self.assertIn('incomplete evidence', result['franchise_decision']['reason'])
            self.assertNotIn('lost_qb_weeks', result['decision_depth']['active'])
            self.assertEqual(result['lineup_impact']['active']['delta'], -23)
            self.assertTrue(_trade_for_eligible(sale(self, slot=slot, missing='e', rd=1)))

    def test_unverified_unchanged_bench_is_not_a_lost_asset(self):
        for p in (phase(points=None), phase('unknown'), phase(compatible=False)):
            self.assertEqual(p['unverified_bench'], {'b'})
            self.assertIsNone(check(weeks={2: (p, p, -8)}, competitive=False))
        self.assertFalse(phase(byes=['b'])['unverified_bench'])
        self.assertFalse(phase(points=None, position='WR')['unverified_bench'])
