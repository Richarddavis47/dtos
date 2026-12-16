"""Independent read-only comparison of two evaluated disposable closed-window packages."""
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch
import json
import os

from routes.navigation import create_navigation_router
from src.core.intelligence.trade_window import DEADLINE_PASSED
from tests import test_trade_actionable_week as prepared


class ClosedCalculatorReplay(TestCase):
    def test_manual_evaluate_balance_preview_and_compare_after_deadline(self):
        fixture = prepared.ActionableTradeWeekTests.fixture(self, current=14, deadline=13, played=False)
        fixture.data['league']['status'] = 'post_season'
        http = fixture.auth.client
        http.app.include_router(create_navigation_router())
        workspace = http.get('/api/trades/workspace?front_office=1').json()
        self.assertEqual(workspace['closed_trade_window'], DEADLINE_PASSED)
        context = workspace['workspace_context']
        csrf = {'X-CSRF-Token': fixture.auth.csrf}
        output = Path(os.environ.get('DTOS_CLOSED_CALCULATOR_OUTPUT', '/evidence/task-evidence'))
        record = {'head': os.environ['DTOS_EXPECTED_HEAD'], 'tree': os.environ['DTOS_EXPECTED_TREE'],
                  'window': workspace['closed_trade_window'], 'packages': [], 'widths': []}

        def evaluate(page):
            with page.expect_response(lambda r: r.url.endswith('/api/trades/evaluate')) as evaluated:
                page.locator('#trade-run').click()
            self.assertEqual(evaluated.value.status, 200, evaluated.value.text())
            returned = evaluated.value.json()
            decision = returned['evaluation']
            active = decision['decision_context']['lineup_timing']['sides']['active']
            self.assertEqual(active['state'], 'closed')
            record['packages'].append({'sent': decision['values']['sent'], 'received': decision['values']['received'],
                                        'exact_assets_sent': returned['proposal']['assets_sent'],
                                        'exact_assets_received': returned['proposal']['assets_received'],
                                        'lineup_timing': active['state']})
            page.locator('#trade-result > .tw-compare-add').click()
            return returned['proposal']

        with fixture.browser(390, 844) as page:
            fixture.ready(page, '/trades/calculator?front_office=1')
            self.assertIn(DEADLINE_PASSED, page.locator('#trade-window-closed').inner_text())
            page.select_option('#trade-partner', '2')
            fixture.select(page, 'sent', prepared.BIJAN)
            fixture.select(page, 'received', prepared.BURROW)
            with page.expect_response(lambda response: response.url.endswith('/api/trades/balance')) as balance:
                page.locator('#trade-balance-offer').click()
            self.assertEqual(balance.value.status, 200, balance.value.text())
            original = evaluate(page)
            draft = fixture.state(page)
            payload = {**original, 'workspace_context': context, 'repair_mode': 'BETTER_OFFER',
                       'origin_workflow': 'create'}
            response = http.post('/api/trades/assist', json=payload, headers=csrf)
            self.assertEqual(response.status_code, 200, response.text)
            self.assertTrue(response.json()['preview_only'])
            self.assertLessEqual(len(response.json()['results']), 2)
            self.assertEqual(fixture.state(page), draft)
            record['preview'] = {'status': response.status_code, 'preview_only': True, 'results': len(response.json()['results'])}
            page.locator('#trade-edit').click()
            fixture.select(page, 'sent', prepared.BIJAN)
            fixture.select(page, 'sent', 'g')
            fixture.select(page, 'received', prepared.THIRD)
            evaluate(page)
            self.assertLess(abs(record['packages'][0]['received'] - record['packages'][0]['sent']), 100)
            self.assertGreater(abs(record['packages'][1]['received'] - record['packages'][1]['sent']), 400)
            state = fixture.state(page)
            with (patch('routes.trades.generate_trade_workflow', side_effect=AssertionError('Search started')),
                  patch('routes.trades.evaluate_trade_request', side_effect=AssertionError('Offer reevaluated')),
                  patch('routes.trades.compare_trade_requests', side_effect=AssertionError('Comparison made HTTP call'))):
                for width in (320, 390, 1280):
                    page.set_viewport_size({'width': width, 'height': 844})
                    before = list(fixture.requests)
                    page.get_by_role('button', name='Compare selected offers', exact=True).click()
                    panel = page.locator('#trade-comparison')
                    self.assertTrue(panel.is_visible())
                    self.assertIn('Keep the roster', panel.inner_text())
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'), width)
                    page.screenshot(path=str(output/f'closed-window-comparison-{width}.png'))
                    page.get_by_role('button', name='Return to my offer or draft').click()
                    restored = fixture.state(page)
                    self.assertEqual(restored.keys(), state.keys())
                    for scope, values in restored.items():
                        self.assertEqual(values.get('currentProposal'), state[scope].get('currentProposal'))
                        self.assertEqual(values.get('comparisonOffers'), state[scope].get('comparisonOffers'))
                    self.assertEqual(fixture.requests, before)
                    record['widths'].append({'width': width, 'comparison_read_only': True, 'draft_intact': True})
        self.assertFalse(any(path.endswith('/generate') for path, _ in fixture.requests))
        (output/'closed-calculator-replay.json').write_text(json.dumps(record, indent=2)+'\n')


if __name__ == '__main__':
    main(verbosity=2)
