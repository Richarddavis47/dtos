"""Verify a direct replacement for a confirmed absence without comparing totals."""

from datetime import datetime, timedelta, timezone

from src.core.intelligence.lineup_review import (
    MAX_REVIEW_AGE, METHOD, manual_substitutions_supported, player_kickoff, timestamp,
)
from src.core.intelligence.season_calendar import ACTIVE_LEAGUE_STATES
from src.core.projection_intelligence.service import player_availability
from src.core.trade_intelligence.lineup import _eligible, eligible_positions


def submitted_lineup_matches(side, owned):
    lineup = side.get('lineup') or []
    submitted = [p['player_id'] for p in lineup if p['player_id'] != '0']
    return (bool(lineup) and len(lineup) == side.get('expected_slots')
            and len(set(submitted)) == len(submitted)
            and set(submitted) == {pid for pid, p in owned.items() if p.get('roster_slot') == 'Starter'}
            and all(owned.get(p['player_id'], {}).get('starter_index') in (None, i)
                    for i, p in enumerate(lineup))
            and all(p['projection_gap'] not in {'conflict', 'duplicate'} for p in lineup))


def review_absence(data, side, snapshot, strength, *, week, observed_at, retained_projection, now=None,
                   all_issues=False):
    """Use the submitted lineup; keep each untouched starter and slot fixed."""
    now = now or datetime.now(timezone.utc)
    lineup = side.get('lineup') or []
    absences = [(i, p) for i, p in enumerate(lineup) if p['participation_gap'] == 'absent']
    if not absences or week != data.get('week'):
        return [] if all_issues else None
    league = data.get('league') or {}
    catalog = data.get('players') or {}
    forecasts = (snapshot or {}).get('players') or {}
    schedule = (strength or {}).get('lineup_review_schedule') or {}
    team = next((t for t in data.get('teams') or () if t['roster_id'] == side['roster_id']), {})
    owned = {str(p['id']): p for p in team.get('players') or ()}
    submitted = [p['player_id'] for p in lineup if p['player_id'] != '0']
    check_times = (timestamp(observed_at), timestamp((snapshot or {}).get('generated_at')))
    schedule_verified = (schedule.get('method') == METHOD and schedule.get('season') == (snapshot or {}).get('season'))
    valid_lineup = submitted_lineup_matches(side, owned)
    fresh = not retained_projection and all(
        at is not None and timedelta(0) <= now - at <= MAX_REVIEW_AGE for at in check_times
    )

    def kickoff(player):
        pid = player['player_id']
        return player_kickoff(data, schedule, week, pid, forecasts.get(pid) or {}, owned.get(pid) or {}) if schedule_verified else None

    def eligible_backup(player, slot):
        pid = player['player_id']
        return (owned.get(pid, {}).get('roster_slot') == 'Bench' and pid not in submitted
                and player['identity_available'] and player['status'] == 'active'
                and not player['participation_gap'] and player['projection'] is not None
                and player_availability(catalog.get(pid) or {}, None) == 'active'
                and all(any(_eligible(pos, slot) for pos in eligible_positions(row))
                        for row in (catalog.get(pid) or {}, forecasts.get(pid) or {})))

    context, issues = None, []
    assigned = set()
    first = None
    if all_issues:
        absences.sort(key=lambda indexed: kickoff(indexed[1]) or datetime.max.replace(tzinfo=timezone.utc))
    for index, starter in absences:
        slot = starter['slot']
        shown_slot = 'Superflex' if slot in {'SUPER_FLEX', 'SUPERFLEX'} else slot
        subject = (f"{starter['name']} at {shown_slot} is listed {starter['participation_label']}."
                   if starter['identity_available'] else f"The submitted {shown_slot} starter is listed {starter['participation_label']}.")
        start = kickoff(starter)
        result = dict(week=week, state='absence_context', actionable=False, gain=None, changes=[])
        if all_issues:
            result.update(index=index, starter=starter, lock_state='unknown',
                          slot_lock_at=start.isoformat() if start is not None else None)
        if starter['actual'] not in (None, 0) or (start is not None and start <= now):
            if all_issues:
                result['lock_state'] = 'locked'
            explanation = 'This slot is already locked under the recorded game timing. Review the submitted lineup in Matchups.'
            if league.get('sport') != 'nfl' or not manual_substitutions_supported(league):
                explanation = 'The starter’s game has begun or has recorded points. Lineup change rules are unconfirmed.'
        elif league.get('sport') != 'nfl' or league.get('status') not in ACTIVE_LEAGUE_STATES or not manual_substitutions_supported(league):
            explanation = 'Manual lineup changes cannot be verified for these league rules.'
        elif not fresh or not valid_lineup:
            explanation = 'Recheck the league before moving players. Current lineup or projection evidence could not be verified.'
        elif start is None or not starter['identity_available']:
            explanation = 'The starter’s identity or game lock could not be verified.'
        elif all_issues and player_availability(catalog.get(starter['player_id']) or {}, None) != starter['status']:
            explanation = 'The submitted starter’s prepared status and roster status disagree.'
        else:
            if all_issues:
                result['lock_state'] = 'open'
            candidates = []
            unknown_timing = False
            for backup in side.get('bench') or ():
                if backup['player_id'] in assigned or not eligible_backup(backup, slot) or backup['actual'] not in (None, 0):
                    continue
                when = kickoff(backup)
                if when is None:
                    unknown_timing = True
                elif when > now:
                    candidates.append((backup, when))
            if candidates:
                backup, when = min(candidates, key=lambda item: (-item[0]['projection'], item[1], item[0]['player_id']))
                deadline = min(start, when)
                action = result | dict(
                    state='absence_action', actionable=True,
                    reason=f"{subject} {backup['name']} can fill that slot before the first affected kickoff.",
                    changes=[{'slot': shown_slot, 'in': backup, 'out': starter}],
                    observed_at=observed_at, projection_observed_at=snapshot['generated_at'],
                    verified_at=now.isoformat(), kickoff_deadline=deadline.isoformat(),
                    valid_until=min(deadline, *(at + MAX_REVIEW_AGE for at in check_times)).isoformat(),
                )
                if not all_issues:
                    if first is None or deadline < timestamp(first['kickoff_deadline']):
                        first = action
                    continue
                issues.append(action)
                assigned.add(backup['player_id'])
                continue
            explanation = ('A candidate’s kickoff could not be verified.' if unknown_timing else
                           'No unlocked bench replacement with verified eligibility and a usable projection was found.')
        issue = result | {'reason': f'{subject} {explanation}'}
        issues.append(issue)
        if context is None:
            context = issue
    return issues if all_issues else first or context
