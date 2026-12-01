"""Week 12 Trade and Front Office over the same disposable Sleeper publication."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, patch

from routes.front_offices import create_front_offices_router
from src.core.intelligence.team_strength import prepare_for_data
from tests import test_trade_decision_http_browser as browser_fixture


class RoadmapTradeEvidenceTests(unittest.TestCase):
    def fixture(self):
        import dtos_app

        fixture = browser_fixture.DecisionHTTPBrowserTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        data = fixture.data
        league = data['league']
        league.update(name='Day Traders fixture', roster_positions=['QB', 'SUPER_FLEX', 'WR'] + ['BN'] * 10)
        league['settings'].update(leg=12, last_scored_leg=11, playoff_week_start=13)
        league['scoring_settings']['rec_yd'] = 1
        data.update(week=12, roster_positions=league['roster_positions'],
                    scoring_settings=league['scoring_settings'])
        fixture.f.points.update(b=10, e=0, d=15, f=0)
        for team, receivers in zip(data['teams'], (
                [('a-wr', 'Fixture starter receiver'), ('a-backup', 'Fixture reserve receiver')],
                [('c-wr', 'Fixture partner receiver')])):
            for pid, name in receivers:
                player = {'id': pid, 'name': name, 'position': 'WR', 'fantasy_positions': ['WR'],
                          'status': 'Active', 'team': 'BUF', 'roster_slot': 'Bench'}
                team['players'].append(player)
                data['players'][pid] = player.copy()
        fixture.auth.client.app.include_router(create_front_offices_router(
            ensure_fresh=AsyncMock(), require_data=lambda: data, page=dtos_app.page))
        return fixture

    def publish(self, fixture, *, missing, age=0):
        stamp = (datetime.now(timezone.utc) - timedelta(hours=age)).isoformat()
        payloads = {}
        for week in (12, 13, 14, 15):
            rows = [{'player_id': pid, 'season': 2026, 'week': week, 'updated_at': stamp,
                     'player': {'position': 'QB'}, 'stats': {'pass_yd': points}}
                    for pid, points in fixture.f.points.items()]
            for pid, stats in (('a-wr', {'rec_yd': 12}), ('c-wr', {'rec_yd': 8}),
                               ('a-backup', {'adp_dd_ppr': 300} if missing else {'rec_yd': 0})):
                if missing and week == 13 and pid == 'a-wr':
                    continue
                rows.append({'player_id': pid, 'season': 2026, 'week': week, 'updated_at': stamp,
                             'player': {'position': 'WR'}, 'stats': stats})
            payloads[week] = rows
        fixture.f.reader.publish_horizon(payloads, data=fixture.data, league_id='league-1',
                                         season=2026, current_week=12)
        with patch('services.global_evidence.retained_global_evidence', return_value=None):
            prepare_for_data(fixture.f.reader, fixture.data)

    def test_daniels_for_allen_trade_for_and_front_office_at_phone_sizes(self):
        fixture = self.fixture()
        self.publish(fixture, missing=True)
        before = os.environ.get('DTOS_TRADE_EVIDENCE_BASELINE') == '1'
        folder = os.environ.get('DTOS_TRADE_EVIDENCE_CAPTURE')
        records = []
        for width in (320, 390):
            with self.subTest(width=width), fixture.browser(width, 720) as page:
                fixture.ready(page, '/trades/trade-for?front_office=1&asset_id=c&choose_target=1')
                page.select_option('#trade-strategy', 'WIN NOW')
                fixture.select(page, 'sent', 'a')
                with page.expect_response(lambda response: response.url.endswith('/api/trades/evaluate')) as request:
                    page.locator('#trade-run').click()
                self.assertEqual(request.value.status, 200)
                evaluation = request.value.json()['evaluation']
                self.assertEqual(evaluation['assessment_state']['attempt'], 'completed')
                self.assertEqual(evaluation['market_evidence']['availability'], 'full')
                decision = evaluation['decision_context']
                self.assertAlmostEqual(decision['lineup_comparisons']['current_week']['delta'], 7.7)
                self.assertAlmostEqual(decision['partner_lineup_comparisons']['current_week']['delta'], -7.7)
                self.assertFalse(evaluation['generated_trade_eligible'])
                card = page.locator('#trade-result')
                card.locator('.tw-lineup-details > summary').first.press('Enter')
                if not before:
                    self.assertIn('Your team: Week 13', decision['blocker'])
                    self.assertIn('Sleeper supplied no usable scoring statistics', card.inner_text())
                    self.assertIn('Fixture reserve receiver', card.inner_text())
                    self.assertIn('Fixture starter receiver', card.inner_text())
                    backup = evaluation['recorded_lineup_summary']['sides']['active']['weeks'][0][3]
                    self.assertEqual((backup[3], backup[4]), (0, 'partial'))
                    named = next(gap for gap in evaluation['evidence_limitations']['blocking_requirements']
                                 if gap.get('side') == 'active' and gap.get('week') == 13)
                    self.assertIn('WR', named['unsupported_slots'])
                    self.assertTrue(any(gap['name'] == 'Fixture starter receiver' for gap in named['source_gaps']['pre']))
                self.assertEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                if folder:
                    page.screenshot(path=str(Path(folder) / f'day-evaluate-{width}.png'), full_page=True)
                page.locator('#trade-edit').click()
                with page.expect_response(lambda response: response.url.endswith('/api/trades/generate')) as search:
                    page.locator('#trade-find').click()
                self.assertEqual(search.value.status, 200)
                searched = search.value.json()
                self.assertGreater(searched['search_evidence']['evaluated'], 0)
                if folder:
                    page.screenshot(path=str(Path(folder) / f'day-trade-for-{width}.png'), full_page=True)
                self.assertEqual(page.goto('https://dtos.test/front-offices?front_office=1').status, 200)
                if not before:
                    page.get_by_text('Lineup and backup evidence', exact=True).press('Enter')
                    self.assertIn('Known backup subtotal: 0', page.locator('body').inner_text())
                    self.assertIn('Fixture reserve receiver', page.locator('body').inner_text())
                    self.assertIn('Starting slots without projected cover: WR', page.locator('body').inner_text())
                self.assertEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                if folder:
                    page.screenshot(path=str(Path(folder) / f'day-front-office-{width}.png'), full_page=True)
                records.append({'width': width, 'market': evaluation['market_evidence']['availability'],
                                'neutral_totals': [evaluation['market_evidence'][side]['total'] for side in ('sent', 'received')],
                                'recommendation': evaluation['recommendation'], 'rule_reasons': evaluation['recommendation_trace']['rule_reasons'],
                                'delta': [decision['lineup_comparisons']['current_week']['delta'],
                                          decision['partner_lineup_comparisons']['current_week']['delta']]})
        if folder:
            (Path(folder) / 'trade-replay.json').write_text(json.dumps(records, indent=2) + '\n')

    def test_prepared_coverage_keeps_aging_zero_and_rejects_wrong_scoring(self):
        from services.front_office_intelligence import prepared_lineup_coverage

        fixture = self.fixture()
        self.publish(fixture, missing=False, age=72)
        coverage = prepared_lineup_coverage(fixture.data, 1)
        current = next(row for row in coverage['weeks'] if row['week'] == 12)
        self.assertTrue(current['complete'])
        self.assertEqual(current['known_subtotal'], 0)
        self.assertEqual(current['state'], 'provisional')
        self.assertTrue(current['observed'])
        fixture.data['league']['scoring_settings']['rec_yd'] = 2
        self.assertIsNone(prepared_lineup_coverage(fixture.data, 1))
