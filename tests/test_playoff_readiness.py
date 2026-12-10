"""Playoff readiness from admitted Sleeper and projection publications."""

import copy
from datetime import datetime, timedelta
import unittest
from unittest.mock import patch

from services.playoff_readiness import _bracket_status, playoff_lineup, playoff_readiness
from src.core.intelligence.season_calendar import season_calendar
from src.ui.playoff_readiness import render_playoff_readiness
from src.ui.playoff_lineup import render_playoff_lineup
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
        self.assertIn('href="/teams/1/playoff-lineup"', html)

    def test_locked_absence_is_context_and_does_not_suggest_a_swap(self):
        data, reader, now = self.prepared(absent='q', slots=ONE_QB_SLOTS)
        view = playoff_readiness(data, 1, reader, now=now + timedelta(hours=3))
        self.assertFalse(view['absence']['actionable'])
        self.assertEqual(view['absence']['changes'], [])
        html = render_playoff_readiness(view)
        self.assertIn('already locked', html)
        self.assertIn('Open Week 8 lineup checklist', html)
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

    def test_checklist_lists_multiple_open_issues_and_keeps_locked_slots_as_context(self):
        data, reader, now = self.prepared(absent=('q', 'r'), earlier_backup=True, league_status='post_season')
        view = playoff_lineup(data, 1, reader, now=now)
        actions = view['checklist']['actions']
        self.assertEqual([action['subject'] for action in actions], ['QB · Example Q 1', 'RB · Example R 1'])
        self.assertLess(actions[0]['kickoff_deadline'], actions[1]['kickoff_deadline'])
        self.assertEqual(actions[0]['changes'][0]['in']['player_id'], '1-bq')
        self.assertEqual(actions[1]['changes'], [])
        self.assertIn('No unlocked bench replacement', actions[1]['reason'])
        self.assertEqual(view['submitted_starters'][0]['player_id'], '1-q')
        source = data['season_matchups']['weeks']['8']['rows'][0]
        source['starters_points'][0] = -0.1
        locked_view = playoff_lineup(data, 1, reader, now=now)
        locked = locked_view['checklist']
        self.assertEqual([issue['subject'] for issue in locked['actions']], ['RB · Example R 1'])
        self.assertEqual(locked['locked'], [{'subject': 'QB · Example Q 1', 'reason': 'Out'}])
        self.assertIn('Locked slots · for context', render_playoff_lineup(locked_view, 1))

    def test_checklist_keeps_superflex_chain_conditional_and_honors_its_first_lock(self):
        data, reader, now = self.prepared(uncertain='w', earlier_backup=True, league_status='post_season')
        view = playoff_lineup(data, 1, reader, now=now)
        fallback = view['checklist']['fallback']
        self.assertEqual(fallback['moves'], [('FLEX', 'Example S 1', 'Example W 1'),
                                             ('SUPER_FLEX', 'Example BQ 1', 'Example S 1')])
        self.assertEqual(view['checklist']['actions'], [])
        home = render_playoff_readiness(playoff_readiness(data, 1, reader, now=now))
        self.assertIn('Conditional watch</b> · Example W 1 at FLEX', home)
        self.assertNotIn('First game lock', home)
        html = render_playoff_lineup(view, 1)
        self.assertIn('Conditional backup plan', html)
        self.assertIn('If Example W 1 is ruled out, make these moves together', html)
        self.assertIn('https://sleeper.com/', html)
        self.assertIn('open your league and go to your team’s lineup', html)
        deadline = datetime.fromisoformat(fallback['kickoff_deadline'])
        final = playoff_lineup(data, 1, reader, now=deadline)['checklist']
        self.assertIsNone(final['fallback'])
        self.assertNotIn('Conditional watch', render_playoff_readiness(playoff_readiness(
            data, 1, reader, now=deadline)))
        self.assertIn('already be locked', final['unresolved'][0]['reason'])

    def test_checklist_ready_requires_supported_current_slots_and_no_pending_issue(self):
        data, reader, now = self.prepared(slots=ONE_QB_SLOTS, points={'s': 0})
        with patch('src.core.intelligence.team_strength.optimal_legal_lineup', side_effect=AssertionError('page optimized')):
            view = playoff_lineup(data, 1, reader, now=now)
        self.assertTrue(view['checklist']['ready'])
        self.assertEqual(view['submitted_starters'][-1]['projection'], 0)
        self.assertIn('No open slots need attention', render_playoff_lineup(view, 1))
        games = data['team_strength']['lineup_review_schedule']['games']
        game = games.pop('8:BUF')
        unresolved = playoff_lineup(data, 1, reader, now=now)['checklist']
        self.assertFalse(unresolved['ready'])
        self.assertIn('Kickoff and slot lock could not be verified', unresolved['unresolved'][0]['reason'])
        games['8:BUF'] = game
        stale = playoff_lineup(data, 1, reader, now=now + timedelta(minutes=16))['checklist']
        self.assertFalse(stale['ready'])
        self.assertIn('fresh league update', stale['reason'])
        incomplete, incomplete_reader, checked = self.prepared(slots=ONE_QB_SLOTS, points={'q': None})
        missing_view = playoff_lineup(incomplete, 1, incomplete_reader, now=checked)
        missing = missing_view['checklist']
        self.assertFalse(missing['ready'])
        self.assertEqual(missing['unresolved'][0]['subject'], 'QB · Example Q 1')
        self.assertIn('scoring statistics', missing['unresolved'][0]['reason'])
        self.assertIn('Could not finish checking', render_playoff_lineup(missing_view, 1))

    def test_checklist_uses_an_admitted_move_for_an_empty_submitted_slot(self):
        data, reader, now = self.prepared(empty=True, slots=ONE_QB_SLOTS, league_status='post_season')
        view = playoff_lineup(data, 1, reader, now=now)
        move = view['checklist']['actions'][0]
        self.assertEqual(move['changes'][0]['in']['player_id'], '1-bq')
        self.assertIn('Empty slot', move['changes'][0]['out']['name'])
        self.assertEqual(view['submitted_starters'][0]['player_id'], '0')
