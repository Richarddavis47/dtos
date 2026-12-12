"""Signed-in Home playoff card and contextual Back on phone layouts."""

import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright

from routes.home import create_home_router
from routes.matchups import create_matchups_router
from routes.teams import create_teams_router
from tests import lineup_review_fixture, test_playoff_readiness as fixtures
from tools.validation.browser_runtime import launch_chromium


class PlayoffReadinessBrowserTests(unittest.TestCase):
    def test_two_leagues_render_correct_week_and_return_home_without_a_source_read(self):
        import dtos_app

        day, day_reader, _ = lineup_review_fixture.prepared(
            self, league_id='disposable-day-superflex', playoff_week_start=8,
            bracket_rows=fixtures.FOUR_TEAM_BRACKET, absent=('q', 'r'), earlier_backup=True, league_status='post_season')
        chain, chain_reader, _ = lineup_review_fixture.prepared(
            self, league_id='disposable-day-chain', playoff_week_start=8,
            bracket_rows=fixtures.FOUR_TEAM_BRACKET, uncertain='w', earlier_backup=True, league_status='post_season')
        granite, granite_reader, _ = lineup_review_fixture.prepared(
            self, league_id='disposable-granite-one-qb', playoff_week_start=8,
            slots=fixtures.ONE_QB_SLOTS, bracket_rows=fixtures.FOUR_TEAM_BRACKET)
        future, future_reader, _ = lineup_review_fixture.prepared(
            self, league_id='disposable-granite-pending', playoff_week_start=9,
            slots=fixtures.ONE_QB_SLOTS, points={'q': None, 'bq': None})
        variants = [(day, day_reader, 8, 'Championship bracket vs. Fixture team 2', 'Review Week 8 lineup'),
                    (chain, chain_reader, 8, 'Championship bracket vs. Fixture team 2', 'Open Week 8 lineup checklist'),
                    (granite, granite_reader, 8, 'Championship bracket vs. Fixture team 2', 'Open Week 8 lineup checklist'),
                    (future, future_reader, 9, 'Opponent pending', 'View Week 9 matchups')]
        state = {'data': day, 'reader': day_reader}
        membership = SimpleNamespace(account_id='disposable-playoff', roster_id=1, league_id=day['league']['league_id'],
                                     team_name='Playoff Manager', franchise_name='Fixture team 1')
        account = SimpleNamespace(membership=membership, display_name='Playoff Manager',
                                  account_id='disposable-playoff', sleeper_username=None, csrf_token='fixture-only')
        navigation = {'scope': 'a' * 64, 'team': '/teams/1'}
        app = FastAPI()
        shared = dict(ensure_fresh=AsyncMock(), require_data=lambda: state['data'], page=dtos_app.page)
        app.include_router(create_home_router(**shared))
        app.include_router(create_matchups_router(**shared))
        app.include_router(create_teams_router(**shared, state={}))
        app.mount('/static', StaticFiles(directory='static'), name='static')

        @app.get('/api/account/navigation-context')
        def navigation_context():
            return navigation

        def context():
            return SimpleNamespace(league_id=state['data']['league']['league_id'],
                                   projection=state['reader'], state={'data': state['data']}, fois_state='current')

        client = TestClient(app)

        def transport(route):
            url = urlsplit(route.request.url)
            if url.hostname != 'dtos.test':
                return route.abort()
            response = client.get(url.path + ('?' + url.query if url.query else ''))
            route.fulfill(status=response.status_code, headers=dict(response.headers), body=response.content)

        target = os.environ.get('DTOS_PLAYOFF_READINESS_EVIDENCE')
        if target:
            Path(target).mkdir(parents=True, exist_ok=True)

        with (
            patch('routes.home.current_account', return_value=account),
            patch('routes.matchups.current_account', return_value=account),
            patch('routes.teams.current_account', return_value=account),
            patch('src.ui.badges.current_account', return_value=account),
            patch('dtos_app.current_account', return_value=account),
            patch.object(dtos_app.account_store, 'memberships', return_value=[]),
            patch('dtos_app.current_league_context', side_effect=context),
            patch('routes.home.current_league_context', side_effect=context),
            patch('routes.matchups.current_league_context', side_effect=context),
            patch('routes.teams.current_league_context', side_effect=context),
            patch('routes.teams.build_team_headquarters', side_effect=AssertionError('Checklist rebuilt team headquarters')),
            patch('services.contextual_navigation.navigation_context', return_value=navigation),
            patch('services.sleeper.sleeper_get', side_effect=AssertionError('Provider read on navigation')),
            sync_playwright() as engine,
        ):
            browser = launch_chromium(engine, headless=True)
            for width, height in ((320, 432), (390, 844), (1280, 900)):
                with self.subTest(width=width), browser.new_context(
                        viewport={'width': width, 'height': height}, has_touch=width < 600) as chromium:
                    chromium.route('**/*', transport)
                    page = chromium.new_page()
                    for index, (data, reader, week, status, action) in enumerate(variants):
                        state.update(data=data, reader=reader)
                        membership.league_id = data['league']['league_id']
                        navigation['scope'] = 'abcd'[index] * 64
                        self.assertEqual(page.goto('https://dtos.test/').status, 200)
                        card = page.get_by_role('region', name='Playoff Readiness')
                        expect(card).to_contain_text(status)
                        expect(card).to_contain_text(f'Week {week}')
                        summary = card.get_by_text('View starter details')
                        if target:
                            card.screenshot(path=str(Path(target, f'home-{index}-{width}.png')), animations='disabled')
                        summary.focus()
                        summary.press('Enter')
                        expect(card.get_by_text('Based on your roster and Week', exact=False)).to_be_visible()
                        if index == 0:
                            expect(card.get_by_role('heading', name='Submitted Sleeper lineup')).to_be_visible()
                            expect(card).to_contain_text('Example BQ 1 can fill')
                        elif index == 3:
                            expect(card).to_contain_text('No supported projected starter for QB')
                            expect(card.get_by_role('heading', name='Submitted Sleeper lineup')).to_have_count(0)
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                        summary.press('Enter')
                        link = card.get_by_role('link', name=action)
                        link.evaluate("element => element.scrollIntoView({block:'center'})")
                        if width < 600:
                            self.assertTrue(link.evaluate("""element => {
                                const bounds = element.getBoundingClientRect();
                                const nav = document.querySelector('.manager-nav').getBoundingClientRect();
                                return bounds.height >= 44 && bounds.bottom <= nav.top
                                    && element.contains(document.elementFromPoint(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2));
                            }"""))
                        fresh_before = shared['ensure_fresh'].await_count
                        link.tap() if width < 600 else link.click()
                        if index != 3:
                            expect(page).to_have_url('https://dtos.test/teams/1/playoff-lineup')
                            expect(page.get_by_role('heading', name='Playoff lineup checklist')).to_be_visible()
                            self.assertEqual(shared['ensure_fresh'].await_count, fresh_before)
                            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                            if index == 0:
                                issues = page.locator('[data-lineup-review="checklist-action"]')
                                expect(issues.nth(0)).to_contain_text('QB · Example Q 1')
                                expect(issues.nth(0)).to_contain_text('Start Example BQ 1')
                                expect(issues.nth(1)).to_contain_text('RB · Example R 1')
                            elif index == 1:
                                fallback = page.get_by_role('region', name='Conditional backup plan')
                                expect(fallback).to_contain_text('FLEX: Example S 1 in for Example W 1')
                                expect(fallback).to_contain_text('Superflex: Example BQ 1 in for Example S 1')
                                expect(fallback).to_contain_text('make these moves together')
                                self.assertGreaterEqual(fallback.get_by_role('link', name='Review in Sleeper').bounding_box()['height'], 44)
                            else:
                                expect(page.get_by_role('heading', name='No open slots need attention')).to_be_visible()
                            if target:
                                page.locator('.playoff-checklist').screenshot(path=str(Path(target, f'checklist-{index}-{width}.png')), animations='disabled')
                            submitted = page.get_by_text('Submitted Sleeper lineup', exact=True)
                            submitted.focus()
                            submitted.press('Enter')
                            expect(page.get_by_text('Lineup last checked', exact=False)).to_be_visible()
                            matchups = page.get_by_role('link', name='View Week 8 matchups')
                            matchups.evaluate("element => element.scrollIntoView({block:'center'})")
                            if width < 600:
                                self.assertTrue(matchups.evaluate("""el => {
                                    const r = el.getBoundingClientRect(), nav = document.querySelector('.manager-nav').getBoundingClientRect();
                                    return r.height >= 44 && r.bottom <= nav.top && el.contains(document.elementFromPoint(r.x + r.width/2, r.y + r.height/2));
                                }"""))
                            matchups.tap() if width < 600 else matchups.click()
                        expect(page).to_have_url(f'https://dtos.test/matchups?week={week}')
                        expect(page.get_by_role('heading', name=f'Week {week} Matchups')).to_be_visible()
                        page.locator('#dtos-back').click()
                        if index != 3:
                            expect(page).to_have_url('https://dtos.test/teams/1/playoff-lineup')
                            page.locator('#dtos-back').click()
                        expect(page).to_have_url('https://dtos.test/')
                        expect(card).to_contain_text(status)
                    membership.league_id = day['league']['league_id']
                    page.reload()
                    expect(card).to_have_count(0)
                    self.assertEqual(client.get('/teams/1/playoff-lineup').status_code, 404)
                    self.assertEqual(client.get('/teams/2/playoff-lineup').status_code, 404)
            browser.close()
