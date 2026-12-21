"""Week-specific internal coverage. No prices, likelihoods or assumed pickups."""
from collections import Counter
from math import isfinite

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


def league_depth(weekly, expected):
    """Count distinct assignment slots, never projecting availability from ownership."""
    if not expected or len(weekly) != expected:
        return []
    starts, cover_counts, backup_clubs = Counter(), Counter(), Counter()
    by_position = {}
    starters_by_position = {}
    clubs = 0
    for team in weekly.values():
        if not team.get('available'):
            continue
        lineup = team.get('optimal') or {}
        reserves = team.get('reserve_capacity') or {}
        starters = lineup.get('entries') or []
        backups = reserves.get('entries') or []
        if not starters or len({e['asset_id'] for e in starters + backups}) != len(starters) + len(backups):
            return []
        clubs += 1
        starts.update(e['position'] for e in starters)
        cover_counts.update(e['position'] for e in backups)
        backup_clubs.update({e['position'] for e in backups})
        for entries, values in ((starters, starters_by_position), (backups, by_position)):
            for entry in entries:
                values.setdefault(entry['position'], []).append(entry['projected_points'])
    if clubs != expected:
        return []
    from statistics import median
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
