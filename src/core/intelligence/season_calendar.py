"""League-season calendar from retained Sleeper settings, not team defaults."""
import hashlib
import json

METHOD = 'sleeper-nfl-calendar-v1'
# Sleeper uses post_season while its fantasy playoff games are still open.
ACTIVE_LEAGUE_STATES = frozenset({'in_season', 'post_season'})


def completed_regular_week(league: dict) -> int | None:
    """Sleeper's latest scored leg can advance beyond its regular standings."""
    settings = league.get('settings') or {}
    scored, playoffs = settings.get('last_scored_leg'), settings.get('playoff_teams')
    if type(scored) is not int or not 0 <= scored <= 18:
        return None
    first = settings.get('playoff_week_start')
    no_playoffs = type(playoffs) is int and playoffs == 0
    if type(first) is int and 2 <= first <= 18 and not no_playoffs:
        return min(scored, first - 1)
    if league.get('status') in {'post_season', 'complete'} and not no_playoffs:
        return None
    return scored


def selected_league_week(league: dict, nfl_state: dict | None) -> int:
    """Select within the league season, retaining both source clocks unchanged."""
    settings = league.get('settings') or {}
    try:
        league_season = int(league['season'])
        global_season = int((nfl_state or {}).get('season'))
        global_week = int((nfl_state or {}).get('week'))
        league_week = int(settings.get('leg'))
    except (KeyError, TypeError, ValueError):
        raise ValueError('Sleeper league/NFL season-week identity is incomplete.') from None
    season_type = str((nfl_state or {}).get('season_type') or '').casefold()
    selected = global_week if global_season == league_season and season_type in {'regular', 'post'} else league_week
    if not 1 <= selected <= 18:
        raise ValueError('Sleeper selected league week is outside the supported NFL calendar.')
    return selected


def season_calendar(league: dict, *, nfl_state: dict | None = None) -> dict:
    settings = league.get('settings') or {}
    fields = ('leg', 'last_scored_leg', 'start_week', 'playoff_week_start',
              'playoff_teams', 'playoff_round_type', 'playoff_type')
    source = {key: settings.get(key) for key in fields}
    identity = {'league_id': str(league.get('league_id') or ''), 'season': league.get('season'),
                'sport': league.get('sport'), 'status': league.get('status'), 'settings': source, 'method': METHOD}
    current = source['leg']
    if nfl_state is not None:
        # Only projection horizons use the acquisition's NFL clock. Historical
        # completion and standings keep the original league settings contract.
        identity['nfl_clock'] = {key: nfl_state.get(key) for key in ('season', 'week', 'season_type')}
        try:
            selected = selected_league_week(league, nfl_state)
            # A completed league leg can lag the NFL clock by one at rollover.
            # An unfinished, missing or multi-week gap is not that evidence.
            rollover = (league.get('status') in ACTIVE_LEAGUE_STATES
                        and type(source['leg']) is int
                        and type(source['last_scored_leg']) is int
                        and source['last_scored_leg'] == source['leg']
                        and selected == source['leg'] + 1)
            current = selected if selected == source['leg'] or rollover else None
        except ValueError:
            current = None
    reference = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    result = {'league_id': identity['league_id'], 'season': identity['season'], 'reference': reference,
              'source': 'Sleeper league settings and NFL state' if nfl_state is not None else 'Sleeper league settings',
              'source_fields': source, 'nfl_clock': identity.get('nfl_clock'), 'methodology': METHOD,
              'availability': 'unavailable', 'regular_season_weeks': None, 'playoff_rounds': None,
              'current_week': current, 'reason': 'UNSUPPORTED_OR_INCOMPLETE_CALENDAR',
              'locked_bye_roster_ids': [], 'playoff_opponent': None}
    if league.get('sport') != 'nfl' or not identity['league_id']:
        return result
    if type(source['playoff_teams']) is int and source['playoff_teams'] == 0:
        start, done = source['start_week'], source['last_scored_leg']
        if (all(type(w) is int for w in (start, current, done)) and 1 <= start <= current <= 18
                and (0 <= done < current or league.get('status') == 'complete' and done == current)):
            end = current if league.get('status') == 'complete' else 18
            result.update(availability='supported', reason=None, regular_season_weeks=list(range(start, end + 1)),
                          remaining_regular_season_weeks=list(range(max(current, done + 1), end + 1)),
                          playoff_rounds=[], first_round_bye_slots=0, round_membership={})
        return result
    if any(type(source[key]) is not int for key in fields):
        return result
    if type(current) is not int:
        return result
    start, completed = source['start_week'], source['last_scored_leg']
    first, teams, kind = source['playoff_week_start'], source['playoff_teams'], source['playoff_round_type']
    # Completed Sleeper seasons retain leg == last_scored_leg. This does not
    # authorize an in-season current week to be treated as final.
    completed_season = league.get('status') == 'complete' and completed == current
    if (not 1 <= start <= current <= 18 or not 0 <= completed <= 18 or (completed >= current and not completed_season)
            or not start < first <= 18 or teams not in (4, 6, 8)
            or kind not in (0, 1, 2) or source['playoff_type'] != 0):
        return result
    # Public Sleeper web mapping: 0 single-week, 1 two-week final, 2 all two-week.
    # Standard supported winner brackets: 4 teams -> 2 rounds, 6/8 -> 3 rounds.
    count = 2 if teams == 4 else 3
    rounds, week = [], first
    for ordinal in range(count):
        length = 2 if kind == 2 or (kind == 1 and ordinal == count - 1) else 1
        rounds.append(list(range(week, week + length)))
        week += length
    if week - 1 > 18:
        return result
    result.update(availability='supported', reason=None, regular_season_weeks=list(range(start, first)),
                  remaining_regular_season_weeks=list(range(max(current, completed + 1), first)),
                  playoff_rounds=rounds, first_round_bye_slots=2 if teams == 6 else 0,
                  bye_meaning='structural slots only; no projected team is guaranteed qualification',
                  round_membership={str(w): i + 1 for i, weeks in enumerate(rounds) for w in weeks})
    return result


def matchup_calendar(league: dict, current_week: int, nfl_state: dict | None) -> dict:
    """Resolve a one-week Sleeper rollover without changing league identity.

    The reference continues to identify the exact league settings. The retained
    NFL clock corroborates the selected week; it does not set completed weeks.
    """
    calendar = season_calendar(league)
    if calendar['availability'] == 'supported' or not nfl_state:
        return calendar
    contextual = season_calendar(league, nfl_state=nfl_state)
    if contextual['availability'] == 'supported' and contextual['current_week'] == current_week:
        return {**contextual, 'reference': calendar['reference']}
    return calendar
