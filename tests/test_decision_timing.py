"""Deterministic lock races and league-calendar boundaries, independent of the host clock."""
from datetime import datetime, timedelta, timezone
import unittest

from services.front_office_brief import first_action, prepared_first_action
from src.core.intelligence.lineup_fallback import _latest_path
from src.core.intelligence.lineup_review import player_kickoff, prepared_games, timestamp
from src.core.intelligence.season_calendar import season_calendar
from src.core.intelligence.team_strength import _horizon, next_weeks
from tests import test_trade_actionable_week as trade


class DecisionTimingTests(unittest.TestCase):
    team = {'roster_id': 1}
    start = datetime(2026, 10, 29, 21, tzinfo=timezone.utc)

    def priority(self, at, backup, upgrade, *, vacancy=False, mode='manual'):
        def plan(lock):
            return dict(kickoff_deadline=lock, valid_until=(at + timedelta(minutes=10)).isoformat())
        review = dict(plan(upgrade), gain=.10, empty_slots=int(vacancy), actionable=True,
                      fallback=dict(plan(backup), starter='Receiver', earlier_game=True))
        return first_action(self.team, 8, review, [], [], now=at, format_=mode)

    def test_early_backup_v_optional_gain_across_game_windows(self):
        for lock, later in [('2026-10-29T20:15-04:00', '2026-11-01T13:00-05:00'),
                            ('2026-10-31T20:00-04:00', '2026-11-01T13:00-05:00'),
                            ('2026-11-01T13:00-05:00', '2026-11-01T16:25-05:00'),
                            ('2026-11-01T20:20-05:00', '2026-11-02T20:15-05:00')]:
            with self.subTest(lock=lock):
                at = timestamp(lock) - timedelta(minutes=5)
                item = self.priority(at, lock, later)
                self.assertTrue(item['href'].endswith('#lineup-recheck'))
                self.assertIn('Waiting', item['reason'])
                self.assertEqual(timestamp(item['kickoff_at']), timestamp(lock))
                self.assertIsNone(self.priority(at, lock, later, mode='best_ball'))
                self.assertIsNone(self.priority(timestamp(later), lock, later))
        self.assertEqual(timestamp('2026-11-01T01:30-05:00') - timestamp('2026-11-01T01:30-04:00'),
                         timedelta(hours=1))
        self.assertIsNone(timestamp('2026-11-01T01:30'))

    def test_vacancy_and_tie_and_expired_fallback(self):
        early, late = '2026-10-30T00:00Z', '2026-10-30T01:00Z'
        for lock, vacancy in [(early, True), (late, False), (None, False), ('2026-10-29T21:00Z', False)]:
            self.assertTrue(self.priority(self.start, lock, late, vacancy=vacancy)['href'].endswith('#lineup-action'))

    def test_latest_path_preserves_a_later_superflex_exit(self):
        slots = ['WR', 'FLEX', 'SUPER_FLEX']
        starters = ['q', 'w', 'r']
        positions = {'q': ['WR'], 'w': ['WR'], 'r': ['RB'], 'early': ['WR'], 'last': ['QB']}
        times = {'q': 5, 'w': 5, 'r': 4, 'early': 1, 'last': 4}
        self.assertEqual(_latest_path(slots, starters, 0, positions, times), [(0,'w'), (1,'r'), (2,'last')])
        del times['r']
        self.assertEqual(_latest_path(slots, starters, 0, positions, times), [(0, 'early')])
        del times['early']
        self.assertIsNone(_latest_path(slots, starters, 0, positions, times))

    def test_conflicting_revisions_and_rescheduling(self):
        def fact(status, at):
            return dict(family='schedule', season=2026, week=8, fingerprint=at, provider='nflverse',
                        values=dict(home_team='BUF', game_type='REG', kickoff=at, game_status=status))
        player = dict(team='BUF')
        def read(*facts):
            return player_kickoff({'players': {'p': player}}, prepared_games(facts, 2026), 8, 'p', player, player)
        first, second = '2026-11-01T18:00Z', '2026-11-02T23:00Z'
        for status in ('postponed', 'cancelled', 'final', 'in_progress'):
            self.assertIsNone(read(fact(status, first)))
        self.assertIsNone(read(fact('scheduled', first), fact('scheduled', second)))
        self.assertEqual(read(fact('scheduled', second)), timestamp(second))

    def test_deadline_week_and_saved_strategy_order(self):
        league = dict(sport='nfl', status='in_season', settings=dict(trade_deadline=8, last_scored_leg=7,
                      disable_trades=0, trade_review_days=0))
        data = dict(league=league, teams=[self.team], week=8)
        def choose(*families):
            items = [dict(family=f, title=f, reason='fixture', action=f, href='/') for f in families]
            return prepared_first_action(data, 1, None, None, items)
        self.assertIn('Week 8', choose('need', 'offer')['reason'])
        self.assertEqual(choose('capital', 'need')['title'], 'capital')
        league['settings']['trade_deadline'] = 10
        self.assertEqual(choose('capital', 'offer')['title'], 'offer')
        self.assertEqual(choose('need', 'offer')['title'], 'need')
        league['settings']['trade_deadline'] = 8
        league['settings']['last_scored_leg'] = 8
        self.assertIsNone(choose('offer'))
        league['status'] = 'complete'
        self.assertEqual(choose('goal')['title'], 'Choose your team goal')

    def test_empty_unknown_and_incomplete_are_distinct(self):
        for period, state in [(None,'unavailable'), ((), 'not_applicable'), ((16,), 'unavailable'),
                              ((15,16), 'partial'), ((15,), 'complete')]:
            row = _horizon(period, {15:dict(available=True, optimal=dict(projected_points=0))})
            self.assertEqual(row['availability'], state)
            self.assertEqual(row['total'], 0 if state == 'complete' else None)

    def test_fantasy_final_does_not_extend_into_later_nfl_games(self):
        for first, kind, last in [(14,1,17), (15,0,17), (14,0,16)]:
            league = dict(sport='nfl', status='post_season', season='2026', league_id='L',
                          settings=dict(start_week=1, leg=last, last_scored_leg=last-1, playoff_teams=6,
                                        playoff_week_start=first, playoff_round_type=kind, playoff_type=0))
            calendar = season_calendar(league)
            self.assertEqual(calendar['remaining_regular_season_weeks'], [])
            self.assertEqual(next_weeks(last, 3, calendar['regular_season_weeks'], calendar['playoff_rounds']), (last,))

    def test_offseason_plan_uses_fantasy_calendar_with_pending_bracket(self):
        from services.offseason_plan import phase
        settings = dict(start_week=1, leg=16, last_scored_leg=15, playoff_teams=6,
                        playoff_week_start=14, playoff_round_type=1, playoff_type=0)
        league = dict(sport='nfl', status='in_season', league_id='L', season='2026', settings=settings)
        data = dict(league=league, week=16, teams=[self.team])
        ctx = dict(league=league, rid=1, week=16, playoffs=dict(kind='pending', qualifiers=[]))
        self.assertEqual(phase(data, ctx, {})[0], 'postseason')
        settings.update(playoff_teams=0)
        self.assertEqual(phase(data, ctx, {})[0], 'regular')

    def test_trade_playoff_only_unshifted_and_shifted(self):
        case = trade.ActionableTradeWeekTests()
        self.addCleanup(case.doCleanups)
        for played in (False, True):
            fixture = case.fixture(played=played, current=16, deadline=17)
            evaluation = case.evaluate(fixture)
            for side in ('active', 'partner'):
                fit = evaluation['dimensions']['strategic_fit'][side]
                rest = fit['horizons']['rest_of_regular_season']
                self.assertEqual(rest['availability'], 'not_applicable')
                self.assertIsNone(rest['delta'])
                key = 'lineup_comparisons' if side == 'active' else 'partner_lineup_comparisons'
                visible = evaluation['decision_context'][key]['rest_of_regular_season']
                self.assertEqual(visible['state'], 'not_applicable')
                self.assertIsNone(visible['delta'])
                self.assertEqual(fit['horizons']['next_n']['weeks_requested'], [17] if played else [16,17])
                self.assertTrue(fit['projection_coverage_complete'])

    def test_same_roster_in_superflex_keeps_the_late_backup(self):
        from services.matchup_season import season_week_view
        from tests.lineup_review_fixture import prepared
        data, service, _ = prepared(self, uncertain="r", separate_early_rb=True)
        view = season_week_view(data, 8, service, review_roster_id=1)
        review = view["groups"]["1"][0]["lineup_review"]
        fallback = review["fallback"]
        early = data["team_strength"]["lineup_review_schedule"]["games"]["8:KC"]["kickoff"]
        self.assertLess(timestamp(early), timestamp(review["kickoff_deadline"]))
        self.assertEqual(fallback["kickoff_deadline"], review["kickoff_deadline"])
        self.assertEqual(fallback["moves"], [('RB', 'Example S 1', 'Example R 1'),
                                              ('SUPER_FLEX', 'Example BQ 1', 'Example S 1')])
        self.assertTrue(first_action(self.team, 8, review, [], [])['href'].endswith('#lineup-action'))
