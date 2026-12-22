"""Exercise actual evaluation before checking both discovery paths."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import unittest
from unittest.mock import patch

from services.trade_franchise import assess
from services.trade_intelligence import _trade_for_eligible
from services.trade_search_policy import classify, rank_key


def side(starting, backups, loss):
    return dict(starting_qbs=starting, quarterbacks=backups,
                effects={p: dict(loss=loss) for p in starting}, conditional=False)


def check(*, goal='REBUILD', picks=((2027, 3),), competitive=True, multi=True,
          mean=-11, facts=None, weeks=None):
    return assess(dict(manager_strategy=dict(strategy=goal),
                       production_evidence=dict(mean_weekly_delta=mean, material_loss=mean < -4),
                       future_capital=dict(received=[dict(year=y, round=r) for y, r in picks])),
                  dict(production_evidence=dict(material_loss=True)),
                  ('QB', 'SUPER_FLEX' if multi else 'FLEX'),
                  weeks if weeks is not None else {8: (side(['q', 's'], ['b'], 2), side(['q', 'n'], [], 14), mean)},
                  {'n'}, {'q': 'Starter'}, dict(dict(contender=competitive, sells_qb=True), **(facts or {})), 2026)


class FranchiseTests(unittest.TestCase):
    def test_sale_without_cover(self):
        for picks in (((2027, 3),), ((2027, 4), (2028, 3))):
            plan = check(picks=picks)
            self.assertEqual(plan['headline'], 'HOLD YOUR QB')
            self.assertIn('11.00', plan['reason'])
            self.assertIn('Week 8', plan['reason'])

    def test_both_paths_guarded(self):
        for label in ('SMASH ACCEPT', 'WORTH PURSUING', 'FAIR / OPTIONAL'):
            for generated in (True, False):
                result = dict(legal=True, recommendation=label, generated_trade_eligible=generated,
                              legality=dict(execution_status='NO IDENTIFIED OWNERSHIP OR CAPACITY BLOCKER'),
                              dimensions=dict(counterparty_plausibility=dict(assessment='STRONG'),
                                              confidence=dict(assessment='HIGH')))
                self.assertTrue(_trade_for_eligible(result) if generated or label == 'FAIR / OPTIONAL'
                                else classify(result) == 'CREDIBLE RECOMMENDATION')
                result['franchise_decision'] = check()
                self.assertEqual(classify(result), 'STRATEGICALLY POOR')
                self.assertFalse(_trade_for_eligible(result))

    def test_premium_rebuild_and_successor(self):
        self.assertFalse(check(picks=((2027, 1),))['withhold'])
        self.assertFalse(check(picks=((2027, 2),), facts={'younger_starter': True})['withhold'])
        self.assertIsNone(check(multi=False, competitive=False, weeks={}))
        self.assertIsNone(check(weeks={}, facts={'eliminated': True}))
        self.assertIsNone(check(weeks={}, facts={'younger_starter': True}))

    def test_distant_capital_and_championship_cost(self):
        self.assertEqual(check(picks=((2029, 1),))['headline'], 'NEGOTIATE FOR MORE')
        self.assertFalse(check(picks=((2029, 1),), competitive=False)['withhold'])
        self.assertIsNone(check(weeks={}, picks=((None, 1),)))

    def test_conditional_coverage_compares_one_week_once(self):
        for goal in ('WIN NOW', 'RETOOL'):
            self.assertEqual(check(goal=goal, mean=6)['headline'], 'PROTECT YOUR QB DEPTH')
            self.assertFalse(check(goal=goal, mean=13)['withhold'])
            self.assertIsNone(check(goal=goal, mean=6, weeks={}))
            self.assertIsNone(check(goal=goal, mean=6, weeks={
                8: (side(['q'], ['b'], 2), dict(side(['q'], [], 14), conditional=True), 6)}))

    def test_benefit_exceeds_counterfactual_loss(self):
        # A real loss in the absence scenario alone does not outweigh the
        # larger starting gain. The backup cost must still travel with it.
        for gain, expected in [(12, False), (8, True), (7, True)]:
            observed = {8: (side(['q', 's'], ['b'], 10), side(['q', 'b'], [], 26), gain)}
            result = check(goal='RETOOL', mean=gain, weeks=observed)
            self.assertEqual(result['withhold'], expected)
            self.assertEqual(result['headline'], 'PROTECT YOUR QB DEPTH' if expected else 'CHECK QB COVER')

    def test_secondary_order_and_partner_limit(self):
        row = dict(evaluation=dict(recommendation='WORTH PURSUING'))
        risk = deepcopy(row)
        risk['evaluation']['franchise_decision'] = check(goal='RETOOL', mean=13)
        self.assertLess(rank_key(row), rank_key(risk))
        self.assertTrue(check(goal='WIN NOW', mean=13, facts={'partner_exposed': True})['partner'])

    def test_real_trade_sale_and_holdouts(self):
        from tests.test_capital_strategy_reconciliation import CapitalStrategyTests
        fixture = CapitalStrategyTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        d = fixture.data
        d['league'].update(status='in_season', roster_positions=['QB', 'SUPER_FLEX', 'BN', 'BN', 'BN'])
        d['league']['settings'].update(trade_deadline=8, disable_trades=0)
        fixture.points.update(a=30, b=23, c=10, d=15, f=17, e=1)
        # Two starters and a reserve become two starters without cover.
        for player in d['players'].values():
            player.update(status='Active')
        fixture.prices(a=300, e=50)
        d['teams'][1]['picks_owned'][1]['round'] = 3
        d['market_data']['pick_quotes']['FantasyCalc'][1]['round'] = 3
        fixture.publish()
        r = fixture.evaluate(['a', 'e'], ['c', '2028-R3-4'])
        self.assertEqual(r['provenance']['inputs']['decision_version'], 'franchise_v1')
        self.assertEqual(r['market_evidence']['sent']['total'], r['market_evidence']['received']['total'])
        self.assertEqual(r['decision_context']['verdict'], 'HOLD YOUR QB',
                         (r['recommendation'], r['decision_depth']['active'], r['reason_codes']))
        self.assertFalse(_trade_for_eligible(r))
        self.assertEqual(r['franchise_decision']['original'], 'WORTH PURSUING')

    def test_successor_quality_against_real_internal_options(self):
        from tests.test_capital_strategy_reconciliation import CapitalStrategyTests
        for score, round_number, hold in [(5, 2, True), (9, 2, True), (22, 2, False), (25, 3, False)]:
            with self.subTest(score=score, round_number=round_number):
                fixture = CapitalStrategyTests()
                self.addCleanup(fixture.doCleanups)
                fixture.setUp()
                d = fixture.data
                d['league'].update(status='in_season', roster_positions=['QB', 'SUPER_FLEX', 'BN', 'BN', 'BN'])
                d['league']['settings'].update(trade_deadline=7, disable_trades=0)
                fixture.points.update(a=28, b=21, e=9, c=score, d=18, f=12)
                for player in d['players'].values():
                    player.update(status='Active')
                fixture.prices(a=300, e=50)
                d['teams'][1]['picks_owned'][1].update(year=2027, round=round_number)
                d['market_data']['pick_quotes']['FantasyCalc'][1].update(year=2027, round=round_number)
                fixture.publish()
                r = fixture.evaluate(['a', 'e'], ['c', f'2027-R{round_number}-4'])
                self.assertEqual(r['lineup_impact']['active']['delta'], score - 28)
                self.assertEqual(r['franchise_decision']['withhold'], hold)
                self.assertEqual(_trade_for_eligible(r), not hold)
                self.assertEqual(r['recommendation'], 'HOLD YOUR QB' if hold else 'WORTH PURSUING')
                if hold:
                    self.assertIn('9.00', r['franchise_decision']['reason'])

    def test_historical_weekly_cost_and_late_pick(self):
        # Recorded individual lineup differences. The playoff subset must
        # never be added again to the seven-week average.
        from statistics import mean
        changes = [-18.9514, -11.518, -17.858, -4.9964, -1.0872, -11.6584, -6.9916]
        self.assertAlmostEqual(mean(changes), -10.437285714285716)
        self.assertEqual(round(sum(changes[3:]), 2), -24.73)
        cover = {13: (side(['old', 's'], ['r'], None), side(['n', 's'], [], None), changes[1])}
        call = check(mean=mean(changes), weeks=cover, competitive=False)
        self.assertTrue(call['withhold'])
        self.assertIn('10.44', call['reason'])
        self.assertIn('Week 13', call['reason'])
        self.assertFalse(check(mean=mean(changes), weeks=cover, picks=((2027, 1),))['withhold'])

    def test_conditional_bench_and_no_proven_starter(self):
        weeks = {4: (side(['old', 's'], [], 0), side(['s'], [], None), -8)}
        self.assertTrue(check(weeks=weeks, competitive=False)['withhold'])
        self.assertIsNone(check(weeks={}, competitive=False))
        self.assertFalse(check(weeks=weeks, competitive=False, multi=False)['withhold'])
        self.assertFalse(check(goal='WIN NOW', weeks=weeks, mean=8)['withhold'])

    def test_actual_matchup_and_no_opponent(self):
        import asyncio
        from services.matchup_season import prepare_season_matchups
        from services.trade_intelligence import evaluate_trade_request
        from src.core.intelligence.team_strength import prepare_for_data
        from tests.test_capital_strategy_reconciliation import CapitalStrategyTests

        stamp=datetime.now(timezone.utc)
        fixture=CapitalStrategyTests()
        fixture.setUp()
        try:
            data=fixture.data
            data["league"].update(status="in_season",roster_positions=["QB","RB","BN","BN","BN"],
                                  scoring_settings={"pass_yd":1,"rush_yd":1})
            data["league"]["settings"].update(trade_deadline=8,disable_trades=0)
            stats={"a":18,"b":17,"e":5,"c":7,"d":15,"f":8}
            roles={"a":"QB","b":"QB","e":"RB","c":"QB","d":"RB","f":"RB"}
            for t in data["teams"]:
                for p in t["players"]:
                    pid=p["id"]
                    p.update(position=roles[pid],fantasy_positions=[roles[pid]],
                             roster_slot="Starter" if pid in ("a","e","c","d") else "Bench")
                    data["players"][pid].update(position=roles[pid],fantasy_positions=[roles[pid]])
            schedule_rows=[dict(roster_id=rid,matchup_id=1,starters=ids,players=[p["id"]
                                  for p in data["teams"][rid-1]["players"]],points=0,starters_points=[0,0])
                           for rid,ids in [(1,["a","e"]),(2,["c","d"])]]
            async def read_fixture(path):
                return schedule_rows if "/matchups/" in path else []
            data["season_matchups"]=asyncio.run(prepare_season_matchups(data["league"], 2, schedule_rows,
                                                        read_fixture, observed_at=stamp.isoformat()))
            request=dict(active_roster_id=1,partner_roster_id=2,assets_sent=["b"],assets_received=["f"],strategy="WIN NOW")
            for scenario in ("lead-reversal","keep-projected-edge","no-confirmed-opponent"):
                stats["a"]=18 if scenario=="lead-reversal" else 25
                if scenario=="no-confirmed-opponent":
                    data.pop("season_matchups")
                weeks={week:[dict(player_id=pid,season=2026,week=week,
                                  player={"position":roles[pid]},updated_at=stamp.isoformat(),
                                  stats={"pass_yd" if roles[pid]=="QB" else "rush_yd":1.0*score})
                             for pid,score in stats.items()] for week in (2,3,4,5)}
                fixture.reader.publish_horizon(weeks,data=data,league_id="league-1",season=2026,current_week=2)
                with patch("services.global_evidence.retained_global_evidence",return_value=None):
                    prepare_for_data(fixture.reader,data)
                r=evaluate_trade_request(data,request,projection_reader=fixture.reader)["evaluation"]
                production={side:r["lineup_impact"][side]["delta"] for side in ("active","partner")}
                self.assertEqual(production, {"active":3, "partner":10})
                review=(r.get("decision_depth") or {}).get("strategy")
                if scenario == 'lead-reversal':
                    self.assertIn("projected lead", str(review))
                    self.assertEqual(r['decision_context']['verdict'], "CHECK THE TIMING")
                    self.assertFalse(_trade_for_eligible(r))
                    self.assertFalse(r['generated_trade_eligible'])
                else:
                    self.assertNotEqual(r['recommendation'], "CHECK THE TIMING")
                    self.assertTrue(r['generated_trade_eligible'])
        finally:
            fixture.doCleanups()
