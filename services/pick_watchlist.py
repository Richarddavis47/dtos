"""Current pick identity and the prior completed week's standings estimate."""
from services.standings import reconstructed_movement, standings_order
from src.core.intelligence.pick_context import STANDINGS_METHOD, assess_pick_range
from src.core.intelligence.season_calendar import completed_regular_week
from src.core.team_identity import team_name_map


def pick_key(pick):
    parts = (pick.get('year', pick.get('season')), pick.get('round'), pick.get('original_roster_id'))
    return parts if all(type(part) is int and part > 0 for part in parts) else None


def watchlist(data, roster_id):
    league = data.get('league') or {}
    league_id = str(league.get('league_id') or '')
    season = str(league.get('season') or '')
    if not league_id or not season.isdecimal() or str(data.get('season', season)) != season:
        return {}
    through = completed_regular_week(league)
    teams = team_name_map(data)
    rows = {}
    conflicts = set()
    for pick in data.get('pick_ledger') or ():
        key = pick_key(pick)
        owner = pick.get('current_owner_id')
        if (not key or key[0] < int(season)
                or pick.get('league_id') not in (None, league_id) or key[2] not in teams or owner not in teams):
            continue
        if key in rows and pick != rows[key]:
            conflicts.add(key)
        rows.setdefault(key, pick)
    relevant = {key: pick for key, pick in rows.items()
                if key not in conflicts and (pick['current_owner_id'] == roster_id or key[2] == roster_id)}
    if not relevant:
        return {}
    comparison = reconstructed_movement(data, standings_order(data))
    watched = {}
    for key, pick in relevant.items():
        note, prior = _change(pick, league_id, season, through, comparison)
        owner = pick['current_owner_id']
        watched[key] = {**pick, 'original_team': teams[key[2]] or f'Franchise {key[2]}',
                        'current_owner': teams[owner] or f'Franchise {owner}', 'watch_change': note,
                        'previous_tier': prior, 'tier_comparison_through': through if prior else None}
    return watched


def _change(pick, league_id, season, through, comparison):
    if pick.get('exact_slot_established'):
        return 'Sleeper has confirmed the slot. An earlier confirmed slot is not retained for comparison.', None
    evidence = pick.get('range_evidence') or {}
    if not through:
        return 'Two confirmed regular-season standings weeks are needed to compare this pick.', None
    basis = f'{season} standings through Week {through}'
    if (pick.get('range_method') != STANDINGS_METHOD or not pick.get('range_supported')
            or evidence.get('concept') != 'sleeper_standings_thirds' or evidence.get('basis') != basis):
        return 'Previous-week tier comparison needs a verified current standings estimate.', None
    if comparison.get('through_week') != through:
        if comparison.get('placements'):
            return 'The latest verified completed regular-season week does not match this estimate.', None
        return (comparison.get('reason') or 'A previous completed week could not be verified.').removeprefix(
            'Standings movement unavailable: '), None
    first, last = (comparison.get('placements') or {}).get(pick['original_roster_id'], (None, None))
    prior = assess_pick_range({**pick, 'range_evidence': {**evidence, 'first_rank': first, 'last_rank': last,
                                                        'basis': f'{season} standings through Week {through - 1}'}},
                              league_id=league_id)
    if not prior['range_supported']:
        return f'Week {through - 1}: {prior["pick_tier_label"]}', None
    before, now = prior['projected_range'].title(), pick['projected_range'].title()
    if before == now:
        return f'Tier unchanged since completed Week {through - 1}: {now} estimate.', before
    return f'Tier estimate: {before} → {now} since completed Week {through - 1}.', before

def home_pick_movement(data, roster_id, path, *, now=None):
    from services.attention_changes import pick_changes
    from src.core.historical_memory.graph import canonical_pick_id

    watched = watchlist(data, roster_id)
    events, _ = pick_changes(data, roster_id, path, now=now, watched=watched) if watched else ([], None)
    slots = {event['reference']: event for event in events
             if event['qualifies'] and event['reason'] == 'EXACT_SLOT_ESTABLISHED'}
    result = []
    league = str((data.get('league') or {}).get('league_id') or '')
    import json
    for (year, round_number, original), pick in watched.items():
        basis = pick.get('previous_tier')
        current = (pick.get('projected_range') or '').title()
        key = 'pick_range_history/' + json.dumps([league, year, round_number, original], separators=(',', ':'))
        exact = slots.get(key)
        if exact:
            old = exact['prior']
            basis = old.get('exact_slot') or (
                old['projected_range'].title() + ' estimate' if old.get('projected_range') in {'EARLY', 'MID', 'LATE'}
                and old.get('range_method') == pick.get('range_method')
                else 'Slot unconfirmed')
            change = f'{basis} → confirmed slot {pick["exact_slot"]}'
        elif basis and current and basis != current:
            change = pick['watch_change']
        else:
            continue
        result.append({'identity': canonical_pick_id(year, round_number, original),
                       'label': f'{year} Round {round_number} · {pick["original_team"]}',
                       'holder': pick['current_owner'], 'change': change, 'confirmed': bool(exact)})
    return sorted(result, key=lambda row: (not row['confirmed'], row['identity']))[:3]
