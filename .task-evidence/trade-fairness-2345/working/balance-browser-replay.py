import json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import sys
import subprocess
from unittest.mock import patch
import dtos_app
from tests import test_trade_calculator_browser as calculator
from tests import test_trade_scout_state_browser as scout

output = Path(sys.argv[1])
output.mkdir(parents=True, exist_ok=False)
fixture = calculator.CalculatorBrowserTests()
fixture.setUp()
workspace_markdown = scout.trade_workspace


def themed_workspace(*args, **kwargs):
    return dtos_app.page('Trade Center', workspace_markdown(*args, **kwargs)).body.decode()


records = []
for width in (320, 375, 390, 430, 1280):
    for outcome in ('empty', 'equal', 'ready'):
        def reply(route, request):
            if outcome == 'empty':
                route.fulfill(json={'state': 'NO_CREDIBLE_BALANCING_OPTION', 'results': [], 'count': 0,
                                    'quiet_state': 'No eligible adjustment improved the price gap.'})
            elif outcome == 'ready':
                fixture.balancing(route, request)
            else:
                raise AssertionError('An already balanced offer should make no Balance request')
        workspace = deepcopy(fixture.data)
        if outcome == 'equal':
            workspace['teams'][1]['assets'][0]['trade_value'] = 400
        with patch.object(scout, 'trade_workspace', themed_workspace), fixture.fixture.page(
            width, workspace=workspace, api=reply
        ) as (page, requests):
            fixture.build(page)
            original = fixture.state(page)['currentProposal']
            button = page.locator('#trade-balance-offer')
            if outcome == 'equal':
                assert button.is_disabled() and not requests
            else:
                button.click()
                page.wait_for_function('!document.querySelector("#trade-balance-offer").disabled')
            status = page.locator('#calculator-balance-status')
            section = page.locator('#trade-result')
            record = dict(width=width, outcome=outcome, status=status.inner_text(),
                          operation=page.locator('#trade-operation-announcement').text_content(),
                          secondary_status=page.locator('#recommendation-status').text_content(),
                          raw_comparison=page.locator('#trade-balance').inner_text(),
                          result=section.inner_text(),
                          actions=section.get_by_role('button').all_text_contents(),
                          balance_enabled=button.is_enabled(), requests=len(requests),
                          unchanged=fixture.state(page)['currentProposal']==original,
                          width_measured=page.evaluate('document.documentElement.scrollWidth'))
            page.locator('#trade-balance-offer').evaluate(
                "el=>el.scrollIntoView({block:'center',behavior:'instant'})")
            page.screenshot(path=output/f'balance-{outcome}-{width}.png')
            records.append(record)
fixture.doCleanups()
(output/'browser.json').write_text(json.dumps(records, indent=2)+'\n')
(output/'capture-source.json').write_text(json.dumps({
    'commit': subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
    'tree': subprocess.check_output(['git','rev-parse','HEAD^{tree}'],text=True).strip(),
    'workspace_javascript_sha256': sha256(Path('static/js/trade_workspace.js').read_bytes()).hexdigest(),
},indent=2)+'\n')
