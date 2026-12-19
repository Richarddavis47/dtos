"""Independent slot arithmetic, legal reserve evidence and authenticated previews."""

from copy import deepcopy
from datetime import datetime, timezone
import os
from pathlib import Path
import unittest
from time import perf_counter
from unittest.mock import patch

from services import roster_space_planner as planner
from src.core.accounts.scenarios import Conflict
from src.core.trade_intelligence.roster_space import capacity_evidence, prepared_capacity
from tests import test_franchise_value as portfolio
from tests import test_market_opportunities as opportunities


class RosterSpaceTests(unittest.TestCase):
    def setUp(self):
        self.data = portfolio.fixture()
        self.league = self.data['league']
        self.league['roster_positions'] += ['BN'] * 15
        self.league['settings'].update(reserve_slots=3, taxi_slots=4, taxi_years=2,
                                       taxi_deadline=5, taxi_allow_vets=1)
        self.team, self.partner = self.data['teams'][:2]
        self.team['players'] += [dict(id=f'p{i}', position='WR', name=f'Player {i}', roster_slot='Bench')
                                 for i in range(21)]
        for team in self.data['teams']:
            team['sleeper_membership_verified'] = True
        self.data['players_fetched_at'] = datetime.now(timezone.utc).isoformat()
        self.data['players'] = {'1c': {'status': 'Active', 'injury_status': 'IR'},
                                'p0': {'status': 'Active', 'injury_status': None, 'years_exp': 1},
                                'p1': {'status': 'Active', 'injury_status': 'IR', 'years_exp': 3}}
        self.team['picks_owned'] = [dict(season=2027, round=1, original_roster_id=1,
                                         original_team='Club 1', current_owner_id=1)]

    def model(self):
        return planner.current(self.data, self.team, set(), 'fixture')

    def preview(self, moves, protected=()):
        before = deepcopy(self.data)
        self.data['market_data'] = {}
        check = planner.preview(self.data, 1, self.model(), set(protected), moves, None)
        self.assertEqual(self.data, before)
        return check

    def test_full_roster_future_pick_and_reserve_occupancy(self):
        model = self.model()
        self.assertEqual((model['slots']['active'], model['slots']['limit'], model['slots']['room']), (22, 22, 0))
        self.assertEqual(model['slots']['reserves'], {'IR': (1, 3), 'Taxi': (1, 4)})
        self.assertIsNone(model['pending'])
        result = self.preview([['pick', '2027-R1-1']])
        self.assertEqual(result['retained'], 1)
        self.assertEqual(result['capacity']['room'], 0)

    def test_recent_draft_arrival_clears_when_already_assigned(self):
        self.data.update(roster_observed_ms=100, draft_last_pick_evidence={'draft': 110})
        self.data['drafts'] = [dict(draft_id='draft', league_id='league-1', season='2026',
                                    settings={'player_type': 1}, status='complete')]
        self.data['draft_picks'] = [dict(draft_id='draft', pick_no=1, player_id='rookie', roster_id=1)]
        self.data['players']['rookie'] = {'full_name': 'Confirmed selection', 'position': 'WR'}
        self.assertEqual(self.model()['pending'], 1)
        self.team['players'].append(dict(id='rookie', name='Confirmed selection', roster_slot='Taxi'))
        self.assertEqual(self.model()['pending'], 0)
        self.assertEqual(self.model()['slots']['active'], 22)
        self.assertEqual(self.model()['slots']['reserves']['Taxi'][0], 2)

    def test_duplicate_and_nonstandard_format(self):
        duplicate = deepcopy(self.team['players'][0])
        self.team['players'].append(duplicate)
        self.assertIsNone(self.model()['slots']['active'])
        data = portfolio.fixture(n=12, best=True)
        data['league']['roster_positions'] += ['IDP_FLEX', 'REC_FLEX']
        team = data['teams'][0] | {'sleeper_membership_verified': True}
        self.assertEqual(prepared_capacity(data['league'], team)['starters'], 9)
        self.assertEqual(prepared_capacity(data['league'], team)['active'], 1)
        data['league']['roster_positions'].append('unknown')
        self.assertIsNone(prepared_capacity(data['league'], team)['room'])

    def test_consolidation_and_reserve_trade_use_assignment(self):
        result = self.preview([['trade', 'p1,p0', '2a']])
        self.assertEqual((result['capacity']['active'], result['capacity']['room']), (21, 1))
        self.assertEqual(result['partners'][0][1], 1)
        self.assertEqual(result['partners'][0][2]['active'], 2)
        self.assertEqual(result['offer'], {'active_roster_id': 1, 'partner_roster_id': 2,
                                           'assets_sent': ['p1', 'p0'], 'assets_received': ['2a']})
        result = self.preview([['trade', '1b,1c', '2a']])
        self.assertEqual(result['capacity']['active'], 23)
        self.assertEqual(result['capacity']['reserves'], {'IR': (0, 3), 'Taxi': (0, 4)})
        cap = capacity_evidence(
            {'players': ['x', 'y'], 'reserve': ['y'], 'taxi': []},
            {'players': ['x', 'z'], 'reserve': [], 'taxi': []}, ['QB', 'BN'],
        )
        self.assertEqual((cap['pre_active_players'], cap['post_active_players']), (1, 2))

    def test_combined_activations_separate_from_confirmed_occupancy(self):
        one = self.preview([['activate', '1c']])
        both = self.preview([['activate', '1c'], ['activate', '1b'], ['ir', 'p1']])
        self.assertEqual(one['capacity']['active'], 23)
        self.assertEqual(both['capacity']['active'], 23)
        self.assertEqual(both['capacity']['reserves'], {'IR': (1, 3), 'Taxi': (0, 4)})
        self.assertEqual(self.model()['slots']['active'], 22)

    def test_taxi_evidence_and_missing_confirmation(self):
        self.assertEqual(planner.reserve_eligibility(self.data, 'p0', 'Taxi')[0], 'eligible')
        result = self.preview([['taxi', 'p0']])
        self.assertEqual(result['capacity']['room'], 1)
        self.assertEqual(planner.reserve_eligibility(self.data, 'p1', 'Taxi')[0], 'ineligible')
        self.data['week'] = 5
        self.assertEqual(planner.reserve_eligibility(self.data, 'p0', 'Taxi')[0], 'expired')
        self.league['settings'].pop('taxi_deadline')
        self.assertEqual(planner.reserve_eligibility(self.data, 'p0', 'Taxi')[0], 'unknown')

    def test_protection_closed_trade_and_missing_price(self):
        with self.assertRaisesRegex(Conflict, 'protected'):
            self.preview([['drop', 'p1']], protected={'player:p1'})
        self.data['week'] = 18
        result = self.preview([['trade', 'p1,p0', '2a']])
        self.assertIsNone(result['market'])
        self.assertIsNone(result['after'])
        self.assertIn('deadline has passed', planner.planning_window(self.league, 18)[1])
        self.assertEqual(planner.advice(self.data, self.model(), set(), None, 1), ([], []))


