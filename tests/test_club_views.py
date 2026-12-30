"""Boundaries for compact signed-in decisions and retained score evidence."""
from copy import deepcopy
from datetime import datetime, timezone
import unittest

from src.ui import club
from src.core.intelligence.lineup_review import METHOD


class ClubViews(unittest.TestCase):
    def test_scored_games_require_scope_complete_distinct_weeks_and_matching_rules(self):
        from src.core.player_value_projection.sleeper_actuals import scoring_identity
        rules = {'rec': 1}
        season = {'season': 2026, 'label': 'Season Average', 'observation_count': 2, 'scored_count': 2,
                  'weeks': [1, 3], 'fantasy_points': 0.0}
        sample = {'league_id': 'A', 'season': 2026, 'scoring_fingerprint': scoring_identity(rules),
                  'players': {'1': {'non_sleeper_analysis': {'windows': [season]}}},
                  'completed_week_boundary': 3}
        data = {'league': {'league_id': 'A', 'season': '2026'}, 'scoring_settings': rules,
                'canonical_player_production': sample}
        def read():
            return club.game_averages(data, [{'id': '1'}, {'id': '2'}])
        self.assertEqual(read(), {'1': (0, '2026 · 2 games · through Week 3')})
        season['fantasy_points'] = -0.75
        self.assertIn('-0.75', club.stats(read()['1'], None))
        for source, key, value in [
            (sample, 'league_id', 'B'), (sample, 'season', 2025), (season, 'weeks', [1, 1]),
            (season, 'weeks', [1, 4]), (season, 'scored_count', 1), (rules, 'rec', .5),
            (season, 'fantasy_points', None), (season, 'fantasy_points', float('nan')),
        ]:
            with self.subTest(key=key):
                old = source[key]
                source[key] = value
                self.assertEqual(read(), {})
                source[key] = old

    def test_conditional_permutation_retains_affected_slot_and_one_pair_of_totals(self):
        players = [dict(player_id=str(i), name=f'Player {i}', slot='FLEX') for i in range(6)]
        changes = [{'slot': 'FLEX', 'out': players[i], 'in': players[i + 3],
                    'availability': 'questionable' if i == 1 else None} for i in range(3)]
        review = dict(actionable=True, state='actionable', changes=changes, baseline=155, suggested_projection=158.8, gain=3.8)
        side = dict(lineup=players[:3], lineup_review=review)
        original = deepcopy(side)
        lineup = club.suggested_slots(side, {}, {})
        markup = club.substitution_board(review, lineup)
        self.assertIn('Player 4<small class="club-risk">Questionable', markup)
        self.assertIn('158.80', markup)
        self.assertIn('155.00', markup)
        self.assertIn('whole lineup', markup)
        self.assertNotIn('3.80', markup)
        self.assertNotIn('Player 0', lineup)
        self.assertIn('Player 5', lineup)
        self.assertEqual(side, original)
        side['lineup'] = players[1:3]
        self.assertEqual(club.suggested_slots(side, {}, {}), '')
        review['actionable'] = False
        self.assertEqual(club.substitution_board(review), '')

    def test_matchup_is_two_sided_and_labels_live_scores(self):
        rows = [dict(roster_id=i, team=f'<Club {i}>', projection=float(i), actual=-i) for i in (1, 2)]
        view = dict(availability='available', period='current', groups={'a': rows}, states={'a': 'pregame'})
        self.assertIn('Projected lead · +1.00', club.matchup(view, 2, 4))
        self.assertNotIn('<Club', club.matchup(view, 2, 4))
        self.assertEqual(club.matchup(view, 3, 4), '')
        view['states']['a'] = 'in-game'
        self.assertIn('Live score', club.matchup(view, 1, 4))
        self.assertNotIn('Projected', club.matchup(view, 1, 4))
        view['period'] = 'saved'
        self.assertEqual(club.matchup(view, 1, 4), '')

    def test_portrait_and_kickoff_require_verified_identity(self):
        for identity in ('', 'BUF', '34/56', '0', '1"bad', None):
            self.assertNotIn('<img', club.portrait(identity))
            self.assertIn('player-headshot-fallback', club.portrait(identity))
        self.assertIn('/123.jpg', club.portrait('123'))
        schedule = dict(method=METHOD, season=2026, games={'2:BUF': dict(kickoff='2026-09-19T13:00:00Z', reference='test')})
        row = {'player_id': '1', 'team': 'BUF'}
        args = [dict(week=2, players={'1': row}), dict(lineup=[row]), dict(lineup_review_schedule=schedule),
                dict(season=2026, week=2, players={'1': row}), datetime(2026, 9, 20, tzinfo=timezone.utc)]
        self.assertEqual(club.locked_starters(*args), {'1'})
        schedule['season'] = 2025
        self.assertEqual(club.locked_starters(*args), set())


    def test_phone_search_tabs_and_conditional_slots_share_the_prepared_team(self):
        from unittest.mock import patch
        from routes.navigation import create_navigation_router
        from tests.lineup_review_fixture import authenticated_prepared
        from tests.test_upcoming_bye_moves import phone

        fixture, _, service, _ = authenticated_prepared(self, empty=False, uncertain='bq', points={'bq': 13.8})
        fixture.f.f.client.app.include_router(create_navigation_router())
        with patch('services.trade_intelligence._trade_projection_service', return_value=service), phone(fixture) as page:
            page.context.add_cookies([dict(name='dtos_strategy', value=fixture.f.cookie, url='https://dtos.test/')])
            page.set_default_timeout(5000)
            page.set_viewport_size(dict(width=320, height=432))
            self.assertEqual(page.goto('https://dtos.test/teams/1').status, 200)
            page.evaluate('document.fonts.ready')
            self.assertTrue(page.evaluate("document.fonts.check('700 16px Outfit')"))
            self.assertEqual(page.locator('.manager-nav a').all_inner_texts(), ['Home', 'My Team', 'Trade', 'League', 'Market'])
            search = page.get_by_role('searchbox', name='Find a player')
            search.fill('nobody')
            self.assertIn('No players match', page.locator('.club-count').inner_text())
            self.assertEqual(page.locator('.thq-player:visible').count(), 0)
            search.fill('example bq')
            self.assertEqual(page.locator('.thq-player:visible').count(), 1)
            # Focusing a field must never move a pointer target at release.
            def tab_position():
                return page.locator('.thq-tabs').evaluate('e => e.getBoundingClientRect().top + scrollY')
            focused_top = tab_position()
            search.press('Tab')
            self.assertAlmostEqual(tab_position(), focused_top, delta=1)
            page.locator('.thq-tabs a[href="#team-lineup"]').tap()
            warning = page.locator('.club-change .club-risk')
            self.assertIn('Questionable', warning.inner_text())
            self.assertIn('Example BQ 1', warning.locator('..').inner_text())
            self.assertEqual(page.locator('.club-totals b').all_inner_texts(), ['47.00', '50.80'])
            page.locator('#lineup-action .club-list summary').tap()
            self.assertIn('PPG', page.locator('#lineup-action .club-list').inner_text())
            self.assertIn('PROJ', page.locator('#lineup-action .club-list').inner_text())
            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), 320)
            page.go_back()
            self.assertEqual(search.input_value(), 'example bq')


    def test_ledger_year_season_alias_and_conflicts_preserve_exact_pick_identity(self):
        from services.team_headquarters import _group_picks
        from routes.teams import _draft_capital
        from types import SimpleNamespace
        source = dict(year=2028, round=3, current_owner_id=1, original_roster_id=2)
        groups = _group_picks([source, dict(source, season='2028', original_roster_id=3),
                               dict(source, season=2029, original_roster_id=4)])
        self.assertEqual(len(groups[2028]), 2)
        self.assertEqual(len(groups['Unknown']), 1)
        html = _draft_capital(dict(team={'roster_id': 1, 'team_name': 'Example'}, can_shop=True,
                                   picks_by_year=groups, team_intelligence=SimpleNamespace(future_capital_evidence={})))
        self.assertIn('2028-R3-2', html)
        self.assertIn('2028-R3-3', html)
        self.assertEqual(html.count('>View pick</a>'), 2)
        self.assertNotIn('Unknown-R3-4', html)
