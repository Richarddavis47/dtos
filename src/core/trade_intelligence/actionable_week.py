"""Sleeper's acceptance window and package-local lineup timing.

The published weekly optima do not simulate a split trade midweek. Only use them
for the opening week when both assignments respect the relevant player locks.
"""
from collections import Counter
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from src.core.intelligence.lineup_review import (
    MAX_REVIEW_AGE, METHOD, manual_substitutions_supported, player_kickoff, timestamp,
)
from src.core.intelligence.season_calendar import season_calendar
from src.core.intelligence.trade_window import trade_window_reason, DEADLINE_PASSED
from src.core.trade_intelligence.lineup import BENCH_SLOTS
from src.core.projection_intelligence.service import projection_row_compatible


def _processing_time(now, review_days):
    if review_days == 0:
        return now
    try:
        pacific = ZoneInfo('America/Los_Angeles')
    except ZoneInfoNotFoundError:
        return None
    review_ends = (now + timedelta(days=review_days)).astimezone(pacific)
    return datetime.combine(review_ends.date() + timedelta(days=1), time.min, pacific)


def _unchanged_locked_slots(starters, before, after, locks, slots):
    fixed = Counter((pid, slot) for pid, slot in zip(starters, slots) if locks.get(pid) is True)
    return all(
        Counter((e['asset_id'], e['slot']) for e in (phase or {}).get('optimal', {}).get('entries', ())
                if locks.get(e['asset_id']) is True) == fixed
        for phase in (before, after)
    )


