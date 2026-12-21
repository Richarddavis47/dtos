"""Read and execute the released route and depth source with a disposable real session."""
import subprocess
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

from tests.test_my_team_league_depth import authenticated_depth

checkout = '/workspace/dtos'
baseline = '8be2d31ba8c7f7226b326e51fc593b74a7d63314'

def released_namespace(path, module):
    blob = subprocess.check_output(['git','-C',checkout,'show',f'{baseline}:{path}'])
    namespace = dict(__name__=module,__file__=f'{checkout}/{path}')
    exec(compile(blob, f'released-2357/{path}', 'exec'), namespace)
    return namespace

class ReleasedRouteRegression(unittest.TestCase):
    def runTest(self):
        routes = released_namespace('routes/teams.py','routes.teams')
        depth = released_namespace('src/core/intelligence/decision_depth.py','src.core.intelligence.decision_depth')
        with patch('tests.test_my_team_league_depth.create_teams_router', routes['create_teams_router']), patch(
                'src.core.intelligence.decision_depth.league_depth', depth['league_depth']), patch.dict(
                    routes, current_league_context=lambda: fixture_context()):
            def fixture_context():
                from types import SimpleNamespace
                # The route projects over the fixture's explicitly patched reader.
                from src.core import projection_intelligence
                return SimpleNamespace(projection=projection_intelligence.projection_service)
            fixture, profile = authenticated_depth(self, empty_reserve=True)
            current = profile['teams']['1']['weekly'][8]
            print(f"Starter entries {type(current['optimal']['entries']).__name__}, count {len(current['optimal']['entries'])}")
            print(f"Reserve entries {type(current['reserve_capacity']['entries']).__name__}, count {len(current['reserve_capacity']['entries'])}")
            self.assertIsInstance(current['optimal']['entries'], tuple)
            self.assertEqual(current['reserve_capacity']['entries'], [])
            with TestClient(fixture.client.app,cookies=fixture.client.cookies,raise_server_exceptions=False) as client:
                status=client.get('/teams/1').status_code
            print(f'Authenticated My Team HTTP status: {status}')
            self.assertEqual(status,500)
            try:
                fixture.client.get('/teams/1')
            except TypeError as cause:
                print(f'{type(cause).__name__}: {cause}')
                self.assertIn('can only concatenate tuple',str(cause))
            else:
                self.fail('Expected the released calculation to raise TypeError')

result=unittest.TextTestRunner(verbosity=2).run(ReleasedRouteRegression())
raise SystemExit(not result.wasSuccessful())
