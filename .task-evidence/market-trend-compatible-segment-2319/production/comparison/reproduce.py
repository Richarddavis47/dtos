from src.core.market_trends import MarketTrendService
from src.core.market_trends.compatibility import comparison_reasons
from tests.test_market_trends_step7 import _Reader, _row

older = [
    {**_row('legacy-2022', '2022-09-01T12:00:00Z', 10089), 'comparison_semantics': None,
     'providers': ('DynastyProcess',), 'model_version': 'legacy-2022'},
    {**_row('legacy-2023', '2023-09-01T12:00:00Z', 9948), 'comparison_semantics': None,
     'providers': ('DynastyProcess',), 'model_version': 'legacy-2023'},
]
recent = [
    {**_row('allen-october', '2026-10-20T12:00:00Z', 942), 'providers': ('FantasyCalc',), 'raw':11013},
    {**_row('allen-december', '2026-12-09T12:00:00Z', 881), 'providers': ('FantasyCalc',), 'raw':9990},
]
for row in recent:
    row['comparison_semantics'].update(format_key='12-team-superflex-ppr', value_scale='0-1000')
    row['normalization_version'] = '1.1'
    row['asset_id'] = 'player:4984'
for row in older:
    row['asset_id'] = 'player:4984'
for records in (recent, older + recent):
    t = MarketTrendService(_Reader(records)).trend_for_asset('player:4984', 881, evidence={'observations': records})
    print('records', [r['raw'] if 'raw' in r else r['value'] for r in records],
          'change', t['magnitude'], 'dates', t['comparison_start_at'], t['comparison_end_at'],
          'reasons', t['comparison_reasons'])
assert not comparison_reasons(recent)
