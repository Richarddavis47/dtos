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
