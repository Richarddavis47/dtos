"""Read the manager's nearest playoff week from accepted league publications."""

from services.matchup_season import _postseason, _prepared_schedule, season_week_view
from src.core.history_context.playoffs import admitted_bracket_row, playoff_facts, published_qualifiers, roster_identity
from src.core.intelligence.league_clock import saved_week
from src.core.intelligence.lineup_review import lineup_format
from src.core.intelligence.season_calendar import ACTIVE_LEAGUE_STATES
from src.core.player_value_projection.sleeper_actuals import scoring_identity


def _lost_advancement_match(rows, roster_id, rounds, completed):
    """A placement-game loss or a result from an unfinished round is insufficient."""
    advancing = set()
    for row in rows:
        for field in ('t1', 't2'):
            dependency = row.get(field + '_from') or row.get(field)
            if isinstance(dependency, dict) and len(dependency) == 1:
                if parent := roster_identity(dependency.get('w')):
                    advancing.add(parent)
    for row in rows:
        ordinal = row.get('r')
        if (type(ordinal) is int and 1 <= ordinal <= len(rounds)
                and completed >= max(rounds[ordinal - 1])
                and (row.get('p') == 1 or (row.get('p') is None and roster_identity(row.get('m')) in advancing))):
            admitted = admitted_bracket_row(row)
            if admitted['l'] == roster_id and admitted['w'] is not None:
                return True
    return False


def _bracket_status(prepared, calendar, week, roster_id, teams):
    settings = calendar['source_fields']
    completed = settings['last_scored_leg']
    if completed < settings['playoff_week_start'] - 1:
        return 'pending', None
    rows = (prepared.get('brackets') or {}).get('winners_bracket') or []
    facts = playoff_facts(rows)
    if any('conflict' in reason or 'malformed' in reason for reason in facts['reason_codes']):
        return 'unconfirmed', None
    qualifiers = published_qualifiers(facts, settings['playoff_teams'], teams.keys())
    if qualifiers and (roster_id not in qualifiers or _lost_advancement_match(
            rows, roster_id, calendar['playoff_rounds'], completed)):
        return 'eliminated', None
    postseason = _postseason(prepared, calendar, week, completed)
    championship = [pair for pair, label in postseason['pairs'].items()
                    if label == 'Championship bracket' and roster_id in pair and pair <= teams.keys()]
    if len(championship) == 1 and roster_id not in postseason['byes']:
        return 'confirmed', teams[next(iter(championship[0] - {roster_id}))]
    if not championship and roster_id in postseason['byes'] and roster_id in qualifiers:
        return 'bye', None
    return ('pending' if roster_id in qualifiers else 'unconfirmed'), None


def playoff_week(data, roster_id):
    league = data.get('league') or {}
    current = data.get('week')
    if league.get('status') not in ACTIVE_LEAGUE_STATES or type(current) is not int or saved_week(data):
        return None
    calendar, prepared = _prepared_schedule(data, current)
    if calendar.get('current_week') != current:
        return None
    weeks = [week for group in calendar.get('playoff_rounds') or [] for week in group
             if current <= week <= current + 1 and week > calendar['source_fields']['last_scored_leg']]
    if not weeks:
        return None
    teams = {int(team['roster_id']): team.get('team_name') or f"Franchise {team['roster_id']}"
             for team in data.get('teams') or [] if roster_identity(team.get('roster_id')) is not None}
    if roster_id not in teams:
        return None
    scoring = data.get('scoring_settings') or league.get('scoring_settings') or {}
    if prepared.get('scoring_fingerprint') != scoring_identity(scoring):
        prepared = {}
    week = min(weeks)
    state, opponent_id = _bracket_status(prepared, calendar, week, roster_id, {rid: rid for rid in teams})
    opponent = teams.get(opponent_id)
    format_ = lineup_format(league)
    result = dict(week=week, state=state, opponent=opponent, href=f'/matchups?week={week}',
                  evidence=bool(prepared), lineup_format=format_)
    if state == 'confirmed':
        result['opponent_roster_id'] = opponent_id
    if week == current and state not in {'bye', 'eliminated'} and format_ == 'manual':
        result['checklist_href'] = f'/teams/{roster_id}/playoff-lineup'
    return result


def playoff_readiness(data, roster_id, reader, *, now=None):
    result = playoff_week(data, roster_id)
    if result is None:
        return None
    week, state = result['week'], result['state']
    if state in {'bye', 'eliminated'}:
        return result
    # Pin the same submitted slots, projections and clock for both the
    # readiness details and the lead. A single fallback cannot describe
    # the other questionable starters who lack a verified backup.
    include = bool(result.get('checklist_href') and result['evidence'] and state != 'unconfirmed')
    view = season_week_view(data, week, reader, lineup_only_roster_id=roster_id,
                            home_checklist=include, now=now)
    submitted = (view['submitted'] or {}) if result['evidence'] else {}
    absence = submitted.get('absence')
    if absence and absence['actionable'] and state != 'confirmed':
        # The roster can be checked without promising this is a playoff entry.
        if state == 'unconfirmed':
            absence = {**absence, 'actionable': False,
                       'reason': 'A submitted starter is listed out. Confirm your bracket before making a playoff lineup change.',
                       'changes': []}
    fallback = submitted.get('fallback') or {}
    watch = next((player for player in submitted.get('lineup') or ()
                  if player['player_id'] == fallback.get('starter_id')), None)
    return {**result, **view, 'absence': absence, 'submitted_starters': submitted.get('lineup') or [],
            'conditional_watch': watch if result.get('checklist_href') and state != 'unconfirmed' else None}


def playoff_lineup(data, roster_id, reader, *, now=None):
    result = playoff_week(data, roster_id)
    if not result or not result.get('checklist_href'):
        return result
    if not result['evidence'] or result['state'] == 'unconfirmed':
        return result | {'checklist': {'reason': 'DTOS could not confirm your playoff bracket or its submitted lineup evidence.'}}
    week = result['week']
    view = season_week_view(data, week, reader, lineup_only_roster_id=roster_id, playoff_checklist=True, now=now)
    submitted = view['submitted'] or {}
    return result | {'checklist': submitted.get('checklist') or {'reason':
                         'Sleeper has not published a verified submitted lineup for your team this week.'},
                     'submitted_starters': submitted.get('lineup') or []}
