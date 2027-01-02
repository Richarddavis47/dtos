"""My Team and Home use one selected publication. All writes stay in test stores."""
from datetime import timedelta
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, patch
from urllib.parse import urlsplit

from fastapi.staticfiles import StaticFiles
from playwright.sync_api import sync_playwright

from services.front_office_brief import prepared_first_action
from services.player_statistics import game_samples, season_ranks
from services.playoff_readiness import playoff_readiness
from src.ui.home_dashboard import playoff_lead, recheck_lead
from src.ui.team_hub import availability, replacements
from tests.lineup_review_fixture import prepared
from tests.test_home_priorities import postseason
from tests.test_my_team_league_depth import authenticated_depth
from tests.test_player_studio import sample_data
from tools.validation.browser_runtime import launch_chromium


class TeamHubTests(TestCase):
    def test_other_franchises_tied_zero_negative_and_partial_players(self):
        data = sample_data()
        for p in data['players'].values():
            p.update(position='QB', fantasy_positions=['QB', 'TE'])
        source = data['canonical_player_production']['sleeper_actuals']['players']
        def ranks():
            return season_ranks(data, game_samples(data))
        self.assertEqual({key: row.rank for key, row in ranks().items()}, {'free': 1, '4984': 2, '10225': 2})
        self.assertEqual(ranks()['4984'].points, '-2.00')
        source['free'][0]['points'] = -6
        self.assertEqual(ranks()['free'].points, '0.00')
        source['4984'][-1]['points'] = 0
        self.assertEqual(ranks()['10225'].rank, 3)
        source['free'][0]['points'] = None
        self.assertIn('free', game_samples(data))
        self.assertNotIn('free', ranks())
        self.assertEqual(ranks()['4984'].size, 2)
        data['season_matchups']['semantic_generation'] = 'changed'
        self.assertFalse(ranks())

    def test_replacement_identity_is_never_guessed_from_duplicate_names(self):
        people = [dict(id=str(i), name='Same', position='QB') for i in range(3)]
        case = dict(replacement_names=['Same'], lineup_loss=0, linked_moves=[('1', 'QB', 'SUPER_FLEX')])
        diagnostics = dict(evidence={'calculation_supported': True}, starting_ids=['1'], remove_one={'1': case})
        self.assertNotIn('/2.jpg', replacements(diagnostics, people, set()))
        case['replacement_ids'] = ['2']
        html = replacements(diagnostics, people, {'1'})
        for text in ['/1.jpg', '/2.jpg', 'Locked', '+0.00', 'Linked slots', 'Check reserve cover']:
            self.assertIn(text, html)
        self.assertNotIn('-0.00', html)
        # A reserve can already be locked even when the modeled starter is free.
        self.assertNotIn('Locked player · hypothetical only', replacements(diagnostics, people, set()))
        locked_backup = replacements(diagnostics, people, {'2'})
        self.assertIn('/2.jpg', locked_backup)
        self.assertIn('Locked player · hypothetical only', locked_backup)
        self.assertIn('Use the lineup review for available moves.', locked_backup)
        self.assertEqual(availability(dict(roster_slot='Bench'), 'IR',
            dict(participation_note='Listed IR at preparation', participation_label='Injured reserve'), False), ('IR', ''))
        self.assertIn('Check submitted starter', availability(dict(roster_slot='Starter'), 'Out', None, False)[1])
        self.assertIn('No projection', availability({}, 'Active', {}, False)[1])

    def test_watch_survives_expiry_without_carrying_substitutions_or_locked_slots(self):
        d, reader, now = postseason(self)
        def lead(t):
            view = playoff_readiness(d, 1, reader, now=t)
            return playoff_lead(view) or recheck_lead(view)
        self.assertIn('Example BQ 1', lead(now))
        expired = lead(now + timedelta(minutes=16))
        self.assertIn('recheck', expired)
        self.assertNotIn('Example BQ 1', expired)
        self.assertIn('Example R 1', expired)
        self.assertFalse(lead(now + timedelta(hours=3)))
        d['league']['status'] = 'complete'
        self.assertFalse(lead(now))

    def test_regular_week_stale_absence_supersedes_inventory_in_either_window(self):
        item = dict(family='capital', title='Review picks', action='Review', reason='Picks', href='/picks')
        for deadline in (4, 12):
            d, reader, _ = prepared(self, absent='q', uncertain='r')
            d['league']['settings']['trade_deadline'] = deadline
            d['season_matchups']['weeks']['8']['observed_at'] = '2021-01-01T00:00:00Z'
            def select():
                return prepared_first_action(d, 1, d['team_strength'], reader, [item])
            result = select()
            self.assertTrue(result.get('recheck'), result)
            self.assertNotIn('lineup_pair', result)
            self.assertIn('Example Q 1', result['reason'])
            d['league']['status'] = 'complete'
            self.assertEqual(select()['title'], 'Review picks')
        d, reader, _ = prepared(self, points={'bq': 1})
        self.assertFalse((select() or {}).get('recheck'))

    def test_uncertain_cover_uses_the_specific_failure(self):
        d, reader, now = postseason(self)
        view = playoff_readiness(d, 1, reader, now=now)
        issue = view['submitted']['checklist']['unresolved'][0]
        for problem, explanation in [('The complete submitted lineup could not be verified.', 'Lineup incomplete'),
                                     ('Missing projection', 'Recheck projections'),
                                     ('No eligible player or legal rearrangement', 'No eligible backup')]:
            issue['reason'] = problem
            self.assertIn(explanation, playoff_lead(view))


