"""Shared Sleeper evidence for a confirmed closed trade window."""

DEADLINE_PASSED = 'This league’s trade deadline has passed.'


def trade_deadline_passed(league, week):
    """Recognize a closed window during league play without inferring an open one."""
    settings = league.get('settings') or {}
    deadline = settings.get('trade_deadline')
    completed = settings.get('last_scored_leg')
    return (league.get('status') in {'in_season', 'post_season'}
            and type(deadline) is int and 1 <= deadline <= 18
            and ((type(week) is int and week > deadline)
                 or (type(completed) is int and completed >= deadline)))


def trade_window_reason(league, week):
    if (league.get('settings') or {}).get('disable_trades') == 1:
        return 'Trading is disabled in this league.'
    return DEADLINE_PASSED if trade_deadline_passed(league, week) else None


def planning_window(league, week):
    """Qualify a hypothetical deal without granting clearance to submit it."""
    if reason := trade_window_reason(league, week):
        return "future", f"Future window only. {reason}"
    rules = league.get("settings") or {}
    deadline, review, last = map(rules.get, ("trade_deadline", "trade_review_days", "last_scored_leg"))
    if (league.get("status") == "in_season" and league.get("sport") == "nfl"
            and type(week) is int and type(deadline) is int and 1 <= week <= deadline <= 18
            and type(last) is int and 0 <= last < week and type(review) is int and 0 <= review <= 14
            and rules.get("disable_trades") == 0):
        return "open", "Trade window open now. Check processing and player locks in Sleeper."
    return "unknown", "Trade timing unconfirmed. Check the deadline and processing rules in Sleeper."
