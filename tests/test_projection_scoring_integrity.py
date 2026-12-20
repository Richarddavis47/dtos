"""Independent hand checks for role, coverage, generation and delivery."""
import math
import tempfile
import unittest
from pathlib import Path

from services.player_week_evidence import player_projection
from src.core.projection_intelligence.scoring import (
    fantasy_points, first_down_notice, score_projection, sleeper_web_display,
)
from src.core.projection_intelligence.service import (
    ProjectionService, projection_row_compatible, snapshot_compatibility,
)
from src.core.projection_intelligence.sleeper_provider import (
    SleeperProjectionSchemaError, parse_projection_feed,
)
from src.core.trade_intelligence.lineup import optimal_legal_lineup


def record(stats, role="WR", pid="a", week=12):
    return dict(player_id=pid, player={"position": role}, stats=stats, season=2026, week=week)


class ProjectionScoringIntegrityTests(unittest.TestCase):
    def test_return_units_and_roles(self):
        settings = dict(pr_yd=.025, kr_yd=.02, def_pr_yd=.1, def_kr_yd=.2,
                        def_st_td=4, st_td=6)
        stats = dict(pr_yd=1.08, kr_yd=10, def_kr_yd=24.97, def_pr_yd=2,
                     st_td=.1, def_st_td=.5, pr_td=.1)
        self.assertAlmostEqual(fantasy_points(stats, settings, 'WR'), .027 + .2 + .6)
        self.assertAlmostEqual(fantasy_points(stats, settings, 'DEF'), 4.994 + .2 + 2)
        self.assertIsNone(fantasy_points({'def_kr_yd': 8.44}, settings, 'RB'))
        self.assertIsNone(fantasy_points({'pr_yd': 1.08}, settings, 'DEF'))
        self.assertIsNone(fantasy_points({'pr_td': 1}, settings, 'WR'))

    def test_sparse_zero_and_negative(self):
        weights = dict(def_kr_yd=0, pts_allow_21_27=-2, sack=1, rush_yd=.1, fum_lost=-2)
        for stats in ({}, {'def_kr_yd': 8.44}, {'pts_std': 10}, {'fgm': 1}, {'sack': 1}):
            self.assertIsNone(fantasy_points(stats, weights, 'RB'))
            self.assertIsNone(sleeper_web_display(stats, weights, list(stats), 'RB'))
        self.assertEqual(fantasy_points({'rush_yd': 0}, weights, 'RB'), 0)
        self.assertEqual(fantasy_points({'pass_yd': 30}, {'pass_yd': 0}, 'QB'), 0)
        self.assertIsNone(fantasy_points({'pass_yd': 30}, {'pass_yd': 0, 'pass_td': 4}, 'QB'))
        self.assertIsNone(fantasy_points({'pass_yd': 30}, {'pass_td': 0}, 'QB'))
        self.assertEqual(fantasy_points({'rush_yd': 20, 'fum_lost': 1}, weights, 'RB'), 0)
        self.assertEqual(fantasy_points({'fum_lost': 1}, weights, 'RB'), -2)
        self.assertEqual(fantasy_points({'pts_allow_21_27': 1}, weights, 'DEF'), -2)

    def test_position_bonuses_apply_once(self):
        weights = dict(rec=.5, bonus_rec_te=1, bonus_rec_rb=.25, bonus_rec_wr=.1,
                       rush_td=6, bonus_rush_td_qb=2)
        for role, expected in [('WR', 2.4), ('TE', 6), ('RB', 3), ('QB', 2)]:
            self.assertEqual(fantasy_points({'rec': 4}, weights, role), expected)
            self.assertEqual(fantasy_points({'rec': 4, 'bonus_rec_te': 4,
                'bonus_rec_rb': 4, 'bonus_rec_wr': 4}, weights, role), expected)
        self.assertEqual(fantasy_points({'rec': 4, 'bonus_rec_rb': 0}, weights, 'RB'), 2)
        self.assertEqual(fantasy_points({'rush_td': .5}, weights, 'QB'), 4)
        self.assertEqual(fantasy_points({'rush_td': .5}, weights, 'WR'), 3)

    def test_granite_units(self):
        self.assertEqual(fantasy_points(dict(pass_yd=252.5, pass_int=1, pass_td=2),
                                        dict(pass_yd=.04, pass_td=4, pass_int=-2), 'QB'), 16.1)
        self.assertEqual(fantasy_points(dict(fgm_40_49=.8, xpm=2, fgmiss_50p=.25),
                                        dict(fgm_40_49=4, xpm=1, fgmiss_50p=-1), 'K'), 4.95)
        self.assertEqual(fantasy_points(dict(int=.5, sack=1, safe=.1, pass_int_td=.2),
                                        dict(int=2, sack=1, safe=2, pass_int_td=-4), 'DEF'), 2.2)
        self.assertIsNone(fantasy_points({'fgm': 2}, {'fgm_60p': 6}, 'K'))
        self.assertIsNone(fantasy_points({'pts_allow': 5}, {'pts_allow_1_6': 7}, 'DEF'))

    def test_first_down_coverage_and_ambiguity(self):
        for key, opportunities in [('rec_fd', 'rec'), ('pass_fd', 'pass_cmp'), ('rush_fd', 'rush_att')]:
            settings = {key: .5, opportunities: 1}
            incomplete = score_projection({opportunities: 6}, settings)
            self.assertIsNone(incomplete.value)
            self.assertEqual(incomplete.subtotal, 6)
            row = score_projection({opportunities: 6, key: 10}, settings)
            self.assertTrue(row.conditional)
            self.assertEqual(row.value, 11)
            self.assertIsNotNone(first_down_notice(settings))
            self.assertIsNone(first_down_notice({key: 0}))
            self.assertEqual(fantasy_points({opportunities: 6, key: 0}, settings), 6)

    def test_idp_and_team_statistics_do_not_cross(self):
        stats = dict(sack=2, idp_sack=.5, idp_int=1)
        weights = dict(sack=1, idp_sack=4, idp_int=5)
        self.assertEqual(fantasy_points(stats, weights, 'DEF'), 2)
        self.assertEqual(fantasy_points(stats, weights, 'LB'), 7)

    def test_invalid_and_conflicting_rows_cannot_win_by_order(self):
        a = record({'rec': 4})
        b = record({'rec': 7})
        c = record({'rec': 0}, pid='b')
        for payload in ([a, a, b, c], [b, a, a, c]):
            rows, _, _ = parse_projection_feed(payload, season=2026, week=12, scoring={'rec': 1})
            self.assertEqual(list(rows), ['b'])
            self.assertEqual(rows['b']['league_projection'], 0)
        rows, _, _ = parse_projection_feed([a, a], season=2026, week=12, scoring={'rec': 1})
        self.assertEqual(rows['a']['league_projection'], 4)
        for invalid in (True, math.inf, math.nan, 'bad'):
            self.assertIsNone(fantasy_points({'rec': invalid}, {'rec': 1}))
            self.assertIsNone(fantasy_points({'rec': 1}, {'rec': invalid}))
        for bad in (dict(a, week=11), dict(a, season=2025), dict(a, season_type='pre'),
                    dict(a, sport='nba'), record({'rec': math.inf})):
            with self.assertRaises(SleeperProjectionSchemaError):
                parse_projection_feed([bad], season=2026, week=12, scoring={'rec': 1})

    def test_publication_and_restart(self):
        data = {'week': 12, 'league': {'season': 2026, 'scoring_settings': {
            'pr_yd': .025, 'rec_fd': .5, 'rec': 1, 'bonus_rec_rb': .5}},
            'players': [{'id': 'a', 'position': 'WR', 'fantasy_positions': ['RB', 'WR']},
                        {'id': 'b', 'position': 'RB'}, {'id': 'c', 'position': 'WR'}]}
        feed = [record({'rec': 6.68, 'rec_fd': 11.15, 'pr_yd': 1.08, 'def_kr_yd': 24.97}),
                record({'def_kr_yd': 8.44}, 'RB', 'b'), record({'rec': 1}, 'WR', 'c')]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'projections.sqlite3'
            service = ProjectionService(path)
            snapshot = service.publish_horizon({12: feed}, data=data, league_id='x', season=2026, current_week=12)
            for result in [snapshot, ProjectionService(path).week_snapshot(12)]:
                value, row, gap = player_projection(result, 'a')
                self.assertIsNone(gap)
                self.assertEqual(value, 12.282)
                self.assertIsNone(row['projection_confidence'])
                self.assertTrue(row['scoring_conditional'])
                self.assertEqual(player_projection(result, 'b')[2], 'UNSUPPORTED_SCORING')
                self.assertEqual(player_projection(result, 'c')[2], 'MISSING_FIRST_DOWNS')
                self.assertFalse(projection_row_compatible(result, 'a', dict(row, scoring_method_version='old')))
                self.assertFalse(projection_row_compatible(result, 'a', dict(row, projection_snapshot_id='old')))
                self.assertEqual(snapshot_compatibility(dict(result, semantic_policy_version='7'))[0],
                                 'incompatible_contract')

    def test_nine_out_of_ten_and_one_flex_assignment(self):
        pool = [dict(id=str(i), position='WR', fantasy_positions=['WR', 'RB'],
                     projected_points=1) for i in range(9)]
        pool.append(dict(id='sparse', position='RB',
                         projected_points=fantasy_points({'def_kr_yd': 8.44}, {'rec': 1}, 'RB')))
        result = optimal_legal_lineup(pool, ['WR'] * 8 + ['FLEX', 'SUPER_FLEX'])
        self.assertIsNone(result.projected_points)
        self.assertEqual(result.known_starters_subtotal, 9)
        self.assertEqual(len(set(x.asset_id for x in result.entries)), 9)
        self.assertEqual(len(result.unsupported_slots), 1)

    def test_kicker_disjoint_bands_and_aggregate_precedence(self):
        stats = dict(fgmiss_30_39=.04, fgmiss_40_49=.04, fgmiss_50p=.13, xpm=2.79)
        rules = dict(xpm=1, fgmiss=-1)
        self.assertEqual(fantasy_points(stats, rules, 'K'), 2.58)
        self.assertIsNone(sleeper_web_display(stats, rules, list(stats), 'K'))
        self.assertEqual(fantasy_points(dict(stats, fgmiss=0), rules, 'K'), 2.79)
        self.assertEqual(fantasy_points(dict(stats, fgmiss=.3), rules, 'K'), 2.49)
        self.assertIsNone(fantasy_points(dict(fga=3, fgm=2), dict(fgmiss=-1), 'K'))
        self.assertEqual(fantasy_points(dict(fgm_yds=82.31), dict(fgm_yds=.1), 'K'), 8.231)

    def test_first_down_position_bonus_applies_once(self):
        rules = dict(rec_fd=.5, bonus_fd_rb=.25, bonus_fd_wr=.75)
        stats = dict(rush_fd=3, rec_fd=2)
        self.assertEqual(fantasy_points(stats, rules, 'RB'), 2.25)
        self.assertEqual(fantasy_points(stats, rules, 'WR'), 4.75)
        self.assertEqual(fantasy_points(dict(stats, bonus_fd_rb=0), rules, 'RB'), 1)
        self.assertEqual(score_projection(dict(stats, pass_cmp=3), rules, 'RB').reason,
                         'MISSING_FIRST_DOWNS')

    def test_retained_linear_evidence_is_checked_per_player_without_mutation(self):
        import json
        from contextlib import closing

        data = dict(week=12, league=dict(season=2026, scoring_settings=dict(rec=1, bonus_rec_te=.5)),
                    players=[dict(id='a', position='TE'), dict(id='b', position='WR')])
        feed = [record(dict(rec=5, bonus_rec_te=5), role, pid) for role, pid in [('TE', 'a'), ('WR', 'b')]]
        with tempfile.TemporaryDirectory() as folder:
            service = ProjectionService(Path(folder) / 'projection.sqlite3')
            result = service.publish_horizon({12: feed}, data=data, league_id='x', season=2026, current_week=12)
            prior = json.loads(json.dumps(result))
            prior['semantic_policy_version'] = '7'
            for row in prior['players'].values():
                row.update(scoring_method_version='sleeper-coefficient-4dp-decimal-v1',
                           display_method_version='sleeper-web-sequential-number-tofixed2-v1',
                           canonical_projection=7.5, weekly_projected_points=7.5, sleeper_projection=7.5)
            with closing(service._connect()) as db:
                restored = service._read_publication(db, json.dumps(prior))
                self.assertEqual(restored['players']['a']['canonical_projection'], 7.5)
                self.assertIsNone(restored['players']['b']['canonical_projection'])
                self.assertIsNone(restored['players']['b']['weekly_median'])
                self.assertEqual(prior['players']['b']['canonical_projection'], 7.5)
                prior['scoring_settings']['pr_yd'] = .025
                rejected = service._read_publication(db, json.dumps(prior))
                self.assertEqual(snapshot_compatibility(rejected)[0], 'incompatible_contract')
                self.assertEqual(db.total_changes, 0)
