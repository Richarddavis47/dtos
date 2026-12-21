"""Week-specific internal coverage. No prices, likelihoods or assumed pickups."""
from collections import Counter
from itertools import chain
from math import isfinite
from statistics import median

from src.core.trade_intelligence.lineup import eligible_positions, starter_absences


def cover(entries, pool):
    effects = starter_absences(entries, pool)
    if not effects:
        return None
    used = {e['asset_id'] for e in entries}
    backups = [p for p in pool if p['id'] not in used and 'QB' in eligible_positions(p)
               and type(p.get('projected_points')) in (int, float) and isfinite(p['projected_points'])]
    backups.sort(key=lambda p: (-p['projected_points'], p['id']))
    return dict(effects=effects, quarterbacks=[p['id'] for p in backups],
                starting_qbs=[e['asset_id'] for e in entries if e['position'] == 'QB'])


def weekly_rows(profile, week):
    """Select present team-week records from an already admitted profile."""
    teams = profile.get('teams')
    if not isinstance(teams, dict):
        return {}
    rows = {}
    for roster_id, team in teams.items():
        weeks = team.get('weekly') if isinstance(team, dict) else None
        row = weeks.get(week) if isinstance(weeks, dict) else None
        if isinstance(row, dict):
            rows[roster_id] = row
    return rows


def league_depth(weekly, expected):
    """Count distinct assignment slots, never projecting availability from ownership."""
    if type(expected) is not int or expected < 1 or len(weekly) != expected:
        return []
    starts, cover_counts, backup_clubs = Counter(), Counter(), Counter()
    by_position = {}
    starters_by_position = {}
    assigned = set()
    for team in weekly.values():
        if not isinstance(team, dict) or team.get('available') is not True:
            return []
        lineup = team.get('optimal')
        reserves = team.get('reserve_capacity')
        if not isinstance(lineup, dict) or not isinstance(reserves, dict):
            return []
        starters = lineup.get('entries')
        backups = reserves.get('entries')
        qualification = reserves.get('qualification')
        # The producer can prove zero backups. Missing entries or incomplete
        # reserve evidence cannot establish zero, even with a full starter lineup.
        if (not isinstance(starters, (tuple, list)) or not starters
                or not isinstance(backups, (tuple, list))
                or reserves.get('supported_slots') != len(backups)
                or not isinstance(qualification, dict)
                or qualification.get('calculation_supported') is not True):
            return []
        for entry in chain(starters, backups):
            if not isinstance(entry, dict):
                return []
            asset_id = entry.get('asset_id')
            position = entry.get('position')
            points = entry.get('projected_points')
            if (not isinstance(asset_id, str) or not asset_id.strip() or asset_id in assigned
                    or not isinstance(position, str) or not position
                    or type(points) not in (int, float) or not isfinite(points)):
                return []
            assigned.add(asset_id)
        starts.update(e['position'] for e in starters)
        cover_counts.update(e['position'] for e in backups)
        backup_clubs.update({e['position'] for e in backups})
        for entries, values in ((starters, starters_by_position), (backups, by_position)):
            for entry in entries:
                values.setdefault(entry['position'], []).append(entry['projected_points'])
    lines = []
    for pos in sorted(starts):
        if not pos.isalpha() or len(pos) > 5:
            continue
        line = (f"{pos} · {starts[pos]} starting, {cover_counts[pos]} backups across "
                f"{backup_clubs[pos]} of {expected} teams.")
        if by_position.get(pos):
            line += (f" Median points: {median(starters_by_position[pos]):.2f} starting, "
                     f"{median(by_position[pos]):.2f} in reserve.")
        lines.append(line)
    return lines
