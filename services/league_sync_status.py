"""Read active-league status without acquiring or refreshing a runtime."""
from src.core.sync_status import league_update
from src.platform.account_context import current_account
from src.platform.league_context import current_league_context


def settings_status(manager, default_league_id, historical_store):
    account = current_account()
    member = account.membership if account else None
    active = current_league_context()
    league_id = str(member.league_id) if member else str(active.league_id if active else default_league_id) if not account else ""
    league_name = (member.league_name or "Selected league") if member else "Selected league"
    runtime = manager.resident(league_id)
    state = runtime.state if runtime and runtime.status not in {"evicting", "closed"} else {}
    update = league_update(state, league_id, league_name=league_name, runtime=runtime)
    if not update.has_data:
        return {}, update, None

    data = state["data"]
    context = runtime.canonical_context
    market = context.market if context else runtime.market_context
    store = getattr(context, "historical_store", historical_store)
    prices = market.preparation_status(data, state, store, league_id) if hasattr(market, "preparation_status") else None
    return data, update, prices