class HomeRecheckBrowserTests(TestCase):
    def test_delayed_brief_and_selector_return_cannot_restore_expired_swap(self):
        import dtos_app
        fixture, _ = authenticated_depth(self)
        data, reader, now = postseason(self)
        fixture.data.update(data)
        client = fixture.client
        self.enterContext(patch('routes.home.current_league_context',
                                return_value=SimpleNamespace(projection=reader, fois_state='current')))
        client.app.include_router(dtos_app.create_navigation_router())
        client.app.include_router(dtos_app.create_home_router(ensure_fresh=AsyncMock(), require_data=lambda: fixture.data,
                                                            page=dtos_app.page, generation_provider=lambda: self.id()))
        client.app.mount('/static', StaticFiles(directory='static'))
        from tests.test_playoff_readiness import FOUR_TEAM_BRACKET
        healthy, fresh_reader, _ = prepared(self, league_id='league-1', playoff_week_start=8,
                                             league_status='post_season', bracket_rows=FOUR_TEAM_BRACKET)
        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                page = browser.new_page(viewport={'width': 390, 'height': 844}, has_touch=True)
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
                priority = page.locator('#home-priority')
                self.assertIn('Example BQ 1', priority.inner_text())
                # Hold an older request, expire the rendered watch, then return
                # the newer inventory response before the older response.
                page.evaluate("""() => {
                  const real=window.fetch, clock=Date.now;
                  window.finish=[]; window.restoreClock=()=>{Date.now=clock};
                  window.fetch=(url,opts)=>String(url).includes('/api/trades/home-opportunities')
                    ? new Promise(resolve=>window.finish.push(()=>real(url).then(resolve))) : real(url,opts);
                  document.dispatchEvent(new Event('visibilitychange'));
                  Date.now=()=>clock()+16*60000;
                  document.dispatchEvent(new Event('visibilitychange'));
                }""")
                page.wait_for_function('finish.length===2')
                page.evaluate('finish[1]()')
                page.evaluate('finish[0]()')
                page.evaluate("restoreClock()")
                self.assertIn('recheck', priority.inner_text())
                self.assertNotIn('Example BQ 1', priority.inner_text())
                fixture.data['season_matchups']['weeks']['8']['observed_at'] = '2021-01-01T00:00:00Z'
                for back in ('browser', 'application'):
                    select = page.locator('#front-office')
                    select.evaluate("""e=>{for(let n=e;n;n=n.parentElement)if(n.tagName==='DETAILS')n.open=true;
                        e.scrollIntoView({block:'center',behavior:'instant'})}""")
                    select.select_option('2')
                    before = select.bounding_box()['y']
                    page.get_by_role('button', name='View franchise').tap()
                    page.wait_for_url('**/teams/2*')
                    self.assertIn('Fixture team 2', page.locator('.thq-title').inner_text())
                    if back == 'browser':
                        page.go_back(wait_until='networkidle')
                    else:
                        page.locator('#dtos-back').tap()
                        page.wait_for_url('https://dtos.test/', wait_until='networkidle')
                    select.wait_for()
                    self.assertEqual(select.input_value(), '2')
                    self.assertLess(abs(select.bounding_box()['y']-before), 85)
                    self.assertIn('recheck', priority.inner_text())
                page.reload(wait_until='networkidle')
                self.assertIn('recheck', priority.inner_text())
                # A later complete, healthy observation must release the warning.
                fixture.data.update(healthy)
                with patch('routes.home.current_league_context',
                           return_value=SimpleNamespace(projection=fresh_reader, fois_state='current')):
                    page.reload(wait_until='networkidle')
                    self.assertFalse(priority.locator('[data-needs-recheck],.hq-alert').count())
                    self.assertNotIn('Lineup advice needs a recheck', priority.inner_text())
                self.assertFalse(posts)
            finally:
                browser.close()