def resolve_weeks(data, proposal, profile, weekly, service, *, now):
    from services.matchup_season import trade_timing_evidence

    league = data.get('league') or {}
    settings = league.get('settings') or {}
    current = data.get('week')
    anchor = current if type(current) is int and 1 <= current <= 18 else None
    result = {'source_week': anchor, 'sides': {}}
    if (not anchor or league.get('sport') != 'nfl'
            or not (data.get('season_matchups') or any(k in settings for k in
                      ('trade_deadline', 'trade_review_days', 'disable_trades')))):
        return result
    assets = {a.asset_id.removeprefix('player:') for a in (*proposal.assets_sent, *proposal.assets_received)
              if a.kind == 'player'}
    calendar = (profile or {}).get('calendar') or season_calendar(league, nfl_state=data.get('nfl_state'))
    later = sorted({w for w in (calendar.get('regular_season_weeks') or [])
                    + [w for group in calendar.get('playoff_rounds') or [] for w in group] if w > current})
    deadline, review, completed = (settings.get(k) for k in ('trade_deadline', 'trade_review_days', 'last_scored_leg'))
    closed = trade_window_reason(league, current)
    basic = (league.get('sport') == 'nfl' and league.get('status') == 'in_season'
             and settings.get('disable_trades') == 0 and type(deadline) is int
             and 1 <= deadline <= 18 and type(completed) is int)
    clears = _processing_time(now, review) if type(review) is int and 0 <= review <= 14 else None
    schedule = (profile or {}).get('lineup_review_schedule') or {}
    snapshot = service.snapshot() or {}
    schedule_ok = schedule.get('method') == METHOD and schedule.get('season') == snapshot.get('season') and bool(schedule.get('games'))
    def prepared_week(week, roster_id=None):
        memo = getattr(service, 'timing_evidence', None)
        if memo is None:
            return trade_timing_evidence(data, week, roster_id=roster_id)
        key = (week, roster_id)
        if key not in memo:
            memo[key] = trade_timing_evidence(data, week, roster_id=roster_id)
        return memo[key]

    evidence = prepared_week(current)
    slots = [str(slot).upper() for slot in league.get('roster_positions') or [] if str(slot).upper() not in BENCH_SLOTS]
    rosters = {str(t['roster_id']): t.get('players') or [] for t in data.get('teams') or []}
    teams = {'active': str(proposal.active_roster_id), 'partner': str(proposal.partner_roster_id)}
    owned = {str(p.get('id')): p for rid in teams.values() for p in rosters.get(rid, ())}
    observed = timestamp(evidence.get('observed_at'))
    played = set(evidence.get('played') or ()) if observed and observed <= now else set()
    fresh_submission = observed is not None and timedelta(0) <= now - observed <= MAX_REVIEW_AGE
    deadline_condition = ' if accepted before the trade deadline' if current == deadline else ' if accepted and processed in time'

    def kickoff(week, pid, rows, publication):
        row = rows.get(pid) or {}
        if not schedule_ok or not projection_row_compatible(publication, pid, row):
            return None
        return player_kickoff(data, schedule, week, pid, row, owned.get(pid) or {})

    def future_start(roster_id):
        for week in later:
            if prepared_week(week, roster_id).get('postseason') == 'bye':
                continue
            published = service.week_snapshot(week, generation_snapshot=snapshot) if schedule_ok and assets else None
            dates = [kickoff(week, pid, (published or {}).get('players') or {}, published or {}) for pid in assets]
            if clears is not None and any(date is not None and date <= clears for date in dates):
                continue
            return week
        return None

    for label, rid in teams.items():
        roster_id = int(rid)
        side = {'week': current, 'state': 'unverified',
                'reason': 'Trade processing or lineup locks could not be verified. These lineup effects are conditional.'}
        result['sides'][label] = side
        if closed:
            # A past deadline excludes this week's execution. A later complete
            # comparison can still describe a hypothetical planning period.
            def supported_future(week):
                if (type(completed) is int and week <= completed
                        or prepared_week(week, roster_id).get('postseason') in {'bye', 'eliminated'}
                        or (weekly.get(label, {}).get(week) or {}).get('delta') is None):
                    return False
                observed_week = prepared_week(week)
                seen = timestamp(observed_week.get('observed_at'))
                if seen and seen <= now and assets.intersection(observed_week.get('played') or ()):
                    return False
                publication = service.week_snapshot(week, generation_snapshot=snapshot) if schedule_ok else None
                rows = (publication or {}).get('players') or {}
                dates = [kickoff(week, pid, rows, publication or {}) for pid in assets]
                return not any(date is not None and date <= now for date in dates)

            planned = next((week for week in later if supported_future(week)), None)
            if (closed == DEADLINE_PASSED and planned is not None
                    and league.get('status') != 'complete'
                    and prepared_week(current, roster_id).get('postseason') != 'eliminated'):
                side.update(week=planned, state='future_planning',
                            reason=f'{closed} Week {planned} is a hypothetical lineup comparison for future planning.')
            else:
                side.update(week=None, state='closed', reason=closed)
            continue
        rounds = calendar.get('playoff_rounds')
        if league.get('status') == 'complete' or (rounds and current > rounds[-1][-1]):
            side.update(week=None, state='no_week', reason='The fantasy season is over. Compare this offer for future planning.')
            continue
        if prepared_week(current, roster_id).get('postseason') == 'eliminated':
            side.update(week=None, state='no_week',
                        reason='This team is out of the title race. No championship lineup benefit is counted.')
            continue
        if not assets:
            side.update(state='capital_only', reason='This picks-only offer does not move players or change the lineup.')
            continue
        known_locked = assets & played
        finished = type(completed) is int and completed >= current
        shift = None
        if prepared_week(current, roster_id).get('postseason') == 'bye':
            shift = f'This team has a confirmed Week {current} playoff bye and no matchup that week.'
        elif finished:
            shift = f'Week {current} is complete.'
        elif known_locked:
            played_subject = 'Both traded players have' if len(known_locked) == len(assets) == 2 else (
                'The traded players have' if len(known_locked) == len(assets) > 2 else 'A traded player has')
            shift = (f'{played_subject} already played in Week {current}. '
                     'Sleeper keeps those players and their points with the original teams for that week.')
            if known_locked != assets:
                shift += ' A partial move may still affect this week. A complete split-week comparison could not be verified.'
        elif basic and clears is not None:
            rows = snapshot.get('players') or {}
            dates = {pid: kickoff(current, pid, rows, snapshot) for pid in owned}
            if any(dates.get(pid) is not None and dates[pid] <= clears for pid in assets):
                shift = f'Trade processing would miss a traded player’s Week {current} kickoff under the recorded rules.'
            elif all(dates.get(pid) is not None for pid in assets) and manual_substitutions_supported(league):
                current_rows = (weekly.get(label) or {}).get(current) or {}
                involved = set(assets)
                for phase in ('pre', 'post'):
                    involved.update(e['asset_id'] for e in (current_rows.get(phase) or {}).get('optimal', {}).get('entries', ()))
                submitted = (evidence.get('rosters') or {}).get(rid) or {}
                involved.update(pid for pid in submitted.get('starters') or [] if pid != '0')
                locks = {pid: pid in played or dates[pid] <= clears for pid in involved if dates.get(pid) or pid in played}
                fully_observed = involved <= locks.keys()
                locked = any(locks.values())
                starters = submitted.get('starters') or []
                nonempty = [pid for pid in starters if pid != '0']
                fixed_slots_known = (fresh_submission and settings.get('bench_lock') == 1
                                     and len(starters) == len(slots) and len(set(nonempty)) == len(nonempty))
                if fully_observed and (not locked or (fixed_slots_known and _unchanged_locked_slots(
                        starters, current_rows.get('pre'), current_rows.get('post'), locks, slots))):
                    side.update(state='possible', reason=f'Week {current} could be affected{deadline_condition}. The compared assignments respect the recorded kickoff locks.')
                elif fully_observed and locked and fixed_slots_known:
                    shift = (f'Week {current} has locked players or slots this lineup comparison would have to change. '
                             'A different legal move this week could still be possible.')
                else:
                    side['reason'] = f'DTOS could not verify that both Week {current} lineups respect the submitted slots and kickoff locks. Those effects are conditional.'
        if shift:
            next_week = future_start(roster_id)
            later_reason = (f' Week {next_week} is the first full-package planning week{deadline_condition}.'
                            if next_week else ' No later lineup week could be verified.')
            if not basic or clears is None:
                later_reason += ' Trade processing settings could not be confirmed.'
            side.update(week=next_week, state='later' if next_week else 'no_week', reason=shift + later_reason)
        if side['week'] and any(side['week'] in group for group in calendar.get('playoff_rounds') or []):
            opponent = prepared_week(side['week'], roster_id).get('postseason')
            if opponent == 'pending':
                side['reason'] += ' Playoff opponent pending. Roster effects are shown without a head-to-head estimate.'
    return result
