"""Regression for My Team with live-shaped, prepared lineup collections."""
from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from routes.roster_space import create_roster_space_router
from routes.teams import create_teams_router
from src.core.intelligence.decision_depth import league_depth, weekly_rows
from tests import test_trade_workspace_batch1 as boundary
from tests.lineup_review_fixture import prepared
from tests.test_upcoming_bye_moves import install_schedule


def depth_row(starters=tuple, backups=tuple, *, points=(0, -2)):
    starting = starters([dict(asset_id='qb', slot='QB', position='QB', projected_points=14),
                         dict(asset_id='wr', slot='SUPER_FLEX', position='WR', projected_points=18)])
    reserve = backups(dict(asset_id=f'reserve-{index}', slot='SUPER_FLEX', position='QB', projected_points=score)
                      for index, score in enumerate(points))
    return dict(available=True, optimal=dict(entries=starting),
                reserve_capacity=dict(entries=reserve, supported_slots=len(reserve),
                                      qualification=dict(calculation_supported=True)))


def authenticated_depth(owner, *, empty_reserve=False, format_name='Day Traders'):
    import dtos_app

    fixture = boundary.AuthenticatedTradeBoundaryTests()
    fixture.setUp()
    owner.addCleanup(fixture.doCleanups)
    owner.addCleanup(fixture.client.close)
    data, reader, now = prepared(owner, league_id='league-1')
    data['league'].update(name=f'Disposable {format_name}', total_rosters=2)
    if format_name == 'Dynasty Best Ball':
        data['league']['settings']['best_ball'] = 1
    if format_name == 'Arkham Asylum':
        data['league']['roster_positions'][2] = 'WRRB_FLEX'
    if format_name == 'Granite Gridiron':
        data['league']['roster_positions'][:] = ['QB', 'RB', 'WR', 'K', 'DEF', 'BN']
        data['league']['scoring_settings'].update(fgm=3, def_td=6)
        slots = ('QB', 'QB', 'RB', 'WR', 'K', 'DEF')
        payloads = {8: [], 9: []}
        for team in data['teams']:
            kicker = team['players'][-1]
            defense = dict(kicker, id=f"{team['roster_id']}-def", starter_index=4,
                           player_id=f"{team['roster_id']}-def", name='Fixture Defense')
            team['players'].append(defense)
            for player, position in zip(team['players'], slots):
                player.update(position=position, fantasy_positions=[position])
                if position == 'K':
                    player['name'] = 'Fixture Kicker'
                data['players'][player['id']] = deepcopy(player)
                stats = {'QB': {'pass_yd': 200}, 'RB': {'rush_yd': 100}, 'WR': {'rush_yd': 30},
                         'K': {'fgm': 2}, 'DEF': {'def_td': 1}}
                for week, rows in payloads.items():
                    rows.append(dict(player_id=player['id'], week=week, season=2026, team=player['team'],
                                     player=dict(position=position, fantasy_positions=[position]),
                                     updated_at=now.isoformat(), stats=stats[position]))
        reader.publish_horizon(payloads, data=data, league_id='league-1', season=2026, current_week=8)
    if empty_reserve:
        for team in data['teams']:
            for player in team['players']:
                if player['roster_slot'] == 'Bench':
                    player['roster_slot'] = 'Taxi'
    # Copy the roster details that the real rendering paths share with the dashboard.
    template = deepcopy(fixture.data['teams'][0])
    data['teams'] = [{**deepcopy(template), **team} for team in data['teams']]
    fixture.data.update(data)
    profile = install_schedule(reader, fixture.data, now, byes=set())
    owner.enterContext(patch('src.core.projection_intelligence.projection_service', reader))
    owner.enterContext(patch.object(dtos_app, 'account_store', fixture.store))
    owner.enterContext(patch('routes.teams.current_league_context', return_value=SimpleNamespace(projection=reader)))
    fixture.client.app.include_router(create_teams_router(
        ensure_fresh=AsyncMock(), require_data=lambda: fixture.data,
        state={'data': fixture.data}, page=dtos_app.page))
    fixture.client.app.include_router(create_roster_space_router(
        store=lambda: fixture.store, page=dtos_app.page,
        require_data=lambda: fixture.data, market_reader=lambda **kw: {}))
    return fixture, profile


