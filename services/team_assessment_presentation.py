"""Present one prepared diagnostic publication; never solve or prepare on reads."""
MODEL_NOTE = ('DTOS shows lineup strength, depth, Market value and future outlook separately. '
              'It does not yet calculate a validated overall team grade.')


def prepared_comparison(data, snapshot=None):
    from src.core.intelligence.roster_diagnostics import prepared_diagnostics
    # The existing reader keys by current eligibility, scoring and publication,
    # and reapplies clock/failed-refresh qualification without solving a lineup.
    diagnostic = prepared_diagnostics(data, snapshot)
    if diagnostic is None:
        return None
    from src.core.intelligence.roster_diagnostics import BENCH_SLOTS
    slots = data.get('roster_positions') or (data.get('league') or {}).get('roster_positions') or []
    return {**diagnostic, 'required_slot_count': sum(str(slot).upper() not in BENCH_SLOTS for slot in slots)}


def weekly_comparison(card, week, *, compact=False, diagnostics=None, summary=None):
    gap = (f'Week {week} projected lineup comparison needs compatible current availability, '
           'league, week and scoring evidence. A matching prepared comparison is not available.')
    short_gap = f'Week {week} · Comparison pending: current availability and source evidence need matching preparation.'
    if (not diagnostics or diagnostics.get('league_id') != getattr(card, 'league_id', None)
            or diagnostics.get('week') != week or not diagnostics.get('projection_generation')):
        return short_gap if compact else gap
    teams = diagnostics.get('teams') or {}
    row = teams.get(str(getattr(card, 'roster_id', ''))) or {}
    qualification = row.get('evidence') or {}
    # All displayed numbers, including the population and rank, belong to this
    # one diagnostic publication, never to a saved horizon or a different card.
    points = row.get('optimal_points')
    supported = [r['optimal_points'] for r in teams.values()
                 if r.get('optimal_points') is not None and (r.get('evidence') or {}).get('calculation_supported')]
    expected = diagnostics['required_slot_count']
    covered = len(row.get('optimal_ids') or [])
    if points is None or not qualification.get('calculation_supported'):
        reasons = list(dict.fromkeys([*(row.get('lineup_limitations') or []),
                                      *(qualification.get('limitations') or [])]))
        if 'optimal_ids' in row and expected > 0 and covered < expected:
            # A solved partial assignment is evidence, not a missing publication.
            # Never turn its supported subtotal into a complete lineup total.
            prefix = 'Provisional · ' if (qualification.get('retained')
                or (qualification.get('refresh') or {}).get('retained_publication')
                or qualification.get('conclusion_state') == 'provisional') else ''
            counts = f'{covered}/{expected} slots covered; {len(supported)} of {len(teams)} league teams comparable.'
            if compact:
                return f'{prefix}Week {week} · Incomplete lineup · {counts}'
            return (f'{prefix}Week {week} projected lineup comparison is prepared but the legal lineup is incomplete: '
                    + counts + ' A complete points total and rank are withheld because not all required starting slots have supported eligible projections.'
                    + (' ' + ' '.join(reasons) if reasons else ''))
        return short_gap if compact else gap + (' ' + ' '.join(reasons) if reasons else '')
    rank = 1 + sum(value > points for value in supported)
    provisional = qualification.get('conclusion_state') != 'current'
    if summary is not None:
        summary.update(points=points, rank=rank, count=len(supported), covered=covered,
                       expected=expected, provisional=provisional)
    qualifier = 'Provisional · ' if provisional else ''
    reason = ' '.join(qualification.get('limitations') or []) if provisional else ''
    if provisional and not reason:
        reason = 'Availability or source support remains qualified; this is not a freshly verified team verdict.'
    if compact:
        return (f'{qualifier}Week {week} optimal lineup · {points:.2f} projected points · {covered}/{expected} slots · '
                f'#{rank} of {len(supported)} comparable teams ({len(teams)} total).')
    return (f'{qualifier}Week {week} projected optimal lineup: {points:.2f} points; '
            f'{covered}/{expected} slots covered; #{rank} among {len(supported)} comparable teams; '
            f'{len(supported)} of {len(teams)} league teams comparable. '
            'This compares analytical lineups, not submitted Sleeper starters or overall franchise quality.'
            + (' ' + reason if reason else ''))


def positional_display_rows(team):
    """Qualify existing positional claims for display, without altering Trade facts.

    Recovery flags remain a separate prepared presentation family. This reader
    only combines qualifications when displaying existing classified findings.
    """
    positions = team.get('positions') or {}
    if 'presentation_positions' not in team:
        return positions
    scopes = team.get('presentation_positions') or {}
    result = {}
    for pos, row in positions.items():
        scope = scopes.get(pos) or {}
        old_state = row.get('conclusion_state')
        scope_state = scope.get('conclusion_state')
        # Existing local absence scenarios do not depend on the peer reference.
        # Comparative needs, quality/depth and recipient opportunities do.
        comparative = bool(row.get('starter_need') or row.get('quality_depth_need')
                           or row.get('surplus_assets')
                           or (row.get('strength') and not row.get('resilience_need')))
        state = ('unavailable' if not scope.get('comparisons_supported')
                 or old_state not in {'current', 'provisional'}
                 or scope_state not in {'current', 'provisional'} else
                 'current' if old_state == scope_state == 'current' else 'provisional')
        if not comparative:
            own_ids = {e.get('player_id') for e in team.get('eligibility') or []}
            blockers = (scope.get('dependency_scope') or {}).get('blockers') or []
            own_blockers = [gap for gap in blockers if not own_ids or gap.get('player_id') in own_ids]
            state = (old_state if not own_blockers and scope_state in {'current', 'provisional'}
                     else 'unavailable')
        evidence = row.get('evidence') or {}
        limits = [*(evidence.get('limitations') or []), *(scope.get('source_limitations') or [])]
        if (scope.get('dependency_scope') or {}).get('unknown_availability'):
            limits.append('Availability is unknown for a player used in the league-reference comparison; projected scenarios are not confirmed participation.')
        result[pos] = {**row, 'conclusion_state': state,
                       'evidence': {**evidence, 'conclusion_state': state,
                                    'limitations': list(dict.fromkeys(limits))}}
    return result
