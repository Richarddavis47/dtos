"""Read-only player/week presentation over one published projection horizon."""
from services.player_week_evidence import (
    PROJECTION_GAPS, current_availability_week, known_byes, participation, player_projection,
)
from src.core.intelligence.team_strength import compatible_profile
from types import SimpleNamespace


def player_projection_views(data: dict, player_ids, service, week: int | None = None) -> dict:
    """Pin/read once for an entire compact-card list, not once per card."""
    pinned = service.snapshot() if service is not None else None
    cache = {}
    def read(selected, **kwargs):
        if selected not in cache:
            cache[selected] = service.week_snapshot(selected, generation_snapshot=pinned)
        return cache[selected]
    reader = SimpleNamespace(snapshot=lambda: pinned, week_snapshot=read)
    selected = week if week is not None else int(data.get('week') or 1)
    byes = set(known_byes(compatible_profile(data, pinned) or {}, selected))
    return {str(pid): player_projection_view(data, str(pid), reader, selected,
                                            bye_ids=byes) for pid in player_ids}


def player_projection_view(data: dict, player_id: str, service, week: int | None = None,
                           *, bye_ids=None) -> dict:
    league = data.get('league') or {}
    selected = week if week is not None else int(data.get('week') or 1)
    result = {'player_id': player_id, 'league_id': str(league.get('league_id') or ''), 'season': league.get('season'), 'week': selected, 'weeks': [], 'value': None,
              'display': 'Unavailable', 'availability': 'unavailable', 'generation': None,
              'confidence': None, 'gap_label': 'No prepared Sleeper projection',
              'reason': 'Weekly projections have not been prepared for this league and scoring setup. Check the league refresh status, then retry.'}
    pinned = service.snapshot() if service is not None else None
    scoring = data.get('scoring_settings') or league.get('scoring_settings') or {}
    if not (pinned and str(pinned.get('league_id')) == str(league.get('league_id'))
            and str(pinned.get('season')) == str(league.get('season'))
            and pinned.get('scoring_settings', {}) == scoring and pinned.get('horizon_generation')):
        return result
    if bye_ids is None:
        bye_ids = set(known_byes(compatible_profile(data, pinned) or {}, selected))
    current = current_availability_week(data, selected)
    on_bye = selected >= int(data.get('week') or 1) and str(player_id) in bye_ids
    _, label, note = participation({}, selected, on_bye=on_bye, current=current)
    result.update(participation_label=label, participation_note=note)
    manifest = pinned.get('horizon_snapshot_ids') or {}
    result['weeks'] = sorted(int(w) for w in manifest if str(w).isdecimal() and 1 <= int(w) <= 18)
    result['generation'] = pinned['horizon_generation']
    if str(selected) not in manifest:
        result['reason'] = 'No prepared Sleeper projection covers this selected week. Choose an available week or retry after the league refresh.'
        return result
    snapshot = service.week_snapshot(selected, generation_snapshot=pinned)
    if not (snapshot and snapshot.get('horizon_generation') == pinned['horizon_generation']
            and snapshot.get('week') == selected and snapshot.get('league_id') == pinned.get('league_id')
            and snapshot.get('season') == pinned.get('season')
            and snapshot.get('scoring_profile_id') == pinned.get('scoring_profile_id')
            and snapshot.get('scoring_settings', {}) == scoring):
        result['reason'] = 'The weekly projection update does not match the current league snapshot. Retry after the league refresh; no older projection was substituted.'
        return result
    value, row, gap = player_projection(snapshot, str(player_id))
    _, label, note = participation(row, selected, on_bye=on_bye, current=current)
    result.update(participation_label=label, participation_note=note)
    positions = row.get('fantasy_positions')
    if isinstance(positions, list) and len(positions) > 1:
        result['eligibility_note'] = 'Sleeper fantasy eligibility: ' + ' / '.join(positions) + '. League slot rules determine lineup use.'
    result.update(value=value, snapshot_id=snapshot.get('projection_snapshot_id'),
                  confidence=row.get('projection_confidence'))
    if value is not None:
        # The source adapter owns numeric/display semantics. No scoring or
        # screen-specific rounding is performed here.
        display = row.get('sleeper_web_display_projection')
        result.update(display=str(display) if display is not None else str(value),
                      availability='available', reason=None,
                      display_reason=None if display is not None else row.get('display_reason') or 'Canonical league-scored Sleeper statistics; exact Sleeper display replay is unverified.')
    else:
        result['reason'] = PROJECTION_GAPS[gap]
        result['gap_label'] = ('Projection does not match' if gap == 'conflict' else 'No usable Sleeper projection')
    return result
