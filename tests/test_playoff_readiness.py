"""Playoff readiness from admitted Sleeper and projection publications."""

import copy
from datetime import datetime, timedelta
import unittest
from unittest.mock import patch

from services.playoff_readiness import _bracket_status, playoff_readiness
from src.core.intelligence.season_calendar import season_calendar
from src.ui.playoff_readiness import render_playoff_readiness
from tests import lineup_review_fixture

FOUR_TEAM_BRACKET = [
    {'m': 1, 'r': 1, 't1': 1, 't2': 2},
    {'m': 2, 'r': 1, 't1': 3, 't2': 4},
    {'m': 3, 'r': 2, 'p': 1, 't1': {'w': 1}, 't2': {'w': 2}},
]
SIX_TEAM_BRACKET = [
    {'m': 1, 'r': 1, 't1': 3, 't2': 6},
    {'m': 2, 'r': 1, 't1': 4, 't2': 5},
    {'m': 3, 'r': 2, 't1': 1, 't2': {'w': 1}},
    {'m': 4, 'r': 2, 't1': 2, 't2': {'w': 2}},
    {'m': 5, 'r': 3, 'p': 1, 't1': {'w': 3}, 't2': {'w': 4}},
]
ONE_QB_SLOTS = ["QB", "RB", "FLEX", "FLEX", "BN"]


