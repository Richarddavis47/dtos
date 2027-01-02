"""Read the current playoff lineup from a single prepared matchup and projection."""

from datetime import datetime, timedelta, timezone

from src.core.intelligence.lineup_absence import review_absence, submitted_lineup_matches
from src.core.intelligence.lineup_fallback import UNCERTAIN, read_fallback
from src.core.intelligence.lineup_review import (
    MAX_REVIEW_AGE, METHOD, manual_substitutions_supported, player_kickoff, review_lineup, timestamp,
)
from src.core.projection_intelligence.service import player_availability


def checklist(data, side, snapshot, strength, *, week, observed_at, retained_projection, now):
    """Classify submitted slots without running lineup selection or a sync."""
    now = now or datetime.now(timezone.utc)
    result = dict(actions=[], unresolved=[], locked=[], fallback=None, ready=False,
                  observed_at=observed_at, verified_at=now.isoformat())
    league = data.get('league') or {}
    roster = next((team.get('players') or () for team in data.get('teams') or ()
                   if team['roster_id'] == side['roster_id']), ())
    owned = {str(player['id']): player for player in roster}
    observed = (timestamp(observed_at), timestamp((snapshot or {}).get('generated_at')))
    schedule = (strength or {}).get('lineup_review_schedule') or {}
    if not submitted_lineup_matches(side, owned):
        return result | {'reason': 'The latest submitted slots do not match a complete, verified Sleeper lineup.'}
    if not snapshot:
        return result | {'reason': side.get('projection_reason') or 'Current player-week evidence is missing.'}
    if retained_projection or any(at is None or not timedelta(0) <= now - at < MAX_REVIEW_AGE for at in observed):
        return result | {'reason': 'The submitted lineup or player-week check needs a fresh league update.'}
    if league.get('sport') != 'nfl' or not manual_substitutions_supported(league):
        return result | {'reason': 'DTOS could not verify this league’s manual lineup lock rules.'}
    if schedule.get('method') != METHOD or schedule.get('season') != snapshot.get('season'):
        return result | {'reason': 'Verified game times are missing for this week.'}

    scope = dict(week=week, observed_at=observed_at, retained_projection=retained_projection, now=now)
    absences = {row['index']: row for row in review_absence(data, side, snapshot, strength, **scope, all_issues=True)}
    fallback = read_fallback(data, side, snapshot, strength, **scope)
    fill = review_lineup(data, side, snapshot, strength, **scope) if side.get('empty_slots') else {}
    # A best-lineup proposal can cover multiple empty slots. Keep all its moves together.
    if fill.get('actionable') and any(
            player_availability((data.get('players') or {}).get(change['in']['player_id']) or {}, None) != 'active'
            for change in fill['changes']):
        fill = {}
    empty_plan = fill if fill.get('actionable') else None
    if empty_plan:
        result['actions'].append(empty_plan | {'subject': 'Empty submitted slots'})

    expiry = min(at + MAX_REVIEW_AGE for at in observed)
    moved_backups = {move['in']['player_id'] for issue in absences.values() for move in issue['changes']}
    conditional = fallback if fallback and fallback.get('moves') else None
    if conditional and (empty_plan or moved_backups.intersection(conditional['involved_player_ids'])):
        conditional = None
    rows, catalog = snapshot.get('players') or {}, data.get('players') or {}
    for index, starter in enumerate(side['lineup']):
        pid, slot = starter['player_id'], starter['slot']
        slot = 'Superflex' if slot in {'SUPER_FLEX', 'SUPERFLEX', 'SF'} else slot
        subject = f'{slot} · {starter["name"]}'
        kickoff = player_kickoff(data, schedule, week, pid, rows.get(pid) or {}, owned.get(pid) or {})
        status = starter['status']
        if starter['actual'] not in (None, 0) or (kickoff is not None and kickoff <= now):
            if starter['participation_gap'] or status in UNCERTAIN:
                result['locked'].append({'subject': subject, 'reason': starter['participation_label'] or status.title()})
            continue
        if pid == '0':
            if not empty_plan:
                result['unresolved'].append({'subject': subject, 'reason':
                    'Sleeper shows an empty slot. DTOS could not verify a legal move before lock.'})
            continue
        if issue := absences.get(index):
            issue = issue | {'subject': subject}
            if issue['lock_state'] == 'open':
                result['actions'].append(issue | {'kickoff_deadline': issue.get('kickoff_deadline') or issue['slot_lock_at'],
                                                  'valid_until': issue.get('valid_until') or min(kickoff, expiry).isoformat(),
                                                  'verified_at': now.isoformat()})
            else:
                result['unresolved'].append(issue)
            continue
        reason = None
        if not starter['identity_available']:
            reason = 'Sleeper player identity could not be verified.'
        elif starter['participation_gap']:
            reason = starter['participation_note']
            if kickoff is None:
                reason += ' DTOS could not verify this slot’s lock.'
        elif kickoff is None:
            reason = 'Kickoff and slot lock could not be verified.'
        elif status != player_availability(catalog.get(pid) or {}, None):
            reason = 'Current availability could not be confirmed from the prepared lineup and roster.'
        elif status in UNCERTAIN:
            if conditional and conditional['starter_id'] == pid:
                continue
            reason = ((fallback or {}).get('reason') or
                      f'{status.title()} in the latest roster check. No compatible backup plan is verified for this slot.')
        elif status != 'active':
            reason = 'Current availability could not be verified.'
        elif starter['projection'] is None:
            reason = starter.get('availability_reason') or 'Sleeper’s projection for this slot is missing.'
        if reason:
            issue = {'subject': subject, 'reason': reason, 'player_id': pid}
            if (status in UNCERTAIN and starter['identity_available'] and not starter['participation_gap']
                    and status == player_availability(catalog.get(pid) or {}, None)):
                issue['watch'] = status.title()
                if kickoff:
                    issue['slot_lock_at'] = kickoff.isoformat()
            result['unresolved'].append(issue)
        if kickoff is not None:
            expiry = min(expiry, kickoff)
    result['actions'].sort(key=lambda action: timestamp(action['kickoff_deadline']))
    result['fallback'] = conditional
    result['ready'] = not any(result[key] for key in ('actions', 'unresolved', 'locked', 'fallback'))
    result['valid_until'] = expiry.isoformat()
    return result


