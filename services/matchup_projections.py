"""Compact Sleeper projection evidence for exact submitted weekly lineups."""
from collections import Counter
from hashlib import sha256
import json

from src.core.intelligence.lineup_review import METHOD as SCHEDULE_METHOD, player_kickoff, timestamp
from src.core.player_value_projection.sleeper_actuals import score_number, scoring_identity
from src.core.projection_intelligence.service import projection_row_compatible, snapshot_compatibility

ARCHIVE_METHOD = 'sleeper-submitted-pregame-v1'
CAPTURE_METHOD = 'verified-before-kickoff-v1'

PLAYER_GAPS = {
    'empty': 'Empty submitted slot. No player is assigned.',
    'duplicate': 'This player appears in more than one submitted slot. Verify the lineup in Sleeper.',
    'missing': 'No projection for this player is prepared for this week.',
    'NO_PLAYER_RECORD': 'Sleeper did not supply a projection for this player and week.',
    'conflict': 'This player’s projection does not match the selected week, season, player or scoring rules.',
    'NO_SCORING_STATISTICS': 'Sleeper supplied a record without usable scoring statistics.',
    'UNSUPPORTED_SCORING': 'The available Sleeper statistics cannot be scored under these league rules.',
    'no_points': 'The prepared Sleeper record does not establish projected points.',
}


def starting_slots(league, data=None):
    positions = (data or {}).get('roster_positions') or league.get('roster_positions') or []
    return [slot for slot in positions if slot not in {'BN', 'BENCH', 'IR', 'TAXI', 'RESERVE'}]


def starter_ids(row):
    return [str(pid) if pid is not None else '' for pid in row.get('starters') or []]


def player_projection(snapshot, pid):
    row = ((snapshot or {}).get('players') or {}).get(pid)
    if not row:
        return None, {}, 'missing'
    if (not projection_row_compatible(snapshot, pid, row)
            or row.get('provider') not in (None, 'Sleeper')
            or row.get('provider_id') not in (None, 'sleeper_projections')
            or (row.get('league_id') is not None and str(row['league_id']) != str(snapshot.get('league_id')))):
        return None, {}, 'conflict'
    if row.get('missing_projection_reason') == 'NO_PLAYER_RECORD':
        return None, row, 'NO_PLAYER_RECORD'
    value = score_number(row.get('canonical_projection'))
    if value is not None:
        return value, row, None
    missing = row.get('missing_projection_reason')
    return None, row, missing if missing in PLAYER_GAPS else 'no_points'


def _scoring(data):
    league = data.get('league') or {}
    native = league.get('scoring_settings') or {}
    scoring = data.get('scoring_settings') or native
    if (not isinstance(scoring, dict) or not scoring or (native and native != scoring)
            or any(score_number(value) is None for value in scoring.values())):
        return None
    return scoring_identity(scoring)


def _clocks(record):
    projection = timestamp(record.get('projection_observed_at'))
    lineup = timestamp(record.get('lineup_observed_at'))
    kickoff = timestamp(record.get('first_kickoff'))
    return (projection, lineup, kickoff) if projection and lineup and kickoff and max(projection, lineup) < kickoff else None


def _capture_digest(archive, matchup, record):
    # This receipt is emitted only by the admitted pregame writer. Bind the
    # same published rows and kickoff to the receipt even if clocks are retired.
    fields = ('league_id', 'season', 'week', 'scoring_fingerprint', 'method', 'slots')
    evidence = ('first_kickoff', 'projection_id', 'source_reference', 'teams')
    value = [[archive.get(key) for key in fields], matchup, [record.get(key) for key in evidence]]
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _verified_pregame(archive, matchup, record):
    receipt = record.get('capture_receipt')
    if receipt is None:
        return _clocks(record) is not None  # Previously retained stamped records.
    if (not isinstance(receipt, dict) or receipt.get('method') != CAPTURE_METHOD
            or receipt.get('digest') != _capture_digest(archive, matchup, record)):
        return False
    kickoff = timestamp(record.get('first_kickoff'))
    return bool(kickoff and all(record.get(key) is None
        or (timestamp(record[key]) is not None and timestamp(record[key]) < kickoff)
        for key in ('projection_observed_at', 'lineup_observed_at')))


