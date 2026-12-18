"""Present only price comparisons already admitted by the Market trend service."""

from html import escape
from math import isfinite

from src.core.market_trends.models import has_comparable_movement
from src.ui.customer_experience import readable_time


def price_comparison_period(trend):
    start, end = (trend.get(key) for key in ('comparison_start_value', 'comparison_end_value'))
    start_at, end_at = (escape(readable_time(trend[key])) for key in ('comparison_start_at', 'comparison_end_at'))
    if all(type(value) in (int, float) and isfinite(value) for value in (start, end)):
        return f'{start:,.2f} on {start_at} to {end:,.2f} on {end_at}'
    return f'{start_at} to {end_at}'


def price_movement(trend, asset_id):
    if not has_comparable_movement(trend, asset_id):
        return ''
    change = trend['magnitude']
    label = 'Saved price change' if trend.get('comparison_scope') == 'history_only' else 'Price change'
    if change == 0:
        label = 'Price unchanged'
    return f'<b>{label} · {change:+,.2f} Market points</b><br><small>{price_comparison_period(trend)}</small>'
