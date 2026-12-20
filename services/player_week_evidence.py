"""Read compatible Sleeper player-week scoring and participation independently."""

from src.core.player_value_projection.sleeper_actuals import score_number
from src.core.projection_intelligence.service import projection_row_compatible


PROJECTION_GAPS = {
    'missing': 'No projection for this player is prepared for this week.',
    'NO_PLAYER_RECORD': 'Sleeper did not supply a projection for this player and week.',
    'conflict': 'This projection does not match the selected player, week, season or league scoring.',
    'NO_SCORING_STATISTICS': 'In Sleeper, a player-week record exists, but contains no usable scoring statistics.',
    'MISSING_FIRST_DOWNS': 'Your league scores first downs, but Sleeper did not project them for this player.',
    'UNSUPPORTED_SCORING': 'Sleeper supplied no usable stats that score for this player in your league.',
    'no_points': 'No supported Sleeper projection is available for this player in the selected week. This is missing evidence, not a zero projection.',
}

_ABSENCE = {
    'out': 'Out', 'ir': 'Injured reserve', 'pup': 'Physically unable to perform',
    'suspended': 'Suspended', 'inactive': 'Inactive', 'retired': 'Retired',
}


def player_projection(snapshot, player_id):
    row = ((snapshot or {}).get('players') or {}).get(player_id)
    if not row:
        return None, {}, 'missing'
    if (not projection_row_compatible(snapshot, player_id, row)
            or row.get('provider') not in (None, 'Sleeper')
            or row.get('provider_id') not in (None, 'sleeper_projections')
            or (row.get('league_id') is not None and str(row['league_id']) != str(snapshot.get('league_id')))):
        return None, {}, 'conflict'
    missing = row.get('missing_projection_reason')
    if missing in {'NO_PLAYER_RECORD', 'NO_SCORING_STATISTICS', 'UNSUPPORTED_SCORING', 'MISSING_FIRST_DOWNS'}:
        return None, row, missing
    value = score_number(row.get('canonical_projection'))
    return value, row, 'no_points' if value is None else None


def known_byes(profile, week):
    """Read exact player identities from an already admitted team profile."""
    for team in (profile.get('teams') or {}).values():
        weekly = team.get('weekly') or {}
        yield from (weekly.get(week) or weekly.get(str(week)) or {}).get('known_bye_player_ids', ())


def current_availability_week(data, week):
    completed = ((data.get('league') or {}).get('settings') or {}).get('last_scored_leg')
    return week == data.get('week') and (type(completed) is not int or week > completed)


def participation(row, week, *, on_bye=False, current=False):
    """Return an availability category, short label and explanation.

    Future leaves can repeat the current NFL status. That status is evidence
    for the current week only. A bye comes from the admitted target-week schedule.
    """
    if on_bye:
        return 'bye', 'On bye', f'NFL bye in Week {week}; excluded from the playable lineup.'
    status = str(row.get('availability') or '').casefold()
    if current and status in _ABSENCE:
        return 'absent', _ABSENCE[status], f'Listed {status.upper()} at preparation; excluded from current-week playable lineup cover.'
    if current and row.get('nfl_team_state') == 'unassigned':
        return None, None, 'No current NFL team is recorded. This does not establish future signing or playing time.'
    return None, None, None