class MyTeamLeagueDepthTests(unittest.TestCase):
    def test_tuple_starters_with_verified_empty_reserve(self):
        for representation in (tuple, list):
            with self.subTest(reserves=representation):
                self.assertIn('0 backups across 0 of 1 teams.',
                              league_depth({'1': depth_row(backups=representation, points=())}, 1)[0])

    def test_collection_types_preserve_flex_assignments_medians_and_inputs(self):
        for starters in (tuple, list):
            for backups in (tuple, list):
                with self.subTest(starters=starters, backups=backups):
                    first = depth_row(starters, backups)
                    second = depth_row(starters, backups)
                    for entry in (*second['optimal']['entries'], *second['reserve_capacity']['entries']):
                        entry['asset_id'] += '-second'
                    evidence = {'1': first, '2': second}
                    before = deepcopy(evidence)
                    self.assertEqual(league_depth(evidence, 2), [
                        'QB · 2 starting, 4 backups across 2 of 2 teams. Median points: 14.00 starting, -1.00 in reserve.',
                        'WR · 2 starting, 0 backups across 0 of 2 teams.',
                    ])
                    self.assertEqual(evidence, before)

    def test_missing_or_unqualified_evidence_cannot_establish_zero_backups(self):
        for path in ('reserve_capacity', 'optimal', 'entries', 'qualification', 'partial', 'empty',
                     'unavailable', 'duplicate', 'invalid', 'unknown_points'):
            row = depth_row()
            with self.subTest(path=path):
                if path in ('reserve_capacity', 'optimal'):
                    del row[path]
                elif path in ('entries', 'qualification'):
                    del row['reserve_capacity'][path]
                elif path == 'partial':
                    row['reserve_capacity']['qualification']['calculation_supported'] = False
                elif path == 'empty':
                    row['optimal']['entries'] = ()
                elif path == 'unavailable':
                    row['available'] = False
                elif path == 'duplicate':
                    row['reserve_capacity']['entries'][0]['asset_id'] = 'qb'
                elif path == 'invalid':
                    del row['reserve_capacity']['entries'][0]['asset_id']
                elif path == 'unknown_points':
                    row['reserve_capacity']['entries'][0]['projected_points'] = None
                self.assertEqual(league_depth({'1': row}, 1), [])
        profile = {'teams': {'1': {'weekly': {8: depth_row()}}, '2': {'weekly': {}}, '3': {}}}
        self.assertEqual(list(weekly_rows(profile, 8)), ['1'])
        self.assertEqual(league_depth(weekly_rows(profile, 8), 3), [])

    def test_authenticated_empty_depth_keeps_roster_and_lineup(self):
        fixture, profile = authenticated_depth(self, empty_reserve=True)
        for row in profile['teams'].values():
            week = row['weekly'][8]
            self.assertIsInstance(week['optimal']['entries'], tuple)
            self.assertTrue(week['optimal']['entries'])
            self.assertEqual(week['reserve_capacity']['entries'], [])
            self.assertTrue(week['reserve_capacity']['qualification']['calculation_supported'])
        with patch('routes.trades.evaluate_trade_request') as evaluate, patch('routes.trades.generate_trade_workflow') as search:
            response = fixture.client.get('/teams/1')
            evaluate.assert_not_called()
            search.assert_not_called()
        self.assertEqual(response.status_code, 200)
        self.assertIn('id="full-roster"', response.text)
        self.assertIn('Submitted Starting Lineup', response.text)
        self.assertIn('Current-week optimal lineup · compare submitted starters', response.text)
        self.assertIn('How much cover does this league have?', response.text)
        self.assertIn('0 backups across 0 of 2 teams', response.text)
        other_team = fixture.client.get('/teams/2')
        self.assertEqual(other_team.status_code, 200)
        self.assertNotIn('How much cover does this league have?', other_team.text)
        self.assertNotIn('id="my-team-goal-form"', other_team.text)
        anonymous = TestClient(fixture.client.app)
        self.addCleanup(anonymous.close)
        denied = anonymous.get('/teams/1', follow_redirects=False)
        self.assertIn(denied.status_code, (303, 307, 401, 403))
        self.assertNotIn('Example Q 1', denied.text)

    def test_authenticated_missing_peer_week_or_owner_reserve_preserves_my_team(self):
        fixture, profile = authenticated_depth(self)
        # The higher-projected bench QB enters the analytical lineup only.
        response = fixture.client.get('/teams/1')
        self.assertIn('In the supported optimal lineup, not submitted:', response.text)
        peer = profile['teams']['2']['weekly'].pop(8)
        for variant in ('missing peer week', 'missing owner reserve', 'incompatible generation'):
            with self.subTest(variant=variant):
                if variant == 'missing owner reserve':
                    profile['teams']['2']['weekly'][8] = peer
                    del profile['teams']['1']['weekly'][8]['reserve_capacity']
                if variant == 'incompatible generation':
                    profile['projection_generation'] = 'old'
                response = fixture.client.get('/teams/1')
                self.assertEqual(response.status_code, 200, response.text[:300])
                self.assertIn('id="draft-capital"', response.text)
                self.assertIn('Example Q 1', response.text)
                self.assertNotIn('How much cover does this league have?', response.text)
                if variant == 'missing owner reserve':
                    self.assertIn('Backup comparison needs projections', response.text)
