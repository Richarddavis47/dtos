"""Permanent Home regressions on the submitted lineup and signed-in routes."""
from datetime import timedelta
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch
from urllib.parse import urlsplit

from fastapi.staticfiles import StaticFiles
from playwright.sync_api import sync_playwright
from routes.home import create_home_router
from routes.navigation import create_navigation_router
from services.playoff_readiness import playoff_readiness
from services.transactions import normalize_transactions
from src.ui.home_dashboard import activity, playoff_lead, team_marks, value_panel
from tests import test_franchise_value as value
from tests.lineup_review_fixture import prepared
from tests.test_my_team_league_depth import authenticated_depth
from tests.test_playoff_readiness import FOUR_TEAM_BRACKET
from tools.validation.browser_runtime import launch_chromium


def postseason(case):
    return prepared(case, league_id='league-1', playoff_week_start=8, bracket_rows=FOUR_TEAM_BRACKET,
                    league_status='post_season', uncertain=('q', 'r'), earlier_backup=True)


class FranchiseHomeTests(unittest.TestCase):
    def test_multiple_conditions_do_not_invent_two_backups(self):
        data, service, now = postseason(self)
        def lead(at):
            return playoff_lead(playoff_readiness(data, 1, service, now=at))

        active = lead(now)
        self.assertEqual(active.count('Questionable'), 2)
        self.assertEqual(active.count('Example BQ 1'), 1)
        self.assertIn('No verified backup', active)
        self.assertIn('Backup locks first', active)
        self.assertNotIn('Example BQ 1', lead(now + timedelta(minutes=6)))
        self.assertFalse(lead(now + timedelta(minutes=16)))
        data['league']['settings']['best_ball'] = 1
        self.assertFalse(lead(now))

    def test_selected_league_uses_only_its_verified_owner_image(self):
        data = dict(teams=[dict(roster_id=1, owner_id='1', team_name='One', avatar='account')],
                    owners=[dict(user_id='1', metadata=dict(avatar='https://sleepercdn.com/uploads/one')),
                            dict(user_id='2', metadata=dict(avatar='other'))])
        self.assertIn('/uploads/one', team_marks(data)[1])
        data['owners'][0]['metadata']['avatar'] = 'https://other.example/uploads/not-allowed'
        self.assertIn('/thumbs/account', team_marks(data)[1])
        data['teams'][0]['avatar'] = ''
        self.assertNotIn('<img', team_marks(data)[1])
        self.assertIn('club-crest', team_marks(data)[1])

    def test_direction_requires_completion_and_pick_identity_is_preserved(self):
        raw = dict(transaction_id='573', type='free_agent', status='complete', adds={'1': 1}, drops={'2': 1})
        data = dict(transactions=[raw], teams=[dict(roster_id=1, team_name='Alpha'), dict(roster_id=2, team_name='Beta')],
                    players={'1': dict(full_name='A', team='BUF', position='WR'), '2': dict(full_name='B')})
        def feed():
            return activity(normalize_transactions(data), team_marks(data), set())
        html = feed()
        for part in ('Alpha', 'Added', 'Dropped', 'WR · BUF', '/transactions?q=573'):
            self.assertIn(part, html)
        self.assertNotIn('button', html)
        raw.update(status='failed')
        self.assertNotIn('Added', feed())
        raw.update(type='trade', status='complete', draft_picks=[
            dict(roster_id=2, owner_id=2, previous_owner_id=1, season='2029', round=3)])
        for part in ('2029 Round 3', 'Original · Beta', 'Alpha → Beta', '/trades/history/573'):
            self.assertIn(part, feed())

    def test_value_trend_requires_three_comparable_observations(self):
        data = value.fixture()
        rows = [value.capture(data, i, prices={'1a': cost}) for i, cost in enumerate((110, 120, 100))]
        data['value_observed_at'] = rows[-1]['at']
        with patch('services.value_archive.history', return_value=rows):
            self.assertIn('-20 since last update', value_panel(data, 1))
            self.assertIn('160, 170, 150', value_panel(data, 1))
            rows.pop(0)
            self.assertNotIn('polyline', value_panel(data, 1))
            data['value_observed_at'] = value.at(4)
            self.assertNotIn('since last update', value_panel(data, 1))

    def test_authenticated_priority_survives_brief_and_power_returns_to_expanded_home(self):
        import dtos_app

        fixture, _ = authenticated_depth(self)
        data, service, _ = postseason(self)
        for team in data["teams"]:
            team.setdefault("owner", "Unassigned")
        fixture.data.update(data)
        client = fixture.client
        context = SimpleNamespace(projection=service, fois_state='current')
        self.enterContext(patch('routes.home.current_league_context', return_value=context))
        client.app.include_router(create_navigation_router())
        client.app.include_router(create_home_router(ensure_fresh=AsyncMock(), require_data=lambda: fixture.data,
                                                     page=dtos_app.page, generation_provider=lambda: self.id()))
        client.app.mount('/static', StaticFiles(directory='static'))
        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                page = browser.new_page(viewport={'width': 320, 'height': 432}, has_touch=True)
                page.set_default_timeout(7000)
                posts = []

                def serve(route):
                    url = urlsplit(route.request.url)
                    if route.request.method != 'GET':
                        posts.append(url.path)
                        return route.abort()
                    if url.hostname != 'dtos.test':
                        return route.abort()
                    response = client.get(url.path + ('?' + url.query if url.query else ''))
                    route.fulfill(status=response.status_code, content_type=response.headers.get('content-type'),
                                  body=response.content)

                page.route('**/*', serve)
                page.goto('https://dtos.test/', wait_until='networkidle')
                self.assertEqual(page.locator('#home-priority .hq-alert').count(), 2)
                page.locator('#home-more-tools > summary').tap()
                page.get_by_text('Team comparisons', exact=True).tap()
                page.get_by_role('link', name='Open team assessments', exact=False).tap()
                page.locator('#power h2').wait_for()
                self.assertEqual(page.locator('#power h2').inner_text(), 'Power rankings')
                self.assertEqual(page.locator('#power .ds-you').count(), 1)
                page.go_back()
                page.get_by_role('link', name='Open team assessments', exact=False).wait_for()
                self.assertGreater(page.evaluate('scrollY'), 0)
                self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), 320)
                self.assertFalse(posts)
                # A delayed Brief expands after the first scroll restoration.
                # Back must still return to the visible Trade shortcut.
                page.locator('#home-brief-details > summary').tap()
                more = page.get_by_role('link', name='Explore more trades', exact=False)
                more.evaluate('e => e.scrollIntoView({block:"center",behavior:"instant"})')
                with page.expect_navigation(wait_until='domcontentloaded'):
                    more.tap()
                page.go_back(wait_until='networkidle')
                more.wait_for()
                page.wait_for_function('''() => {
                    const a = document.querySelector('#home-brief-details a[href*="trades/recommended"]');
                    if (!a) return false;
                    const box = a.getBoundingClientRect();
                    return box.top >= 0 && box.bottom <= innerHeight;
                }''')
                self.assertFalse(posts)
            finally:
                browser.close()
