"""Reuse the established Day Traders and Granite schedule replay with fixed package inputs."""
import json
import os
from pathlib import Path

from tests import test_trade_actionable_week as fixture

results = []
for superflex in (True, False):
    for missing in (False, True):
        test = fixture.ActionableTradeWeekTests()
        try:
            league = test.fixture(superflex=superflex, missing_week=missing)
            for workflow in ('create', 'recommended', 'trade_for', 'shop'):
                result = test.evaluate(league, with_pick=True, workflow=workflow)
                context = result['decision_context']
                results.append(dict(league=league.data['league']['name'], missing_week=missing,
                    workflow=workflow, strategy=context['strategy']['resolved'],
                    exact_package={'sent': [fixture.BIJAN], 'received': [fixture.BURROW, fixture.THIRD]},
                    values=result['values'], verdict=context['final_decision'],
                    projected_effects={side: {k: row[k] for k in ('delta', 'weeks', 'state')}
                                       for side in ('active','partner') for row in (test.lead(result, side),)},
                    verdict_change=context.get('verdict_change')))
        finally:
            test.doCleanups()
Path(os.environ['DTOS_VERDICT_REPLAY']).write_text(json.dumps(results, indent=2)+'\n')