class PlayoffReadinessTests(unittest.TestCase):
    def prepared(self, **kwargs):
        kwargs.setdefault('playoff_week_start', 8)
        kwargs.setdefault('bracket_rows', FOUR_TEAM_BRACKET)
        return lineup_review_fixture.prepared(self, **kwargs)

    def test_confirmed_absence_uses_legal_unlocked_backup_and_stays_distinct_from_submitted(self):
        data, reader, now = self.prepared(absent='q', earlier_backup=True, league_status='post_season')
        view = playoff_readiness(data, 1, reader, now=now)
        self.assertEqual((view['state'], view['week'], view['opponent']), ('confirmed', 8, 'Fixture team 2'))
        absence = view['absence']
        self.assertTrue(absence['actionable'], absence)
        self.assertEqual([(move['out']['player_id'], move['in']['player_id'], move['slot'])
                          for move in absence['changes']], [('1-q', '1-bq', 'QB')])
        self.assertLess(timedelta(0), datetime.fromisoformat(absence['kickoff_deadline']) - now)
        self.assertLess(datetime.fromisoformat(absence['kickoff_deadline']) - now, timedelta(minutes=5))
        html = render_playoff_readiness(view)
        for part in ('Review Week 8 lineup', 'Submitted Sleeper lineup', 'Projected best lineup', 'First game lock'):
            self.assertIn(part, html)
        self.assertIn('Example Q 1', html)
        self.assertIn('Example BQ 1', html)
        self.assertIn('href="/matchups?week=8"', html)

    def test_locked_absence_is_context_and_does_not_suggest_a_swap(self):
        data, reader, now = self.prepared(absent='q', slots=ONE_QB_SLOTS)
        view = playoff_readiness(data, 1, reader, now=now + timedelta(hours=3))
        self.assertFalse(view['absence']['actionable'])
        self.assertEqual(view['absence']['changes'], [])
        html = render_playoff_readiness(view)
        self.assertIn('already locked', html)
        self.assertIn('View Week 8 matchups', html)
        self.assertNotIn('can fill that slot', html)

    def test_upcoming_week_has_its_own_projected_starters_without_an_opponent(self):
        data, reader, now = self.prepared(playoff_week_start=9, slots=ONE_QB_SLOTS)
        with patch('src.core.intelligence.team_strength.optimal_legal_lineup', side_effect=AssertionError('page optimized')):
            view = playoff_readiness(data, 1, reader, now=now)
        self.assertEqual((view['state'], view['week'], view['opponent']), ('pending', 9, None))
        self.assertIsNone(view['submitted'])
        self.assertTrue(view['optimal']['available'])
        html = render_playoff_readiness(view)
        self.assertIn('Week 9 Sleeper projections', html)
        self.assertNotIn('Superflex', html)
        self.assertNotIn('Fixture team 2', html)

    def test_incomplete_bracket_withholds_matchup_and_partial_lineup_names_gap(self):
        data, reader, now = self.prepared(bracket_rows=[], points={'q': None, 'bq': None})
        view = playoff_readiness(data, 1, reader, now=now)
        self.assertEqual(view['state'], 'unconfirmed')
        self.assertTrue(view['starters'])
        self.assertIn('QB', view['optimal']['unsupported_slots'])
        html = render_playoff_readiness(view)
        self.assertIn('No supported projected starter for QB', html)
        self.assertIn('Bracket or qualification pending', html)
        self.assertIn('View starter details', html)
        self.assertNotIn('Championship bracket vs.', html)

    def test_playoff_bye_and_elimination_are_explicit_and_need_no_projections(self):
        data, reader, now = self.prepared(playoff_teams=6, bracket_rows=SIX_TEAM_BRACKET)
        with patch.object(reader, 'snapshot', side_effect=AssertionError('projections read for no matchup')):
            bye = playoff_readiness(data, 1, reader, now=now)
            eliminated = playoff_readiness(data, 7, reader, now=now)
        self.assertEqual(bye['state'], 'bye')
        self.assertEqual(eliminated['state'], 'eliminated')
        self.assertIn('Confirmed playoff bye', render_playoff_readiness(bye))
        self.assertIn('Out of the championship bracket', render_playoff_readiness(eliminated))

    def test_opening_loss_does_not_eliminate_until_the_playoff_round_is_complete(self):
        bracket = copy.deepcopy(FOUR_TEAM_BRACKET)
        bracket[0].update(w=2, l=1)
        calendar = {'source_fields': {'last_scored_leg': 8, 'playoff_week_start': 8, 'playoff_teams': 4},
                    'playoff_rounds': [[8, 9], [10]]}
        schedule = {'brackets': {'winners_bracket': bracket}}
        teams = {rid: f'Team {rid}' for rid in range(1, 5)}
        self.assertEqual(_bracket_status(schedule, calendar, 9, 1, teams), ('confirmed', 'Team 2'))
        calendar['source_fields']['last_scored_leg'] = 9
        self.assertEqual(_bracket_status(schedule, calendar, 10, 1, teams), ('eliminated', None))
        self.assertEqual(_bracket_status(schedule, calendar, 10, 2, teams), ('pending', None))

    def test_sleeper_postseason_rollover_advances_only_with_a_completed_leg(self):
        data, reader, now = self.prepared(league_status='post_season')
        data['league']['settings'].update(leg=8, last_scored_leg=8)
        clock = dict(season='2026', week=9, season_type='regular')
        calendar = season_calendar(data['league'], nfl_state=clock)
        self.assertEqual((calendar['availability'], calendar['current_week']), ('supported', 9))
        data['league']['settings']['last_scored_leg'] = 7
        self.assertEqual(season_calendar(data['league'], nfl_state=clock)['availability'], 'unavailable')
        data['league']['status'] = 'complete'
        self.assertIsNone(playoff_readiness(data, 1, reader, now=now))

    def test_incompatible_publications_and_far_future_weeks_do_not_borrow_evidence(self):
        data, reader, now = self.prepared()
        data['season_matchups']['scoring_fingerprint'] = 'other'
        with patch.object(reader, 'snapshot', return_value={**reader.snapshot(), 'league_id': 'other-league'}):
            view = playoff_readiness(data, 1, reader, now=now)
        self.assertEqual(view['state'], 'unconfirmed')
        self.assertIsNone(view['optimal'])
        self.assertIn('do not match this league', view['projection_reason'])
        data['league']['settings']['playoff_week_start'] = 12
        with patch.object(reader, 'snapshot', side_effect=AssertionError('regular season read')):
            self.assertIsNone(playoff_readiness(data, 1, reader, now=now))
