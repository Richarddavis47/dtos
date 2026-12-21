"""Regression cases for late-phase discovery. No recommendation mocks."""
from dataclasses import replace
from types import SimpleNamespace
import unittest

from services.trade_exchange_candidates import capital_swaps, tier_down
from services.recommended_trade_search import construct
from src.core.intelligence import TradeAsset


def player(pid, position, price, owner=1):
    return TradeAsset(pid, 'player', pid, position, None, None, price, None, 0, owner, trade_value=price)


def selection(pid='2029-R2-3', price=100):
    return replace(player(pid, None, price), kind='pick', original_roster_id=3,
                   current_owner_id=1, season=2029, round=2)


def team(*weeks):
    return {'weekly': {str(i): {'available': True, 'optimal': {'entries': [
        {'asset_id': asset} for asset in starters]}} for i, starters in enumerate(weeks)}}


class ExchangeCandidateTests(unittest.TestCase):
    def setUp(self):
        self.sent = [player('star', 'QB', 700), player('bench', 'TE', 105),
                     player('flex', 'RB', 100), player('backup', 'RB', 101), selection()]
        self.target = player('target', 'QB', 400, 2)
        self.incoming = [self.target, player('upgrade', 'WR', 500, 2)]
        self.teams = {'1': team(['star', 'flex'], ['star', 'other']),
                      '2': team(['target', 'upgrade'], ['target', 'upgrade'])}
        self.admission = SimpleNamespace(capacity_supported=True, active={
            1: {'star', 'flex', 'bench', 'backup'}, 2: {'target', 'upgrade'}},
            allows=lambda a, b, g, h: True)

    def options(self):
        return tier_down(1, 2, self.sent, self.incoming, self.target, {'teams': self.teams}, self.admission)

    def test_trade_for_diversifies_secondary_positions_at_the_same_anchors(self):
        before = self.options()
        self.sent.reverse()
        self.assertEqual(self.options(), before)
        self.assertEqual([[a.asset_id for a in p.assets_sent] for p in before],
                         [['star', 'flex', '2029-R2-3'], ['star', 'bench', '2029-R2-3']])
        for p in before:
            self.assertEqual(list(p.assets_received), self.incoming)
            self.assertEqual(p.assets_sent[-1].original_roster_id, 3)

    def test_tier_down_requires_supported_weeks_and_real_active_capacity(self):
        self.teams['2']['weekly']['0']['available'] = False
        self.assertEqual(self.options(), [])
        self.teams['2']['weekly']['0']['available'] = True
        self.admission.active[1].remove('star')
        self.assertEqual(self.options(), [])
        self.admission.active[1].add('star')
        self.admission.allows = lambda *args: False
        self.assertEqual(self.options(), [])

    def test_no_tier_down_from_unsupported_or_excessive_pick(self):
        for picks in [[], [selection(price=0)], [selection(price=400)]]:
            self.sent = self.sent[:4] + picks
            self.assertEqual(self.options(), [])

    def test_complementary_capital_needs_both_donors_and_keeps_locks(self):
        def opportunity(pid, pos):
            return {'asset_id': pid, 'position': pos,
                    'weeks': [{'incoming_projection': 14, 'baseline_projection': 9}]*2}
        give, take = opportunity('receiver', 'WR'), opportunity('passer', 'QB')
        ours = {'receiver': player('receiver', 'WR', 310)}
        theirs = {'passer': player('passer', 'QB', 400, 2)}
        def options(weeks):
            return capital_swaps([give], [take], weeks, team(['other'], ['passer']),
                                 ours, theirs, [selection()])
        self.assertFalse(options(team(['receiver'], ['receiver'])))
        self.assertEqual(len(options(team(['other'], ['receiver']))), 1)
        thesis = dict(partner_id=2, send=give, receive=take, pick_id='2029-R2-3')
        ws = dict(active_roster_id=1, pools={1: [*ours.values(), selection()], 2: list(theirs.values())},
                  candidate_admission=self.admission)
        self.assertEqual(len(construct(ws, thesis, set(), set(), search_phase=2)), 1)
        for protected, excluded in [({'2029-R2-3'}, set()), (set(), {'2029-R2-3'})]:
            self.assertFalse(construct(ws, thesis, protected, excluded, search_phase=2))

    def test_rebuild_spare_weeks_reject_unproven_donor_availability(self):
        from services.trade_exchange_candidates import spare_weeks
        donor = team(['other'], ['other'], ['starter'])
        donor['weekly']['1']['available'] = False
        witnessed = {'weeks': [{'week': n, 'donor_optimal_starter': n == 2} for n in range(4)]}
        self.assertEqual(spare_weeks(witnessed, donor), 1)
        donor['weekly']['1']['available'] = True
        self.assertEqual(spare_weeks(witnessed, donor), 2)

    def test_rebuild_shortlist_retains_repeat_recipient_opportunity(self):
        from unittest.mock import patch
        from services import trade_intelligence as trade
        from services.recommended_trade_search import discover
        from src.core.intelligence.team_strength import prepare_for_data
        from tests.test_capital_strategy_reconciliation import CapitalStrategyTests

        fixture = CapitalStrategyTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        # A one-week reserve edges the buyer's starter once. The second reserve
        # would help four times and starts for the seller only in the last week.
        for week, rows in fixture.payloads.items():
            for row in rows:
                if row['player_id'] in ('a', 'b', 'e'):
                    row['stats']['pass_yd'] = {'a': 16 if week < 5 else 5,
                                               'b': 9 if week == 2 else 4, 'e': 12}[row['player_id']]
        data = fixture.data
        fixture.reader.publish_horizon(fixture.payloads, data=data, league_id='league-1', season=2026, current_week=2)
        with patch('services.global_evidence.retained_global_evidence', return_value=None):
            prepare_for_data(fixture.reader, data)
        workspace = trade.build_trade_workspace(data, 1)
        trade._requested_strategy(workspace, {'strategy': 'REBUILD'})
        def lead(locks):
            report = discover(data, workspace, fixture.reader, locks, set())
            return report['theses'][0]['send']['asset_id']
        self.assertEqual(lead(set()), 'e')
        self.assertEqual(lead({'e'}), 'b')
