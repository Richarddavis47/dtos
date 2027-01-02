"""Sleeper-scoped timing and matched responsive trade review replays."""
import asyncio
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from services.matchup_season import prepare_season_matchups
from services.trade_intelligence import _SearchProjectionReader, evaluate_trade_request
from src.core.intelligence.lineup_review import METHOD
from src.core.intelligence.team_strength import prepare_for_data
from tests import test_trade_decision_http_browser as rendered_fixture

BIJAN, BURROW, THIRD = '9509', '6770', '2029-R3-2'
OBSERVED = datetime(2026, 12, 7, 18, tzinfo=timezone.utc)


class ActionableTradeWeekTests(unittest.TestCase):
    def fixture(self, *, superflex=True, current=13, deadline=13, review=0,
                played=True, kickoff=True, missing_week=False, bracket=()):
        f = rendered_fixture.DecisionHTTPBrowserTests()
        f.setUp()
        self.addCleanup(f.doCleanups)
        data = f.data
        league = data['league']
        slots = ['QB', 'RB', 'SUPER_FLEX' if superflex else 'FLEX'] + ['BN'] * 8
        league.update(name='Day Traders replay' if superflex else 'Granite 1-QB fixture',
                      status='in_season', roster_positions=slots)
        league['settings'].update(leg=current, last_scored_leg=current - 1, start_week=1,
            playoff_teams=6, playoff_week_start=14, playoff_round_type=1,
            trade_deadline=deadline, disable_trades=0, trade_review_days=review,
            best_ball=0, bench_lock=1, sub_start_time_eligibility=0, sub_lock_if_starter_active=0)
        league['scoring_settings']['rush_yd'] = 1
        data.update(week=current, roster_positions=slots, scoring_settings=league['scoring_settings'])
        labels = {BIJAN: ('Bijan Robinson', 'RB', 'ATL'), BURROW: ('Joe Burrow', 'QB', 'CIN')}
        roster_ids = [(BIJAN, 'b', 'e', 'g', 'h'), (BURROW, 'd', 'f', 'i', 'j')]
        for index, team in enumerate(data['teams']):
            roster = []
            for p_idx, pid in enumerate(roster_ids[index]):
                pos = 'QB' if p_idx in (1, 2) else 'RB'
                name, pos, nfl = labels.get(pid, ('Fixture ' + pid, pos, 'BUF'))
                player = dict(id=pid, name=name, full_name=name, position=pos,
                    fantasy_positions=[pos], team=nfl, status='Active',
                    roster_slot='Starter' if p_idx < 3 else 'Bench')
                roster.append(player)
                data['players'][pid] = player
            team['players'] = roster
        fixed = {BIJAN: 22, BURROW: 15, 'b': 11, 'e': 12, 'g': 8, 'h': 7,
                 'd': 12, 'f': 17, 'i': 12, 'j': 13}
        f.f.points = fixed
        f.f.prices(**{BIJAN: 821, BURROW: 773})
        team = data['teams'][1]
        team['picks_owned'].append(dict(year=2029, round=3, original_roster_id=2, current_owner_id=2))
        quote = dict(data['market_data']['pick_quotes']['FantasyCalc'][0], year=2029, round=3, value=2400)
        quote['normalization_reference'] = {**quote['normalization_reference'], 'raw_value': 2400, 'normalized_value': 200}
        data['market_data']['pick_quotes']['FantasyCalc'].append(quote)
        market = data['market_data']
        provider = 'FantasyCalc'
        market['provider_status'] = {provider: {'records_retrieved': 100}}
        prices = list(market['providers'][provider].values()) + market['pick_quotes'][provider]
        for price in prices:
            price['normalization_reference'] = {
                'provider': provider, 'generation': 'f' * 64, 'population_size': 100,
                'version': quote['normalization_reference']['version'], 'method': 'provider_range_linear',
                'raw_value': float(price['value']), 'normalized_value': price['value'] // 12,
            }
        projection_time = datetime.now(timezone.utc).isoformat()
        publications = {}
        for week in range(current, 18):
            if missing_week and week == 14:
                continue
            points = {} if week == 13 else {BIJAN: 10, BURROW: 31}
            publications[week] = [
                {'player_id': pid, 'season': 2026, 'week': week, 'updated_at': projection_time,
                 'player': {'position': player['position'], 'team': player['team'], 'status': 'Active'},
                 'stats': {('pass_yd' if player['position'] == 'QB' else 'rush_yd'): points.get(pid, fixed[pid])}}
                for pid in fixed for player in (data['players'][pid],)]
        f.f.reader.publish_horizon(publications, data=data, league_id=league['league_id'], season=2026, current_week=current)
        games = {}
        if kickoff:
            for week in range(current, 18):
                for nfl in ('ATL', 'CIN', 'BUF'):
                    at = OBSERVED + timedelta(days=7 * (week - current), hours=4)
                    games[f'{week}:{nfl}'] = {'kickoff': at.isoformat(), 'reference': f'fixture-{week}-{nfl}'}
        with patch('services.global_evidence.retained_global_evidence', return_value=None):
            prepare_for_data(f.f.reader, data)['lineup_review_schedule'] = {'method': METHOD, 'season': 2026, 'games': games}
        rows = [dict(roster_id=rid, matchup_id=rid, players=list(ids), starters=list(ids[:3]),
                     players_points={pid: points for pid, points in ((BIJAN, 15.2), (BURROW, 10.24))
                                     if pid in ids and played}, points=92.7 if rid == 1 else 169.82)
                for rid, ids in enumerate(roster_ids, 1)]
        async def archived(path):
            return list(bracket) if path.endswith('/winners_bracket') else []
        data['season_matchups'] = asyncio.run(prepare_season_matchups(
            league, current, rows, archived, observed_at=(OBSERVED - timedelta(minutes=1)).isoformat()))
        if os.environ.get('DTOS_ACTIONABLE_WEEK_BASELINE') != '1':
            original_init = _SearchProjectionReader.__init__
            def freeze(reader, *args, **kwargs):
                original_init(reader, *args, **kwargs)
                reader.timing_observed_at = OBSERVED
            self.enterContext(patch.object(_SearchProjectionReader, '__init__', freeze))
        return f

    def evaluate(self, f, *, with_pick=False, workflow='create'):
        row = evaluate_trade_request(f.data, dict(active_roster_id=1, partner_roster_id=2, assets_sent=[BIJAN],
            assets_received=[BURROW, THIRD] if with_pick else [BURROW], strategy='WIN NOW', workflow=workflow))
        return row['evaluation']

    @staticmethod
    def lead(e, side='active'):
        field = 'lineup_comparisons' if side == 'active' else 'partner_lineup_comparisons'
        return e['decision_context'][field]['current_week']

    def test_open_games_and_later_processing_in_one_qb(self):
        f = self.fixture(superflex=False, played=False)
        allowed = self.evaluate(f)
        self.assertEqual(self.lead(allowed)['weeks'], [13])
        self.assertEqual(allowed['decision_context']['lineup_timing']['sides']['active']['state'], 'possible')
        f.data['league']['settings']['trade_review_days'] = 2
        delayed = self.evaluate(f)
        self.assertEqual(self.lead(delayed)['weeks'], [14])
        self.assertIn('processing would miss', delayed['decision_context']['lineup_timing']['sides']['active']['reason'])
        self.assertEqual(allowed['market_evidence'], delayed['market_evidence'])

    def test_locked_slot_needs_current_submitted_evidence(self):
        f = self.fixture(superflex=False, played=False)
        weekly = f.data['season_matchups']['weeks']['13']
        weekly['rows'][0]['starters'] = ['b', BIJAN, '0']
        weekly['rows'][1]['starters'] = ['d', 'i', 'j']
        schedule = f.data['team_strength']['lineup_review_schedule']
        schedule['games']['13:BUF']['kickoff'] = (OBSERVED - timedelta(hours=1)).isoformat()
        result = self.evaluate(f)
        self.assertEqual(self.lead(result)['weeks'], [14])
        self.assertIn('locked players or slots', result['decision_context']['lineup_timing']['sides']['active']['reason'])
        weekly['observed_at'] = (OBSERVED - timedelta(minutes=16)).isoformat()
        result = self.evaluate(f)
        self.assertEqual(self.lead(result)['weeks'], [13])
        self.assertEqual(result['decision_context']['lineup_timing']['sides']['active']['state'], 'unverified')

    def test_missing_timing_is_conditional_and_rollover_closes_deadline(self):
        f = self.fixture(played=False, kickoff=False, current=14)
        expired = self.evaluate(f)['decision_context']['lineup_timing']['sides']['active']
        self.assertIn(expired['state'], {'closed', 'future_planning'})
        self.assertTrue(expired['week'] is None or expired['week'] > f.data['week'])
        f.data['league']['settings']['trade_deadline'] = 16
        unknown = self.evaluate(f)
        self.assertEqual(unknown['decision_context']['lineup_timing']['sides']['active']['state'], 'unverified')
        from services.matchup_season import trade_timing_evidence
        self.assertFalse(trade_timing_evidence(f.data, 14).get('played'))

    def test_postseason_deadline_closes_both_sides_and_manual_review(self):
        f = self.fixture(current=14, deadline=13, played=False)
        league = f.data['league']
        league['status'] = 'post_season'
        expected = 'This league’s trade deadline has passed.'
        closed = self.evaluate(f)
        for side in ('active', 'partner'):
            timing = closed['decision_context']['lineup_timing']['sides'][side]
            self.assertEqual(timing, {'week': None, 'state': 'closed', 'reason': expected})
        for deadline in (16, None):
            league['settings']['trade_deadline'] = deadline
            result = self.evaluate(f)
            for side in result['decision_context']['lineup_timing']['sides'].values():
                self.assertEqual(side['state'], 'unverified')
            self.assertEqual(result['market_evidence'], closed['market_evidence'])
        league['settings']['trade_deadline'] = 13
        with f.browser(390, 844) as page:
            f.ready(page)
            page.select_option('#trade-partner', '2')
            f.select(page, 'sent', BIJAN)
            f.select(page, 'received', BURROW)
            with page.expect_response(lambda r: r.url.endswith('/api/trades/evaluate')) as response:
                page.locator('#trade-run').click()
            self.assertEqual(response.value.status, 200, response.value.text())
            card = page.locator('#trade-result .tw-decision-first').first
            card.get_by_text(expected, exact=True).wait_for()
            self.assertIn('No actionable lineup week was established.', card.inner_text())
            if folder := os.environ.get('DTOS_ACTIONABLE_WEEK_EVIDENCE'):
                page.screenshot(path=str(Path(folder) / 'trade-postseason-closed-390.png'))

    def test_confirmed_playoff_bye_shifts_only_one_side(self):
        bracket = [
            {'r': 1, 'm': 1, 't1': 2, 't2': 3},
            {'r': 1, 'm': 2, 't1': 4, 't2': 5},
            {'r': 2, 'm': 3, 't1': 1, 't2_from': {'w': 1}},
            {'r': 2, 'm': 4, 't1': 6, 't2_from': {'w': 2}},
        ]
        f = self.fixture(played=False, current=14, deadline=16, bracket=bracket)
        result = self.evaluate(f)
        self.assertEqual(self.lead(result)['weeks'], [15])
        self.assertEqual(self.lead(result, 'partner')['weeks'], [14])
        timing = result['decision_context']['lineup_timing']['sides']
        self.assertIn('confirmed Week 14 playoff bye', timing['active']['reason'])
        self.assertNotIn('opponent pending', timing['partner']['reason'])
        self.assertNotIn(14, result['dimensions']['strategic_fit']['active']['production_evidence']['weeks_counted_once'])

    def test_missing_week_is_not_replaced_with_a_later_projection(self):
        f = self.fixture(missing_week=True)
        result = self.evaluate(f)
        self.assertEqual(self.lead(result)['weeks'], [14])
        self.assertIsNone(self.lead(result)['delta'])
        self.assertEqual(result['decision_context']['remaining_lineup_points']['sides']['active']['selected_reason'], 'missing_both')
        self.assertFalse(result['generated_trade_eligible'])

    def test_same_package_and_market_across_trade_entry_workflows(self):
        f = self.fixture()
        with_pick = self.evaluate(f, with_pick=True)
        bare = self.evaluate(f)
        for workflow in ('trade_for', 'shop', 'recommended', 'adjust'):
            row = self.evaluate(f, with_pick=True, workflow=workflow)
            self.assertEqual(row['market_evidence'], with_pick['market_evidence'])
            self.assertEqual(self.lead(row), self.lead(with_pick))
        self.assertEqual((bare['values']['sent'], bare['values']['received']), (821, 773))
        self.assertEqual(with_pick['values']['received'], 973)
        self.assertEqual(bare['values']['sent'], with_pick['values']['sent'])
        self.assertEqual(self.lead(bare), self.lead(with_pick))
        for side in ('active', 'partner'):
            self.assertEqual(self.lead(bare, side)['weeks'], [14])
            profile = bare['dimensions']['strategic_fit'][side]
            self.assertNotIn(13, profile['production_evidence']['weeks_counted_once'])
            self.assertIn('Playoff opponent pending', bare['decision_context']['lineup_timing']['sides'][side]['reason'])

    def test_phone_build_review_in_both_league_formats(self):
        before = os.environ.get('DTOS_ACTIONABLE_WEEK_BASELINE') == '1'
        folder = os.environ.get('DTOS_ACTIONABLE_WEEK_EVIDENCE')
        output = []
        with patch('services.sleeper.sleeper_get', side_effect=AssertionError('Read-only replay must use prepared evidence')):
            for superflex in (True, False):
                f = self.fixture(superflex=superflex)
                for width in (320, 390):
                    with self.subTest(superflex=superflex, width=width), f.browser(width, 844) as page:
                        f.ready(page)
                        page.select_option('#trade-partner', '2')
                        f.select(page, 'sent', BIJAN)
                        f.select(page, 'received', BURROW)
                        f.select(page, 'received', THIRD)
                        page.select_option('#trade-strategy', 'WIN NOW')
                        with page.expect_response(lambda r: r.url.endswith('/api/trades/evaluate')) as response:
                            page.locator('#trade-run').click()
                        self.assertEqual(response.value.status, 200, response.value.text())
                        row = response.value.json()['evaluation']
                        card = page.locator('#trade-result .tw-decision-first').first
                        card.get_by_text('Week ' + ('13' if before else '14'), exact=False).first.wait_for()
                        if not before:
                            self.assertIn('Playoff opponent pending', card.inner_text())
                            card.get_by_text('Week 13 · earlier scenario only', exact=True).click()
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                        output.append(dict(format='superflex' if superflex else '1qb', width=width,
                            values=row['values'], recommendation=row['recommendation'],
                            active=self.lead(row), partner=self.lead(row, 'partner'),
                            timing=row['decision_context'].get('lineup_timing')))
                        if folder:
                            page.screenshot(path=str(Path(folder) / f'trade-{superflex}-{width}.png'), full_page=True)
        if folder:
            (Path(folder) / 'replay.json').write_text(json.dumps(output, indent=2) + '\n')