def open_watch(data, side, snapshot, strength, week, *, now=None):
    """Risk can outlive advice. Never return a substitute or infer an open slot.

    This is called only on a current manual submitted side. A missing kickoff
    warrants verification, never permission to move a player.
    """
    from src.core.intelligence.lineup_review import player_game
    from src.core.intelligence.season_calendar import ACTIVE_LEAGUE_STATES

    league = data.get('league') or {}
    completed = (league.get('settings') or {}).get('last_scored_leg')
    if (week != data.get('week') or league.get('status') not in ACTIVE_LEAGUE_STATES
            or type(completed) is int and completed >= week):
        return None
    now = now or datetime.now(timezone.utc)
    schedule = (strength or {}).get('lineup_review_schedule') or {}
    if schedule.get('method') != METHOD or schedule.get('season') != (snapshot or {}).get('season'):
        schedule = {}
    known = (snapshot or {}).get('players') or {}
    names, deadlines = [], []
    for player in side['lineup']:
        if player.get('actual') not in (None, 0):
            continue
        pid = player['player_id']
        catalog = (data.get('players') or {}).get(pid) or {}
        status = player_availability(catalog, None)
        if not (player.get('participation_gap') in ('absent', 'bye')
                or player.get('status') in UNCERTAIN or status in UNCERTAIN
                or status in {'out', 'ir', 'suspended', 'pup', 'inactive'}):
            continue
        game, _ = player_game(data, schedule, week, pid, known.get(pid) or {}, catalog)
        when = timestamp(game.get('kickoff'))
        if (when and when <= now) or game.get('status') in {'final', 'completed', 'in_progress', 'live'}:
            continue
        names.append(player['name'] if player.get('identity_available') else player['slot'])
        if when:
            deadlines.append(when)
    if not names:
        return None
    last = max(deadlines).isoformat() if len(deadlines) == len(names) else None
    return dict(title='Lineup advice needs a recheck', recheck=True, watch_until=last,
                reason=f'Week {week} · Check ' + ', '.join(names) + '. Verify availability and locks in Sleeper.',
                verified_at=now.isoformat(), action='Review lineup', href=f'/teams/{side["roster_id"]}#team-lineup')
