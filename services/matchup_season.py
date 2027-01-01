"""Bounded Sleeper schedule preparation and read-only selected-week evidence.

No valuation, optimizer, provider call or current-roster reconstruction on reads.
The existing league-cache publication owns persistence/atomic replacement.
"""
from __future__ import annotations

import hashlib
import json
import math
from decimal import Decimal
from typing import Any

from services.matchup_projections import (
    ARCHIVE_METHOD, PLAYER_GAPS, historical_lineup_projection, lineup_gaps,
    starter_ids, starting_slots,
)
from services.player_week_evidence import current_availability_week, known_byes, participation, player_projection
from src.core.intelligence.season_calendar import ACTIVE_LEAGUE_STATES, matchup_calendar
from src.core.history_context.playoffs import playoff_facts
from src.core.intelligence.team_strength import compatible_profile
from src.ui.intelligence_presentation import matchup_game_state

METHOD = "matchup-season-presentation-v1"


def number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (ValueError, TypeError):
        return None


def source_player_actual(row: dict, player_id: str, starter_index: int | None = None) -> float | None:
    """Shared conflict-aware resolver; an index never overrides player identity."""
    from src.core.player_value_projection.sleeper_actuals import resolve_score
    if starter_index is not None:
        starters = row.get('starters') or []
        if type(starter_index) is not int or not 0 <= starter_index < len(starters) or str(starters[starter_index]) != str(player_id):
            return None
    return resolve_score(row, player_id)['points']


def compact_week(rows: Any) -> list[dict] | None:
    """Retain source identities/actuals, never duplicate player/Market payloads."""
    if not isinstance(rows, list):
        return None
    result = []
    seen = set()
    for row in rows:
        if not isinstance(row, dict) or type(row.get("roster_id")) is not int:
            return None
        if row["roster_id"] <= 0 or row["roster_id"] in seen:
            return None
        if row.get("matchup_id") is not None and (type(row["matchup_id"]) is not int or row["matchup_id"] <= 0):
            return None
        for field in ("starters", "players", "starters_points"):
            if row.get(field) is not None and not isinstance(row[field], list):
                return None
        if row.get("players_points") is not None and not isinstance(row["players_points"], dict):
            return None
        seen.add(row["roster_id"])
        result.append({key: row.get(key) for key in (
            "roster_id", "matchup_id", "points", "custom_points", "starters",
            "starters_points", "players", "players_points",
        )})
    return sorted(result, key=lambda row: row["roster_id"])


