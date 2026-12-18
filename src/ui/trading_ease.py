"""Present a trading-ease score and observed league trades on their own terms."""
from html import escape

from src.core.valuation.trading_ease import TRADING_EASE_LIMIT
from src.ui.customer_experience import counted


def trading_ease(value, history):
    history = history or {}
    events = history.get('ownership_timeline', history.get('events', ())) or ()
    trades = {
        parent for row in events
        if row.get('event_type') in {'trade', 'pick_transfer'}
        and str(row.get('event_status') or '').casefold() in {'complete', 'completed'}
        and (parent := str(row.get('parent_id') or '')).startswith('TRADE-')
    }
    rating = TRADING_EASE_LIMIT if value is None else f'{value:g}/100'
    activity = (f'{counted(len(trades), "completed trade")} involving this asset in saved league history.'
                if trades else 'No completed trade for this asset appears in saved league history. Some records may be missing.')
    return f'<p data-trading-ease><b>Ease of trading:</b> {escape(rating)}</p><p>{escape(activity)}</p>'
