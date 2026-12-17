"""Recompute the audit arithmetic and reconcile the original exact-source replays."""
from decimal import Decimal
import json

from common import BASE, digest, load_source, write_json


source = load_source()
inputs = [BASE / side / 'calculations-final.json' for side in ('before', 'after')]
baseline, candidate = (json.loads(path.read_text()) for path in inputs)
assert baseline['head'] == source['baseline'] and candidate['head'] == source['candidate']
previous, current = baseline['cases'], candidate['cases']
assert previous.keys() == current.keys()
for name in current:
    if 'market_evidence' not in current[name]:
        continue
    for field in ('market_evidence', 'package_adjustment', 'values', 'legal', 'trade_week', 'generated_trade_eligible'):
        assert previous[name][field] == current[name][field], (name, field)


def assert_totals(name, sent, received):
    evidence = current[name]['market_evidence']
    expected = sum(sent), sum(received)
    observed = evidence['sent']['total'], evidence['received']['total']
    assert expected == observed, (name, expected, observed)
    return {'sent': expected[0], 'received': expected[1], 'difference': expected[1] - expected[0]}


arithmetic = {
    'A-later-audit-prices': assert_totals('A-later-audit-prices', (450, 497, 207), (746, 358)),
    'C-conventional-1QB': assert_totals('C-conventional-1QB', (829,), (858,)),
    'D-WIN NOW': assert_totals('D-WIN NOW', (317,), (858,)),
}
assert Decimal(50) <= Decimal('0.05') * 1154
for strategy in ('WIN NOW', 'RETOOL', 'REBUILD', 'None'):
    for key, received in (('B', (745,)), ('B-third', (745, 200))):
        name = f'{key}-{strategy}'
        arithmetic[name] = assert_totals(name, (829,), received)
        assert current[name]['trade_week'] == {'active': 9, 'partner': -9}
        assert not current[name]['generated_trade_eligible']

original = current['A-original']
assert original['values']['sent'] == original['values']['received'] == 1166
assert original['trade_week'] == {'active': 15.10, 'partner': -20.05}
average = original['loop']['partner']['production_evidence']['mean_weekly_delta']
assert Decimal(str(average)).quantize(Decimal('.01')) == Decimal('-14.26')
rejection = current['A-discovery-admission']
assert rejection == previous['A-discovery-admission']
assert rejection['full_evaluations'] == 1 and rejection['count'] == 0
assert '2028-R3-1' in rejection['evaluated_package']['assets_sent']
assert current['A-supported-partner-rebuild']['generated_trade_eligible']
assert not any(current[name]['generated_trade_eligible'] for name in ('A-original', 'A-Burrow-only', 'A-extra-RB'))
assert original['decision']['package_fairness']['limiting_sides'] == ['partner']

target = rejection['evaluated_package']
previous_balance = previous['A-balance-add-exact-third']
current_balance = current['A-balance-add-exact-third']
before = next(row for row in previous_balance['results'] if row['proposal'] == target)
after = next(row for row in current_balance['near_misses'] if row['proposal'] == target)
assert before['difference'] == after['difference'] == 0 and not after['qualified']
assert before['blocker'] is None and after['blocker'] == 'PACKAGE_QUALITY'
assert all(row['proposal'] != target for row in current_balance['results'])

control = current['C-open-discovery-admission']
assert control == previous['C-open-discovery-admission']
assert control['full_evaluations'] == 1 and control['qualifications'] == [True]
assert current['C-conventional-1QB']['trade_week'] == {'active': 12, 'partner': 8}
assert current['C-WIN NOW']['trade_week']['partner'] < 0
assert Decimal(317) / 858 < Decimal('.5')
assert 'COUNTERPARTY_SEVERE_MARKET_LOSS' in current['D-WIN NOW']['plausibility']['reason_codes']

receipt = dict(
    source=source, matched=True, fixtures_only=True, cases=len(current), arithmetic=arithmetic,
    original_week12=original['trade_week'], original_partner_mean=round(average, 2),
    original_discovery=rejection, qualifying_control=control,
    zero_gap_balance=dict(before=before, after=after),
    original_sha256={str(path.relative_to(BASE)): digest(path) for path in inputs},
)
write_json(BASE / 'matched-phase2-verified.json', receipt)
print(json.dumps(receipt, indent=2))