async def prepare_season_matchups(league: dict, current_week: int, current_rows: list,
                                  fetch, *, observed_at: str, previous: dict | None = None,
                                  nfl_state: dict | None = None) -> dict:
    """Normal synchronization only. At most 18 week and two bracket source reads.

    A failed/withdrawn week is explicit; prior current availability is not revived.
    Observation time is provenance, excluded from semantic generation identity.
    """
    from src.core.player_value_projection.sleeper_actuals import scoring_identity, resolve_score
    fingerprint = scoring_identity(league.get('scoring_settings') or {})
    previous = previous or {}
    compatible_previous = (str(previous.get('league_id')) == str(league.get('league_id'))
        and str(previous.get('season')) == str(league.get('season'))
        and previous.get('methodology') == METHOD and previous.get('scoring_fingerprint') == fingerprint)
    calendar = matchup_calendar(league, current_week, nfl_state)
    weeks = sorted(set(calendar.get("regular_season_weeks") or []) | {
        week for group in calendar.get("playoff_rounds") or [] for week in group
    } | {current_week})
    evidence = {}
    for week in weeks:
        try:
            raw = current_rows if week == current_week else await fetch(
                f"/league/{league['league_id']}/matchups/{week}")
            rows = compact_week(raw)
            evidence[str(week)] = {"availability": "available" if rows is not None else "unavailable",
                                   "rows": rows or [], "reason": None if rows is not None else "INVALID_SOURCE_WEEK"}
        except Exception:
            evidence[str(week)] = {"availability": "unavailable", "rows": [], "reason": "SOURCE_WEEK_UNAVAILABLE"}
    for key, week in evidence.items():
        prior = ((previous.get('weeks') or {}).get(key) or {}) if compatible_previous else {}
        week.update(observed_at=observed_at if week['availability'] == 'available' else None,
                    last_attempt_at=observed_at, freshness='current' if week['availability'] == 'available' else 'unavailable')
        old_rows = prior.get('rows') if prior.get('availability') == 'available' else prior.get('retained_rows')
        if week['availability'] != 'available' and old_rows:
            # Preserve usable prior evidence explicitly, without turning a
            # failed source read into successful current acquisition.
            week.update(retained_rows=old_rows, observed_at=prior.get('observed_at'),
                        retrieved_at=prior.get('retrieved_at'), freshness='last_valid')
        elif week['availability'] == 'available' and old_rows:
            def scores(rows):
                values = {}
                for row in rows:
                    for pid in set(map(str, row.get('players') or [])) | set(map(str, row.get('starters') or [])) | set(map(str, row.get('players_points') or {})):
                        values.setdefault(pid, set()).add(resolve_score(row, pid)['points'])
                return values
            old, new = scores(old_rows), scores(week['rows'])
            week['corrected_players'] = sorted(pid for pid in old.keys() & new.keys() if old[pid] != new[pid])
    brackets = {}
    # Read bracket facts only after the regular season; early placeholders must
    # not become postseason qualification. This adds at most two source reads.
    regular = calendar.get("regular_season_weeks") or []
    completed = (league.get("settings") or {}).get("last_scored_leg")
    if regular and type(completed) is int and completed >= max(regular):
        for name in ("winners_bracket", "losers_bracket"):
            try:
                rows = await fetch(f"/league/{league['league_id']}/{name}")
                if isinstance(rows, list) and all(isinstance(row, dict) for row in rows):
                    brackets[name] = [{key: row.get(key) for key in (
                        "m", "r", "t1", "t2", "t1_from", "t2_from", "w", "l", "p")}
                        for row in rows]
            except Exception:
                pass  # Missing bracket is unavailable, never a projected lock.
    result = {"league_id": str(league.get("league_id") or ""), "season": str(league.get("season") or ""),
              "methodology": METHOD, "scoring_fingerprint": fingerprint, "calendar_reference": calendar["reference"], "weeks": evidence,
              "brackets": brackets}
    semantic = {**result, 'weeks': {key: {k: v for k, v in row.items() if k not in {'observed_at', 'last_attempt_at'}} for key, row in evidence.items()}}
    result["semantic_generation"] = hashlib.sha256(json.dumps(semantic, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    result["observed_at"] = observed_at
    if (previous.get('league_id') == result['league_id'] and previous.get('season') == result['season']
            and previous.get('methodology') == METHOD):
        from services.weekly_lineups import METHOD as roster_method
        receipts = previous.get('lineup_evidence') or {}
        usable = {str(w): receipts[str(w)] for w in range(1, 19) if str(w) in receipts
                  and (receipts[str(w)].get('context') or {}).get('method') == roster_method}
        if usable:
            result['lineup_evidence'] = usable
        archives = previous.get('pregame') or {}
        retained = {str(week): archives[str(week)] for week in range(1, 19) if str(week) in archives
                    and archives[str(week)].get('method') == ARCHIVE_METHOD}
        if retained:
            result['pregame'] = retained
    return result


def current_matchup_groups(data: dict) -> dict:
    """Pairing-only consumers use the same prepared schedule/playoff boundary."""
    return season_week_view(data, int(data.get('week') or 1), None)['groups']


def _postseason(prepared: dict, calendar: dict, week: int, completed: int) -> dict:
    """Presentation lock requires canonical source bracket participants/outcomes."""
    rounds = calendar.get("playoff_rounds") or []
    ordinal = next((i + 1 for i, group in enumerate(rounds) if week in group), None)
    result = {"pairs": {}, "byes": []}
    if ordinal is None or completed < rounds[ordinal - 1][0] - 1:
        return result
    for name, rows in (prepared.get("brackets") or {}).items():
        matches = {str(row.get("m")): row for row in rows}
        if len(matches) != len(rows):
            continue
        for row in rows:
            if row.get("r") != ordinal:
                continue
            sides = []
            for field in ("t1", "t2"):
                value = row.get(field)
                dependency = value if isinstance(value, dict) else row.get(field + "_from")
                if isinstance(dependency, dict):
                    value = None
                    if len(dependency) == 1:
                        outcome, identity = next(iter(dependency.items()))
                        parent = matches.get(str(identity), {})
                        parent_round = parent.get("r")
                        if (outcome in {"w", "l"} and type(parent_round) is int
                                and 1 <= parent_round < ordinal
                                and completed >= max(rounds[parent_round - 1])):
                            value = parent.get(outcome)
                if str(value).isdecimal() and int(value) > 0:
                    sides.append(int(value))
            if len(sides) == 2 and sides[0] != sides[1]:
                result["pairs"][frozenset(sides)] = "Championship bracket" if name == "winners_bracket" else "Consolation bracket"
        if name == "winners_bracket" and ordinal == 1:
            facts = playoff_facts(rows)
            if "bracket_match_identity_conflict" not in facts["reason_codes"]:
                result["byes"] = [int(rid) for rid in facts["first_round_bye_roster_ids"] if str(rid).isdecimal()]
    return result


def _prepared_schedule(data: dict, current: int) -> tuple[dict, dict]:
    """Use the same publication compatibility checks for schedule-only reads."""
    league = data.get("league") or {}
    calendar = matchup_calendar(league, current, data.get("nfl_state"))
    prepared = data.get("season_matchups") or {}
    compatible = (
        prepared.get("league_id") == calendar["league_id"]
        and prepared.get("season") == str(league.get("season") or "")
        and prepared.get("calendar_reference") == calendar["reference"]
        and prepared.get("methodology") == METHOD
    )
    return calendar, prepared if compatible else {}



def lineup_recheck_context(data, account, week=None):
    """Bind the control to the selected week and its native lineup observation."""
    from src.core.intelligence.league_clock import saved_week
    from src.core.intelligence.lineup_review import lineup_format, timestamp
    from src.platform.account_context import lineup_recheck_subject

    subject = lineup_recheck_subject(account)
    league = data.get("league") or {}
    season = str(league.get("season") or "")
    current = data.get("week")
    if (not subject or not season.isascii() or not season.isdecimal() or len(season) != 4
            or league.get("sport") != "nfl" or league.get("status") not in ACTIVE_LEAGUE_STATES
            or lineup_format(league) != "manual" or saved_week(data)
            or type(current) is not int or not 1 <= current <= 18
            or (week is not None and week != current)
            or str(league.get("league_id")) != account.membership.league_id):
        return None
    completed = (league.get("settings") or {}).get("last_scored_leg")
    if type(completed) is int and current <= completed:
        return None
    _, prepared = _prepared_schedule(data, current)
    evidence = (prepared.get("weeks") or {}).get(str(current)) or {}
    stamp = None
    if evidence.get("availability") == "available" and any(
        row.get("roster_id") == account.membership.roster_id and row.get("starters")
        for row in evidence.get("rows") or []
    ):
        stamp = timestamp(evidence.get("observed_at") or prepared.get("observed_at"))
    return {"scope": f"{subject}:{season}:{current}", "observed_at": stamp.isoformat() if stamp else None}



def remaining_regular_opponents(data: dict, roster_id: int) -> dict:
    """Read only confirmed head-to-head rows; do not build lineup views."""
    calendar, prepared = _prepared_schedule(data, int(data.get("week") or 0))
    weeks = calendar.get("remaining_regular_season_weeks")
    matches = {}
    teams = [t["roster_id"] for t in data.get("teams") or [] if type(t.get("roster_id")) is int]
    for week in weeks or []:
        evidence = (prepared.get("weeks") or {}).get(str(week)) or {}
        if evidence.get("availability") != "available" or teams.count(roster_id) != 1:
            continue
        rows = evidence.get("rows") or []
        own = [row for row in rows if row.get("roster_id") == roster_id]
        if len(own) != 1:
            continue
        matchup_id = own[0].get("matchup_id")
        if type(matchup_id) is not int or matchup_id <= 0:
            continue
        pair = [row.get("roster_id") for row in rows if row.get("matchup_id") == matchup_id]
        if len(pair) != 2:
            continue
        opponent = pair[1] if pair[0] == roster_id else pair[0]
        if (type(opponent) is int and opponent != roster_id and teams.count(opponent) == 1
                and sum(row.get("roster_id") == opponent for row in rows) == 1):
            matches[week] = opponent
    return {"weeks": weeks, "matches": matches,
            "gaps": [week for week in weeks or [] if week not in matches]}


def _prepared_optimal_lineup(strength, snapshot, week, roster_id, players, season, league_id):
    from src.core.intelligence.lineup_review import player_identity
    from src.core.projection_intelligence.service import projection_row_compatible

    weekly = (((strength or {}).get('teams') or {}).get(str(roster_id), {}).get('weekly') or {})
    evidence = weekly.get(week, weekly.get(str(week))) or {}
    snapshot_id = (snapshot or {}).get('projection_snapshot_id')
    optimal = evidence.get('optimal') if snapshot_id and evidence.get('projection_snapshot_id') == snapshot_id else None
    if optimal is None:
        return None, [], None
    entries = optimal.get('entries') or []
    projections = snapshot.get('players') or {}
    if any(not projection_row_compatible(snapshot, str(entry['asset_id']), projections.get(str(entry['asset_id'])) or {})
           or number((projections.get(str(entry['asset_id'])) or {}).get('canonical_projection')) != number(entry.get('projected_points'))
           for entry in entries):
        return None, [], None
    display = [dict(entry, **player_identity(players, entry['asset_id'], season=season, league_id=league_id))
               for entry in entries]
    return optimal, display, evidence


def playoff_starter_watch(data, side, schedule, week, *, now):
    """Report each submitted slot from its own game evidence."""
    from src.core.intelligence.lineup_review import METHOD, player_game, timestamp
    league = data.get('league') or {}
    catalog = data.get('players') or {}
    upcoming, completed, gaps = [], [], []
    expected = len(starting_slots(league, data))
    starters = side.get('lineup') or []
    missing_slots = max(0, expected - len(starters))
    current_schedule = (schedule.get('method') == METHOD
                        and str(schedule.get('season')) == str(league.get('season')))
    roster = next((team.get('players') or () for team in data.get('teams') or ()
                   if team.get('roster_id') == side.get('roster_id')), ())
    roster_players = {str(player['id']): player for player in roster if player.get('id') is not None}
    verified_kickoffs = 0
    for entry in starters:
        pid = entry['player_id']
        if pid == '0' or entry.get('participation_label') == 'On bye':
            continue
        name = entry['name']
        if not entry.get('identity_available') or entry.get('projection_gap') in {'duplicate', 'conflict'}:
            gaps.append({'name': name, 'reason': 'Submitted player identity could not be verified'})
        elif not current_schedule:
            gaps.append({'name': name, 'reason': 'No compatible NFL schedule is prepared'})
        else:
            source = {'team': entry.get('nfl_team')} if 'nfl_team' in entry else catalog.get(pid) or {}
            game, reason = player_game(data, schedule, week, pid, source, roster_players.get(pid) or {})
            if reason:
                gaps.append({'name': name, 'reason': reason})
                continue
            kickoff = timestamp(game['kickoff'])
            if kickoff > now and (game.get('status') == 'final' or entry.get('actual') not in (0, None)):
                gaps.append({'name': name, 'reason': 'The scheduled kickoff conflicts with a recorded result'})
                continue
            verified_kickoffs += 1
            row = {'name': name, 'kickoff': kickoff.isoformat()}
            if game.get('status') == 'final':
                completed.append(row)
            elif kickoff > now:
                upcoming.append(row)
            else:
                gaps.append(row | {'reason': 'Kickoff has passed. The source has no live or final status'})
    return {'upcoming': sorted(upcoming, key=lambda row: (row['kickoff'], row['name'])),
            'all_final': (expected > 0 and len(starters) == len(completed) == expected
                          and len({str(s["player_id"]) for s in starters}) == expected),
            'completed': completed, 'gaps': gaps, 'missing_slots': missing_slots,
            'verified_kickoffs': verified_kickoffs, 'unverified': missing_slots + len(gaps)}


def _attach_round(sides, weeks, schedule, completed, current, selected, cutoff):
    """Pair by bracket seats across components. A week ID only joins rows within that week."""
    seats = {s['roster_id'] for s in sides}
    for side in sides:
        side.update(round_scores=[], round_actual=None, round_to_date=None)
    through = min(selected, current, cutoff or 18)
    for leg in weeks:
        evidence = schedule.get(str(leg)) or {}
        rows = evidence.get('rows') or []
        pair = [row for row in rows if row['roster_id'] in seats]
        values = {}
        if (evidence.get('availability') == 'available' and len(pair) == 2
                and {r['roster_id'] for r in pair} == seats
                and pair[0].get('matchup_id') is not None
                and sum(r.get('matchup_id') == pair[0]['matchup_id'] for r in rows) == 2
                and pair[1].get('matchup_id') == pair[0]['matchup_id']):
            for row in pair:
                override = number(row.get('custom_points'))
                values[row['roster_id']] = override if override is not None else number(row.get('points'))
        # The provider publishes 0–0 placeholders. A live opponent can verify a zero.
        if leg > completed and not (leg == current <= through and any(values.values())):
            values.clear()
        for side in sides:
            side['round_scores'].append({'week': leg, 'actual': values.get(side['roster_id'])})

    def total(key, end):
        components = [[r['actual'] for r in side['round_scores'] if r['week'] <= end] for side in sides]
        if all(row and None not in row for row in components):
            for side, scores in zip(sides, components):
                side[key] = float(sum(Decimal(str(value)) for value in scores))

    if completed >= weeks[-1]:
        total('round_actual', weeks[-1])
    elif len(weeks) > 1 and completed >= through - 1:
        end = min(through, completed)
        if through == current and any(r['actual'] is not None for s in sides for r in s['round_scores'] if r['week'] == current):
            end = current
        total('round_to_date', end)


def season_week_view(data: dict, week: int, projection_service, *, evidence_through_week: int | None = None,
                     review_roster_id: int | None = None, preview_roster_id: int | None = None,
                     lineup_only_roster_id: int | None = None, playoff_checklist=False, home_checklist=False, now=None) -> dict:
    """Pin one projection generation; never substitute another week/league."""
    from src.core.intelligence.league_clock import saved_week
    from src.core.intelligence.lineup_review import lineup_format

    league = data.get("league") or {}
    format_ = lineup_format(league)
    stale = saved_week(data)
    current = int(data.get("week") or 0)
    calendar, prepared = _prepared_schedule(data, current)
    league_id, season = calendar["league_id"], str(league.get("season") or "")
    compatible = bool(prepared)
    evidence = (prepared.get("weeks") or {}).get(str(week), {}) if compatible else {}
    rounds = calendar.get("playoff_rounds") or []
    component = next((group for group in rounds if week in group), [])
    completed = (league.get("settings") or {}).get("last_scored_leg")
    completed = completed if type(completed) is int else 0
    if evidence_through_week is not None:
        if type(evidence_through_week) is not int or not 1 <= evidence_through_week <= 18:
            raise ValueError('Invalid historical evidence boundary')
        completed = min(completed, evidence_through_week)
    historical = week <= completed
    # A scheduled future playoff placeholder is NOT a locked opponent. Even
    # concrete IDs are withheld until all preceding rounds have completed.
    postseason = _postseason(prepared, calendar, week, completed) if compatible else {"pairs": {}, "byes": []}
    locked = not component or bool(postseason["pairs"] or postseason["byes"])
    pinned = projection_service.snapshot() if projection_service is not None and not historical else None
    snapshot = None
    projection_reason = 'There are no saved Sleeper projections for this league and week. Check the league’s update status.'
    scoring = data.get('scoring_settings') or league.get('scoring_settings') or {}
    if pinned and (str(pinned.get('league_id')) != league_id or str(pinned.get('season')) != season
                   or pinned.get('scoring_settings', {}) != scoring):
        projection_reason = 'The saved projections do not match this league, season or scoring rules. Check the league’s update status.'
    elif pinned and pinned.get('horizon_generation'):
        candidate = projection_service.week_snapshot(week, generation_snapshot=pinned)
        if (candidate and str(candidate.get("league_id")) == league_id
                and str(candidate.get("season")) == season and candidate.get("week") == week
                and candidate.get("horizon_generation") == pinned["horizon_generation"]
                and candidate.get('scoring_profile_id') == pinned.get('scoring_profile_id')
                and (not pinned.get('horizon_snapshot_ids') or
                     (candidate.get('projection_snapshot_id') ==
                      (pinned.get('projection_snapshot_id') if week == pinned.get('week')
                       else pinned['horizon_snapshot_ids'].get(str(week)))))
                and candidate.get('scoring_settings', {}) == scoring):
            snapshot = candidate
        elif candidate:
            projection_reason = 'The saved projections do not match this week or its scoring rules. Check the league’s update status.'
    teams = {int(t["roster_id"]): t for t in data.get("teams") or [] if str(t.get("roster_id")).isdecimal()}
    preview = preview_roster_id is not None
    strength = compatible_profile(data, pinned) if pinned and not historical else None
    bye_ids = set(known_byes(strength or {}, week)) if week >= current and not historical else set()
    current_status = not historical and current_availability_week(data, week)
    refresh = (projection_service.refresh_evidence(pinned) if not preview and pinned and hasattr(projection_service, 'refresh_evidence') else {})
    players = data.get("players") or {}
    slots = starting_slots(league, data)
    groups: dict[str, list] = {}
    rows = evidence.get("rows") or []
    lineup_only = lineup_only_roster_id is not None
    if lineup_only:
        own = [row for row in rows if row['roster_id'] == lineup_only_roster_id]
        # A future matchup row is not a verified submitted lineup. A current
        # roster can have a valid submitted lineup before the opponent exists.
        rows = own if week == current and not historical and len(own) == 1 else []
    if preview:
        own = [row for row in rows if row["roster_id"] == preview_roster_id]
        identity = own[0].get("matchup_id") if len(own) == 1 else None
        pair = [row for row in rows if row.get("matchup_id") == identity] if identity is not None else []
        ids = {row["roster_id"] for row in pair}
        rows = pair if len(pair) == len(ids) == 2 and ids <= teams.keys() else []
        rows.sort(key=lambda row: row["roster_id"] != preview_roster_id)
    for row in rows:
        if component and not locked and not lineup_only:
            continue
        rid = row["roster_id"]
        if review_roster_id is not None and rid != review_roster_id:
            continue
        team = teams.get(rid, {})
        submitted_ids = starter_ids(row)
        duplicates = {pid for pid in submitted_ids if pid not in ('', '0') and submitted_ids.count(pid) > 1}
        saved, saved_reason = historical_lineup_projection(data, prepared, rows, row, week, slots) if historical else (None, None)
        def player_row(pid, slot, actual, *, submitted=False):
            player = players.get(pid) or {}
            from src.core.intelligence.lineup_review import player_identity
            identity = player_identity(players, pid, season=season, league_id=league_id)
            value, projection, gap, reason = None, {}, None, None
            if pid == '0':
                gap = 'empty'
            elif submitted and pid in duplicates:
                gap = 'duplicate'
            elif not pid:
                gap = 'conflict'
            elif historical:
                if saved and submitted:
                    value = number(saved['points'].get(pid))
                    if value is None:
                        reason = 'The saved pregame snapshot did not include a verified projection for this starter.'
                        gap = 'no_points'
            elif snapshot is None:
                gap = 'unprepared'
                reason = projection_reason
            else:
                value, projection, gap = player_projection(snapshot, pid)
            absence, label, note = participation(
                projection, week, on_bye=pid in bye_ids, current=current_status)
            reason = reason or PLAYER_GAPS.get(gap)
            return {"player_id": pid, "name": "Empty slot" if pid == '0' else identity['name'],
                           "position": identity['position'], "nfl_team": player.get("team"),
                           "status": projection.get("availability") if current_status else None,
                           "identity_available": identity['identity_available'], "slot": slot,
                           "actual": actual, "projection": value,
                           "projection_display": projection.get("sleeper_web_display_projection") if value is not None else None,
                           "projection_display_reason": reason or projection.get("display_reason"),
                           "availability_reason": reason, "projection_gap": gap,
                           "participation_gap": absence, "participation_label": label, "participation_note": note,
                           "show_projection": not historical or (saved is not None and submitted)}
        lineup = []
        for index, pid in enumerate(submitted_ids):
            actual = source_player_actual(row, pid, index)
            lineup.append(player_row(pid, slots[index] if index < len(slots) else "Source starter", actual, submitted=True))
        supported = [p["projection"] for p in lineup
                     if p["projection"] is not None and not p["participation_gap"]]
        total = float(sum((Decimal(str(value)) for value in supported), Decimal(0))) if supported else None
        complete = bool(slots) and len(lineup) == len(slots) and len(supported) == len(slots)
        gap_counts = lineup_gaps(lineup, len(slots))
        gap_counts['conflict'] += max(0, len(lineup) - len(slots))
        projection_fields = {
            'projection': total if complete else None, 'known_subtotal': total,
            'supported_slots': len(supported), 'expected_slots': len(slots), 'empty_slots': gap_counts['empty'],
            'projection_gaps': gap_counts, 'projection_reason': saved_reason if historical else (None if snapshot else projection_reason),
            'pregame_observed_at': saved['observed_at'] if saved else None,
            'pregame_lineup_observed_at': saved['lineup_observed_at'] if saved else None,
        }
        score = number(row.get("custom_points"))
        if score is None:
            score = number(row.get("points"))
        if preview:
            groups.setdefault(str(row["matchup_id"]), []).append({
                "roster_id": rid, "team": team.get("team_name") or f"Franchise {rid}",
                "actual": score, **projection_fields,
            })
            continue
        bench = [player_row(str(pid), "Non-starter", source_player_actual(row, str(pid)))
                 for pid in row.get("players") or [] if str(pid) not in submitted_ids]
        # Weekly sources do not retain historical IR/taxi assignments. Current
        # roster facts may classify only the current selected week, never history.
        reserve, taxi = [], []
        roster_sections_available = week == current and not historical and isinstance(team.get('players'), list)
        if roster_sections_available:
            classifications = {str(p.get('id')): p.get('roster_slot') for p in team['players'] if isinstance(p, dict)}
            weekly_ids = {p['player_id'] for p in lineup + bench}
            for pid, section in classifications.items():
                if pid not in weekly_ids:
                    bench.append(player_row(pid, 'Non-starter', source_player_actual(row, pid)))
            reserve = [p for p in bench if classifications.get(p['player_id']) == 'IR']
            taxi = [p for p in bench if classifications.get(p['player_id']) == 'Taxi']
            bench = [p for p in bench if classifications.get(p['player_id']) not in {'IR', 'Taxi'}]
        empty = sum(p['player_id'] == '0' for p in lineup)
        # Keep the existing full-lineup projection contract: an empty slot is
        # incomplete. A separate review baseline may account for an explicit
        # empty slot's lack of contribution; never for an unknown projection.
        accounted = bool(slots) and len(lineup) == len(slots) and len(supported) + empty == len(slots)
        review_baseline = (total if total is not None else 0.0) if accounted else None
        side = {"roster_id": rid, "team": team.get("team_name") or f"Franchise {rid}", "lineup": lineup, "bench": bench,
                "owner": team.get("owner"), "avatar": team.get("avatar"),
                "reserve": reserve, "taxi": taxi, "roster_sections_available": roster_sections_available,
                "actual": score, **projection_fields,
                "lineup_review_baseline": review_baseline if not historical else None,
                "coverage": "complete" if complete else "partial" if supported else "unavailable"}
        if (lineup_only or review_roster_id is not None) and current_status and format_ == 'manual' and not stale:
            from services.playoff_lineup import open_watch
            side['open_watch'] = open_watch(data, side, snapshot, strength, week, now=now)
        if lineup_only:
            observed_at = evidence.get('observed_at') or prepared.get('observed_at')
            retained = bool(refresh.get('retained_publication'))
            if (playoff_checklist or home_checklist) and format_ == 'manual' and not stale:
                from services.playoff_lineup import checklist
                side['optimal'], display, weekly_strength = _prepared_optimal_lineup(strength, snapshot, week, rid, players, season, league_id)
                side['weekly_context'] = weekly_strength
                side['checklist'] = checklist(data, side, snapshot, strength, week=week,
                                             observed_at=observed_at, retained_projection=retained, now=now)
            if not playoff_checklist and format_ == 'manual' and not stale:
                from src.core.intelligence.lineup_absence import review_absence
                side['absence'] = review_absence(data, side, snapshot, strength, week=week, observed_at=observed_at,
                                                retained_projection=retained, now=now)
                if home_checklist:
                    side['fallback'] = side['checklist'].get('fallback')
                elif not side['absence'] and not side['empty_slots'] and week == current:
                    from src.core.intelligence.lineup_fallback import read_fallback
                    side['fallback'] = read_fallback(data, side, snapshot, strength, week=week,
                                                     observed_at=observed_at, retained_projection=retained, now=now)
            groups['own'] = [side]
            break
        side['optimal'], display, weekly_strength = _prepared_optimal_lineup(strength, snapshot, week, rid, players, season, league_id)
        side['weekly_context'] = ({key: weekly_strength.get(key) for key in (
            'reserve_capacity', 'known_bye_player_ids', 'bye_evidence_availability',
            'previous_optimal_players_on_known_bye', 'optimal_entries_since_previous_week', 'change_meaning')}
            if weekly_strength is not None else None)
        if side['optimal']:
            side['optimal_display_entries'] = display
        from src.core.intelligence.lineup_review import review_lineup
        side['lineup_review'] = review_lineup(data, side, snapshot, strength, week=week,
                                             observed_at=evidence.get('observed_at') or prepared.get('observed_at'),
                                             retained_projection=bool(refresh.get('retained_publication')))
        if not historical and week == current and format_ == 'manual' and not stale:
            from src.core.intelligence.lineup_absence import review_absence
            if absence := review_absence(
                data, side, snapshot, strength, week=week,
                observed_at=evidence.get('observed_at') or prepared.get('observed_at'),
                retained_projection=bool(refresh.get('retained_publication')),
            ):
                side['lineup_review']['absence'] = absence
            from src.core.intelligence.lineup_fallback import read_fallback
            side['lineup_review']['fallback'] = read_fallback(
                data, side, snapshot, strength, week=week, observed_at=evidence.get('observed_at') or prepared.get('observed_at'),
                retained_projection=bool(refresh.get('retained_publication')),
            )
        if week == current and not historical:
            from datetime import datetime, timezone
            from services.global_evidence import current_game_schedule
            schedule = current_game_schedule(data, calendar)
            watch = playoff_starter_watch(data, side, schedule, week, now=now or datetime.now(timezone.utc))
            side["games_finished"] = watch["all_final"]
            if component:
                side["playoff_watch"] = watch
        mid = row.get("matchup_id")
        key = str(mid) if mid is not None else f"unassigned-{rid}"
        groups.setdefault(key, []).append(side)
    if lineup_only:
        submitted = (groups.get('own') or [None])[0]
        if playoff_checklist:
            return {'submitted': submitted, 'projection_reason': None if snapshot else projection_reason}
        if submitted and 'checklist' in submitted:
            return {'submitted': submitted, 'optimal': submitted['optimal'],
                    'starters': display, 'projection_reason': None if snapshot else projection_reason}
        optimal, display, _ = _prepared_optimal_lineup(
            strength, snapshot, week, lineup_only_roster_id, players, season, league_id)
        return {'submitted': submitted, 'optimal': optimal,
                'starters': display, 'projection_reason': None if snapshot else projection_reason}
    bracket_labels = {}
    if component:
        # Weekly matchup IDs are not bracket match IDs. Match by the exact pair
        # of roster identities, not a coincidentally equal source number.
        groups = {key: sides for key, sides in groups.items()
                  if len(sides) == 2 and frozenset(s["roster_id"] for s in sides) in postseason["pairs"]}
        for sides in groups.values():
            _attach_round(sides, component, prepared.get('weeks') or {}, completed, current, week, evidence_through_week)
        bracket_labels = {key: postseason["pairs"][frozenset(s["roster_id"] for s in sides)] for key, sides in groups.items()}
    states = {key: "final" if historical else "pregame" if week > current else matchup_game_state(
        {'week': week}, [{"points": side["actual"]} for side in sides]) for key, sides in groups.items()}
    overview = []
    for selected, source in (prepared.get("weeks") or {}).items() if compatible and not preview else []:
        target = int(selected)
        postseason_week = any(target in group for group in rounds)
        label = "Week evidence unavailable" if source.get("availability") != "available" else "No matchups published"
        pairs = {}
        if not postseason_week:
            for row in source.get("rows") or []:
                if row.get("matchup_id") is not None:
                    pairs.setdefault(row["matchup_id"], []).append(teams.get(row["roster_id"], {}).get("team_name") or f'Franchise {row["roster_id"]}')
            if pairs:
                label = "; ".join(" vs ".join(names) for names in pairs.values())
        else:
            label = "Playoff round · open week for bracket-backed status"
        overview.append({"week": target, "summary": label})
    result = {"league_id": league_id, "season": season, "week": week, "calendar": calendar,
              "availability": evidence.get("availability", "unavailable"), "groups": groups,
              "generation": prepared.get("semantic_generation") if compatible else None,
              "projection_generation": (snapshot or {}).get("horizon_generation"),
              "observed_at": prepared.get("observed_at") if compatible else None,
              "week_observed_at": evidence.get("observed_at"),
              "week_projection_prepared_at": (snapshot or {}).get("generated_at"),
              "period": "historical" if historical else "saved" if stale and week <= current else "current" if week == current else "future",
              "lineup_format": format_,
              "round_weeks": component, "round_complete": bool(component) and completed >= max(component),
              "opponents_locked": locked, "methodology": METHOD, "bracket_labels": bracket_labels,
              "states": states, "overview": sorted(overview, key=lambda item: item["week"]),
              "byes": [{"roster_id": rid, "team": teams.get(rid, {}).get("team_name") or f"Franchise {rid}"}
                       for rid in postseason["byes"]]}
    return result


def trade_timing_evidence(data: dict, week: int, *, roster_id: int | None = None) -> dict:
    """Read native played-player facts independently of matchup totals and forecasts."""
    from src.core.player_value_projection.sleeper_actuals import scoring_identity

    league = data.get('league') or {}
    calendar, prepared = _prepared_schedule(data, int(data.get('week') or 0))
    scoring = data.get('scoring_settings') or league.get('scoring_settings') or {}
    if prepared.get('scoring_fingerprint') != scoring_identity(scoring):
        prepared = {}
    completed = (league.get('settings') or {}).get('last_scored_leg')
    if roster_id is not None:
        if not any(week in group for group in calendar.get('playoff_rounds') or []):
            return {}
        from services.playoff_readiness import _bracket_status
        teams = {t['roster_id']: t.get('team_name') for t in data.get('teams') or []}
        if (roster_id in teams and prepared.get('brackets')
                and _bracket_status(prepared, calendar, week, roster_id, teams)[0] == 'eliminated'):
            return {'postseason': 'eliminated'}
        locked = _postseason(prepared, calendar, week, completed if type(completed) is int else -1)
        if roster_id in locked['byes']:
            return {'postseason': 'bye'}
        matches = [pair for pair in locked['pairs'] if roster_id in pair]
        return {'postseason': 'confirmed' if len(matches) == 1 else 'pending'}
    evidence = (prepared.get('weeks') or {}).get(str(week)) or {}
    if evidence.get('availability') != 'available':
        return {}
    rosters, scored = {}, {}
    for row in evidence.get('rows') or []:
        rosters[str(row['roster_id'])] = {'starters': [str(pid) for pid in row.get('starters') or []]}
        for pid in set(map(str, row.get('players') or [])) | set(map(str, row.get('players_points') or {})):
            points = source_player_actual(row, pid)
            if points is not None:
                scored.setdefault(pid, set()).add(points)
    return {'observed_at': evidence.get('observed_at'), 'rosters': rosters,
            'played': [pid for pid, scores in scored.items() if len(scores) == 1 and next(iter(scores)) != 0]}