class PrivateRosterSpaceTests(unittest.TestCase):
    def setUp(self):
        h = opportunities.AccountJourneys()
        self.addCleanup(h.doCleanups)
        self.helper, self.fixture = h.fixture(True)
        self.ed = self.fixture.editor
        self.client = self.ed.client
        self.data = self.ed.data
        for team in self.data['teams']:
            team['sleeper_membership_verified'] = True
            for player in team['players']:
                if player['id'] == 'b':
                    player['name'] = 'Long Fixture Quarterback Surname'

    def test_upcoming_class_and_later_trade_choices_are_distinct(self):
        team = self.data['teams'][0]
        self.data['league'].update(season=2026, status='in_season')
        first = dict(year=2027, round=1, original_roster_id=2, original_team='Visitors', current_owner_id=1)
        later = dict(first, year=2029)
        team['picks_owned'] = self.data['pick_ledger'] = [first, later]
        response = self.client.get(planner.PATH)
        form = response.text.split('Try a move</h2>')[1]
        self.assertIn('2027 draft', form)
        self.assertIn('Later picks', form)
        self.assertIn('value="pick:2027-R1-2"', form)
        self.assertNotIn('value="pick:2029-R1-2"', form)
        self.assertIn('value="2029-R1-2">2029 Round 1 · Visitors', form)
        basis = opportunities.Form(response.text).fields['basis']
        preview = self.client.get(planner.PATH + '?basis=' + basis + '&move=pick:2027-R1-2')
        self.assertIn('1 draft arrival', preview.text)
        self.assertNotIn('<option value="pick:2027-R1-2"', preview.text)
        self.assertIn('name="move" value="pick:2027-R1-2"', preview.text)
        self.assertIn('value="2029-R1-2"', preview.text)
        self.assertEqual(planner.own_picks(dict(team, picks_owned=[dict(first, season=2028)]), 2027), {})

    def test_preview_choices_follow_the_simulated_team(self):
        response = self.client.get(planner.PATH)
        basis = opportunities.Form(response.text).fields['basis']
        path = planner.PATH + '?basis=' + basis + '&move=trade:a,b:c'
        preview = self.client.get(path)
        self.assertIn('Preview ·', preview.text)
        form = preview.text.split('Try a move</h2>')[1]
        self.assertNotIn('value="drop:b"', form)
        self.assertNotIn('value="drop:a"', form)
        self.assertNotIn('value="c"', form.split('name="get"')[1].split('</select>')[0])
        self.assertIn('value="drop:c"', form)
        self.assertIn('value="drop:b"', self.client.get(planner.PATH).text)
        self.assertNotIn('value="drop:c"', self.client.get(planner.PATH).text)

    def test_incomplete_preview_explains_both_coverage_counts(self):
        from components.roster_space_planner import points

        before = dict(points=0, count=0, week=10)
        after = dict(points=None, count=1, missing=['QB & RB'], week=10)
        html = points(dict(before=before, after=after))
        self.assertIn('Week 10', html)
        self.assertIn('0.00', html)
        self.assertIn('1 player', html)
        self.assertIn('QB &amp; RB', html)
        self.assertNotIn('+0.00', html)

    def test_two_sent_players_survive_the_real_form_redirect(self):
        blank = self.client.get(planner.PATH)
        basis = opportunities.Form(blank.text).fields['basis']
        url = planner.PATH + '?basis=' + basis
        for second, sent in [('b', 'a,b'), ('', 'a')]:
            with self.subTest(second=second):
                response = self.client.get(url + '&give=a&give=' + second + '&get=c')
                self.assertEqual(len(response.history), 1)
                self.assertEqual(response.request.url.params.get_list('move'), ['trade:' + sent + ':c'])
                self.assertIn('Load this offer into Calculator', response.text)
                self.assertIn('value="trade:' + sent + ':c"', response.text)
        invalid = self.client.get(url + '&give=a&give=b&give=e&get=c')
        self.assertNotIn('Load this offer into Calculator', invalid.text)
        self.assertNotIn('Preview ·', invalid.text)

    def test_ordered_moves_survive_reload_and_undo_with_authorized_scope(self):
        blank = self.client.get(planner.PATH)
        basis = opportunities.Form(blank.text).fields['basis']
        path = planner.PATH + '?basis=' + basis + '&move=drop:b&append=drop:e'
        result = self.client.get(path)
        self.assertEqual(result.request.url.params.get_list('move'), ['drop:b', 'drop:e'])
        for query in ('', '&league=foreign&front_office=2&league_id=foreign'):
            page = self.client.get(str(result.request.url) + query).text
            choices = page.split('Try a move</h2>')[1]
            for pid in ('b', 'e'):
                self.assertIn('name="move" value="drop:' + pid + '"', choices)
                self.assertNotIn('<option value="drop:' + pid + '"', choices)
            self.assertIn('move=drop%3Ab">Undo last move', page)

    def test_account_and_stale_preview(self):
        original = self.client.get(planner.PATH)
        self.assertEqual(original.status_code, 200, original.text)
        basis = opportunities.Form(original.text).fields['basis']
        route = planner.PATH + '?basis=' + basis + '&append=drop:b'
        preview = self.client.get(route)
        self.assertIn('Preview ·', preview.text, preview.text)
        self.assertEqual(set(preview.headers['cache-control'].split(', ')), {'private', 'no-store'})
        self.data['roster_observed_ms'] = 100
        self.assertIn('session changed', self.client.get(route).text)
        self.ed.use_account('account-b')
        after = self.client.get(route)
        self.assertNotIn('Preview ·', after.text)
        self.assertNotIn('Removed b', after.text)

    def test_modeled_trade_handoff_preserves_terms_and_is_explicit(self):
        from playwright.sync_api import sync_playwright
        from tools.validation.browser_runtime import launch_chromium

        pw = self.enterContext(sync_playwright())
        browser = launch_chromium(pw, headless=True)
        self.addCleanup(browser.close)
        page, requests, _, _, errors = self.helper.page(browser, self.fixture)
        page.goto(self.helper.origin + planner.PATH)
        basis = page.locator('input[name=basis]').first.get_attribute('value')
        path = planner.PATH + '?basis=' + basis + '&move=trade:a,b:c'
        page.goto(self.helper.origin + path)
        preview = page.locator('#roster-preview')
        preview.wait_for()
        page.get_by_role('button', name='Load this offer into Calculator').click()
        page.wait_for_url('**/trades/calculator?front_office=1')
        page.wait_for_function("!document.querySelector('#trade-context').textContent.includes('Loading')")
        draft = self.helper.draft(page)['currentProposal']
        self.assertEqual(draft['partner'], 2)
        self.assertEqual(draft['sent'], ['a', 'b'])
        self.assertEqual(draft['received'], ['c'])
        self.assertFalse([r for r in requests if r[0] == 'POST'])
        self.assertFalse(errors)
        page.go_back(wait_until='domcontentloaded')
        preview.wait_for()

    def test_phone_and_desktop_exact_preview_visible(self):
        from playwright.sync_api import sync_playwright
        from tools.validation.browser_runtime import launch_chromium

        pw = self.enterContext(sync_playwright())
        browser = launch_chromium(pw, headless=True)
        self.addCleanup(browser.close)
        with patch('services.sleeper.sleeper_get', side_effect=AssertionError('No provider work')):
            for width in (320, 375, 390, 1280):
                with self.subTest(width=width):
                    page, requests, _, _, errors = self.helper.page(browser, self.fixture, width, 730)
                    try:
                        started = perf_counter()
                        page.goto(self.helper.origin + planner.PATH)
                        opened = perf_counter()
                        self.assertEqual(page.get_by_role('heading', name='Roster Space Planner', exact=True).count(), 1)
                        move = page.get_by_label('Move or selection')
                        move.select_option('drop:b')
                        button = page.get_by_role('button', name='Preview move')
                        if width == 390:
                            button.scroll_into_view_if_needed()
                            box = button.bounding_box()
                            cdp = page.context.new_cdp_session(page)
                            cdp.send('Emulation.setTouchEmulationEnabled', {'enabled': True})
                            cdp.send('Input.dispatchTouchEvent', {
                                'type': 'touchStart', 'touchPoints': [
                                    {'x': box['x'] + box['width'] / 2, 'y': box['y'] + box['height'] / 2}]})
                            cdp.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
                            cdp.detach()
                        else:
                            button.focus()
                            button.press('Enter')
                        preview = page.locator('#roster-preview')
                        preview.wait_for()
                        print(f'Roster Space {width}px · initial {(opened-started)*1000:.1f} ms '
                              f'· update {(perf_counter()-opened)*1000:.1f} ms', flush=True)
                        self.assertIn('Removed Long Fixture Quarterback Surname', preview.inner_text())
                        for label in ('Undo last move', 'Reset preview'):
                            self.assertEqual(preview.get_by_role('link', name=label).evaluate(
                                '(link) => link.getClientRects().length'), 1)
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                        if folder := os.getenv('DTOS_ROSTER_SPACE_EVIDENCE'):
                            Path(folder).mkdir(parents=True, exist_ok=True)
                            preview.screenshot(path=str(Path(folder) / f'roster-preview-{width}.png'))
                        page.get_by_role('link', name='Reset preview').click()
                        self.assertEqual(preview.count(), 0)
                        page.go_back(wait_until='domcontentloaded')
                        preview.wait_for()
                        page.get_by_role('link', name='Undo last move').click()
                        self.assertEqual(preview.count(), 0)
                        self.assertFalse(errors)
                        self.assertFalse([r for r in requests if r[0] == 'POST'])
                    finally:
                        page.close()
