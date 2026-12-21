"""Replacement sensitivity versus an independent full re-solve and recorded Week 13 evidence."""
import random
import unittest
from dataclasses import replace
from types import SimpleNamespace

from services.trade_depth import _capacity_note, phase_depth
from services.trade_exchange_candidates import tier_down
from src.core.intelligence.decision_depth import cover, league_depth
from src.core.trade_intelligence.lineup import optimal_legal_lineup
from tests import test_trade_exchange_candidates as exchange
from tests import test_roster_space_planner as planner


def player(pid, position, points, *also):
    return dict(id=pid, position=position, projected_points=points,
                fantasy_positions=[position, *also])


class DecisionDepthTests(unittest.TestCase):
    def coverage(self, slots, pool):
        best = optimal_legal_lineup(pool, slots)
        self.assertTrue(best.available)
        result = cover([vars(e) for e in best.entries], pool)
        self.assertIsNotNone(result)
        for pid, effect in result['effects'].items():
            redo = optimal_legal_lineup([p for p in pool if p['id'] != pid], slots)
            if redo.available:
                self.assertAlmostEqual(best.projected_points - redo.projected_points, effect['loss'], places=4)
                self.assertNotIn(effect['entrant'], result['effects'])
            else:
                self.assertIsNone(effect['loss'])
        return result

    def test_superflex_uses_eligible_non_qb_and_distinct_starters(self):
        pool = [player('elite', 'QB', 22), player('other', 'QB', 18), player('flex', 'TE', 14)]
        after = self.coverage(['QB', 'SUPER_FLEX'], pool)
        self.assertEqual(after['quarterbacks'], [])
        self.assertEqual(after['effects']['elite']['loss'], 8)
        self.assertEqual(self.coverage(['QB'], pool)['quarterbacks'], ['other'])
        self.assertIsNone(self.coverage(['QB', 'QB'], pool)['effects']['elite']['entrant'])

    def test_single_absence_matches_full_optimizer_including_flex_chains(self):
        rng = random.Random(2357)
        slots = ['QB', 'RB', 'WR', 'TE', 'FLEX', 'SUPER_FLEX']
        for _ in range(12):
            pool = [player(str(i), pos, rng.randint(-3, 25)) for i, pos in
                    enumerate(['QB', 'RB', 'WR', 'TE', 'QB', 'RB', 'WR', 'TE'])]
            pool.append(player('shared', 'WR', 13, 'RB', 'TE'))
            self.coverage(slots, pool)

    def test_missing_zero_and_negative_never_equal_an_open_slot(self):
        pool = [player('starter', 'QB', 20), player('unknown', 'QB', None)]
        self.assertEqual(self.coverage(['QB'], pool)['quarterbacks'], [])
        pool.extend([player('zero', 'QB', 0), player('negative', 'QB', -6)])
        result = self.coverage(['QB'], pool)
        self.assertEqual(result['quarterbacks'], ['zero', 'negative'])
        self.assertEqual(result['effects']['starter']['loss'], 20)
        self.assertEqual(self.coverage(['QB'], pool[:2] + pool[-1:])['effects']['starter']['loss'], 26)

    def test_bye_reserves_injury_and_week_without_projection(self):
        ids = ['one', 'two', 'out', 'bye', 'taxi', 'missing', 'stale']
        rows = {pid: dict(position='QB', canonical_projection=15, compatible=True,
                          availability='active') for pid in ids}
        rows['out']['availability'] = 'out'
        rows['missing']['canonical_projection'] = None
        rows['stale']['compatible'] = False
        source = dict(rosters={'active': {'post': ids}}, weeks={'4': dict(players=rows)})
        raw = dict(coverage=dict(excluded_player_ids=['taxi']), known_bye_player_ids=['bye'])
        view = dict(state='complete', entries=[dict(slot='QB', position='QB', asset_id='one', projected_points=15)])
        def run():
            return phase_depth(source, 'active', 4, 'post', view, raw)
        self.assertEqual(run()['quarterbacks'], ['two'])
        raw['known_bye_player_ids'].append('two')
        self.assertEqual(run()['quarterbacks'], [])
        view['state'] = 'partial'
        self.assertIsNone(run())

    def test_no_simultaneous_flex_credit_or_free_agent_inference(self):
        row = dict(available=True, optimal=dict(entries=[dict(asset_id='a', position='K', projected_points=7)]),
                   reserve_capacity=dict(entries=[dict(asset_id='b', position='K', projected_points=-1)],
                                         supported_slots=1, qualification=dict(calculation_supported=True)))
        self.assertEqual(league_depth({1: row}, 2), [])
        self.assertIn('-1.00', league_depth({1: row}, 1)[0])
        row['reserve_capacity']['entries'][0]['asset_id'] = 'a'
        self.assertEqual(league_depth({1: row}, 1), [])

    def test_capacity_preview_needs_real_eligibility_and_respects_locks(self):
        fixture = planner.RosterSpaceTests()
        fixture.setUp()
        data, team = fixture.data, fixture.team
        ids = [p['id'] for p in team['players']]
        c = dict(rosters=dict(active=dict(roster_id=str(team['roster_id']), post=ids + ['addition'])))
        cap = dict(additional_spots_to_resolve=1, configured_active_slots=22, pre_active_players=22)
        result = dict(multi_horizon_impact=dict(sides=dict(active=dict(roster_capacity=cap),
                                                            partner=dict(roster_capacity=cap))))
        def note(*protected):
            return _capacity_note(data, result, 'active', set(protected), c)
        self.assertIn('Player 1 to IR', note())
        self.assertIn('Player 0 to Taxi', note('player:p1'))
        self.assertNotIn('Preview', note('p1', 'p0'))
        self.assertNotIn('Player', _capacity_note(data, result, 'partner', set(), c))
        data['players_fetched_at'] = None
        self.assertNotIn('Preview', note())

    def test_frozen_allen_trade_for_and_recorded_production(self):
        # Archive 75ae286f, independent.json. Only entering/leaving starters
        # contribute to the delta. Week 13 Lawrence was out, Stroud entered.
        asset = exchange.player
        sent = [asset('4984', 'QB', 859, 2), asset('7694', 'TE', 198, 2),
                replace(exchange.selection('2029-R2-2', 268), source_roster_id=2,
                        original_roster_id=2, current_owner_id=2)]
        target = asset('7523', 'QB', 597, 6)
        receive = [target, asset('7547', 'WR', 719, 6)]
        profile = dict(teams={'2': exchange.team(['4984'], ['4984'], ['4984', '7694'], ['4984'], ['4984']),
                              '6': exchange.team(['7547'], ['7547', '7523'], ['7547'],
                                                 ['7547', '7523'], ['7547', '7523'])})
        admission = SimpleNamespace(capacity_supported=True, active={2: {'4984', '7694'}, 6: {'7523', '7547'}},
                                    allows=lambda *args: True)
        proposal, = tier_down(2, 6, sent, receive, target, profile, admission)
        self.assertEqual(tuple(sent), proposal.assets_sent)
        self.assertEqual(tuple(receive), proposal.assets_received)
        self.assertEqual([sum(a.trade_value for a in side) for side in (sent, receive)], [1325, 1316])
        ours = [21.345 + 16.7636 - 20.593 - 8.896, 19.011 + 23.034 - 10.055 - 19.9746,
                18.682 + 16.4576 - 12.461 - 22.6396, 21.3696 + 19.201 - 12.977 - 21.0106,
                19.7032 + 20.507 - 25.9376 - 13.049]
        theirs = [20.593 - 21.345, 9.994 + 19.9746 - 23.034 - 17.2308,
                  12.461 + 22.6396 - 18.682 - 12.9958, 21.0106 + 10.768 - 21.3696 - 19.201,
                  25.9376 + 11.585 - 19.7032 - 20.507]
        for values, expected in [(ours, [8.62, 5.70, 19.86]), (theirs, [-0.75, -3.82, -18.35])]:
            self.assertEqual([round(x, 2) for x in (values[0], sum(values) / 5, sum(values[1:]))], expected)