def capture_pregame(data, snapshot):
    """Use the already prepared source lineup, source publication and kickoff facts.

    One compact observation per matchup/week. No archive query or source read. An
    older prepared cache can supply the same evidence on the next ordinary sync.
    """
    league = data.get('league') or {}
    prepared = data.get('season_matchups') or {}
    league_id, season = str(league.get('league_id') or ''), str(league.get('season') or '')
    week = data.get('week')
    completed = (league.get('settings') or {}).get('last_scored_leg')
    slots, fingerprint = starting_slots(league, data), _scoring(data)
    projection_scoring = (snapshot or {}).get('scoring_settings') if isinstance(snapshot, dict) else None
    if (not league_id or not season.isdigit() or not fingerprint or not slots
            or not 1 <= len(slots) <= 32 or type(week) is not int or not 1 <= week <= 18
            or league.get('status') != 'in_season' or (league.get('settings') or {}).get('best_ball') != 0
            or type(completed) is not int or week <= completed
            or prepared.get('league_id') != league_id or prepared.get('season') != season
            or prepared.get('scoring_fingerprint') != fingerprint
            or snapshot_compatibility(snapshot)[0] != 'compatible'
            or snapshot.get('league_id') != league_id or str(snapshot.get('season')) != season
            or snapshot.get('week') != week or snapshot.get('canonical_provider') != 'Sleeper'
            or not snapshot.get('sleeper_evidence_snapshot_id') or not snapshot.get('projection_snapshot_id')
            or projection_scoring != (data.get('scoring_settings') or league.get('scoring_settings'))):
        return None
    evidence = (prepared.get('weeks') or {}).get(str(week)) or {}
    rows = evidence.get('rows') or []
    schedule = (data.get('team_strength') or {}).get('lineup_review_schedule') or {}
    if (evidence.get('availability') != 'available' or not 2 <= len(rows) <= 32
            or schedule.get('method') != SCHEDULE_METHOD or str(schedule.get('season')) != season):
        return None
    projection_clock = timestamp(snapshot.get('generated_at'))
    lineup_clock = timestamp(evidence.get('observed_at'))
    if projection_clock is None or lineup_clock is None:
        return None
    pairs = {}
    for row in rows:
        if type(row.get('matchup_id')) is int and row['matchup_id'] > 0:
            pairs.setdefault(row['matchup_id'], []).append(row)
    records = {}
    for mid, pair in pairs.items():
        roster_ids = [row['roster_id'] for row in pair]
        if len(pair) != 2 or len(set(roster_ids)) != 2 or any(score_number(row.get('points')) not in (None, 0) for row in pair):
            continue
        teams = {}
        kickoffs = []
        for row in pair:
            players = starter_ids(row)
            named = [pid for pid in players if pid != '0']
            if len(players) != len(slots) or not named or '' in named or len(set(named)) != len(named):
                break
            values = []
            for pid in players:
                if pid == '0':
                    values.append(None)
                    continue
                value, player, _ = player_projection(snapshot, pid)
                kickoff = player_kickoff(data, schedule, week, pid, player, {})
                if kickoff is None or max(projection_clock, lineup_clock) >= kickoff:
                    break
                values.append(value)
                kickoffs.append(kickoff)
            if len(values) != len(slots):
                break
            teams[str(row['roster_id'])] = {'starters': players, 'points': values}
        if len(teams) == 2 and any(point is not None for team in teams.values() for point in team['points']):
            records[str(mid)] = {'projection_observed_at': projection_clock.isoformat(),
                                 'lineup_observed_at': lineup_clock.isoformat(),
                                 'first_kickoff': min(kickoffs).isoformat(),
                                 'projection_id': snapshot['projection_snapshot_id'],
                                 'source_reference': snapshot['sleeper_evidence_snapshot_id'],
                                 'teams': teams}
    if not records:
        return None
    archive = dict(league_id=league_id, season=season, week=week, scoring_fingerprint=fingerprint,
                   method=ARCHIVE_METHOD, slots=slots, matchups=records)
    for mid, record in records.items():
        record['capture_receipt'] = {'method': CAPTURE_METHOD, 'digest': _capture_digest(archive, mid, record)}
    previous = (prepared.get('pregame') or {}).get(str(week)) or {}
    if all(previous.get(key) == archive[key] for key in ('league_id', 'season', 'week', 'scoring_fingerprint', 'method', 'slots')):
        for mid, record in (previous.get('matchups') or {}).items():
            prior = _clocks(record)
            current = _clocks(records[mid]) if mid in records else None
            if _verified_pregame(previous, mid, record) and (
                    current is None and len(records) < 16 or current and prior and prior[:2] > current[:2]):
                records[mid] = record
    return archive


def historical_lineup_projection(data, prepared, rows, row, week, slots):
    """Read the bounded archive without opening a projection store or using hindsight."""
    league = data.get('league') or {}
    if (league.get('settings') or {}).get('best_ball') == 1:
        return None, 'Best ball determines the scoring lineup after games. No submitted-lineup projection applies.'
    archive = (prepared.get('pregame') or {}).get(str(week)) or {}
    mid = row.get('matchup_id')
    saved = (archive.get('matchups') or {}).get(str(mid)) or {}
    if not saved:
        return None, f'No pregame projection was saved for Week {week}.'
    if (archive.get('method') != ARCHIVE_METHOD or archive.get('league_id') != str(league.get('league_id'))
            or archive.get('season') != str(league.get('season')) or archive.get('week') != week
            or not _verified_pregame(archive, str(mid), saved)
            or not saved.get('projection_id') or not saved.get('source_reference')):
        return None, 'DTOS couldn’t verify that the saved projection was from before kickoff for this matchup.'
    fingerprint = _scoring(data)
    if not fingerprint or archive.get('scoring_fingerprint') != fingerprint:
        return None, 'The saved projection used different or unverified league scoring rules.'
    teams = saved.get('teams') or {}
    roster = teams.get(str(row['roster_id'])) or {}
    ids = starter_ids(row)
    named = [pid for pid in ids if pid != '0']
    points = roster.get('points')
    if (mid is None or set(teams) != {str(member['roster_id']) for member in rows if member.get('matchup_id') == mid}
            or len(teams) != 2 or archive.get('slots') != slots or roster.get('starters') != ids
            or len(ids) != len(slots) or '' in named or len(set(named)) != len(named)
            or not isinstance(points, list) or len(points) != len(ids)
            or any(value is not None and (pid == '0' or score_number(value) is None) for pid, value in zip(ids, points))):
        return None, 'The saved projection does not match the submitted lineup or starting slots on record.'
    return {'points': dict(zip(ids, points)), 'observed_at': saved.get('projection_observed_at'),
            'lineup_observed_at': saved.get('lineup_observed_at')}, None


def lineup_gaps(lineup, expected):
    """Separate slots, source gaps and absent submitted assignments."""
    counts = Counter(player['projection_gap'] for player in lineup if player['projection_gap'])
    return {'empty': counts['empty'], 'missing': sum(counts[key] for key in
            ('missing', 'NO_PLAYER_RECORD', 'NO_SCORING_STATISTICS', 'UNSUPPORTED_SCORING', 'no_points')),
            'conflict': counts['conflict'] + counts['duplicate'], 'unrecorded': max(0, expected - len(lineup))}
