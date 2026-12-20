"""Proposal-local roster simulation over a single accepted projection generation."""
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal

from src.core.intelligence.team_strength import _horizon, next_weeks, compatible_profile, canonical_rosters, prepare_team_strength
from src.core.trade_intelligence.actionable_week import resolve_weeks
from src.core.trade_intelligence.roster_space import capacity_evidence


class PinnedProjectionReader:
    def __init__(self, service, snapshot):
        self.service = service
        self.pinned = snapshot

    def snapshot(self):
        return self.pinned

    def week_snapshot(self, week, *, generation_snapshot):
        return self.service.week_snapshot(week, generation_snapshot=self.pinned)


def _delta(before, after):
    if before is None or after is None:
        return None
    return float(Decimal(str(after)) - Decimal(str(before)))


def evaluate_horizon_impact(data, proposal, service):
    """No source refresh, ownership writes, profile publication or history saves.

    An incoming player is hypothetically active, not silently placed on IR/taxi.
    Roster capacity/executability remains a separate legality dimension.
    """
    snapshot = service.snapshot()
    prepared = compatible_profile(data, snapshot)
    now = getattr(service, 'timing_observed_at', None) or datetime.now(timezone.utc)
    def unavailable(reason):
        timing = resolve_weeks(data, proposal, prepared, {}, service, now=now)
        return {'availability': 'unavailable', 'reason_codes': [reason], 'timing': timing}

    if prepared is None:
        return unavailable('COMPATIBLE_TEAM_STRENGTH_UNAVAILABLE')
    from src.core.intelligence.roster_diagnostics import _bounded, _qualification
    slots = tuple(str(slot).upper() for slot in data['league']['roster_positions'])
    pools = {str(team['roster_id']): team.get('players') or [] for team in data.get('teams') or []}
    if not _bounded(slots, pools) or not _qualification(data, snapshot, slots)['calculation_supported']:
        return {'availability': 'unavailable', 'reason_codes': ['SUPPORTED_BOUNDED_LINEUP_EVIDENCE_UNAVAILABLE']}
    rosters = {str(row['roster_id']): row for row in canonical_rosters(data)}
    active, partner = str(proposal.active_roster_id), str(proposal.partner_roster_id)
    if active == partner or active not in rosters or partner not in rosters:
        return {'availability': 'unavailable', 'reason_codes': ['INVALID_BILATERAL_ROSTERS']}
    sent = [a.asset_id.removeprefix('player:') for a in proposal.assets_sent if a.kind == 'player']
    received = [a.asset_id.removeprefix('player:') for a in proposal.assets_received if a.kind == 'player']
    if (len(set(sent + received)) != len(sent + received)
            or not set(sent).issubset(rosters[active]['players'])
            or not set(received).issubset(rosters[partner]['players'])):
        return {'availability': 'unavailable', 'reason_codes': ['PLAYER_OWNERSHIP_MISMATCH']}
    before = [deepcopy(rosters[rid]) for rid in (active, partner)]
    after = deepcopy(before)
    for row, outgoing, incoming in zip(after, (sent, received), (received, sent)):
        for field in ('players', 'starters', 'reserve', 'taxi'):
            row[field] = [pid for pid in row[field] if pid not in outgoing]
        row['players'].extend(incoming)
    # Reconstruct only retained supported bye references, not an inferred bye
    # from a missing/zero projection. No new global evidence read is required.
    byes = {pid: int(week) for team in prepared['teams'].values()
            for week, row in team['weekly'].items() for pid in row['known_bye_player_ids']}
    bye = ({'season': prepared['season'], 'reference': prepared['bye_evidence_reference'],
            'player_weeks': byes} if prepared.get('bye_evidence_reference') else None)
    reader = PinnedProjectionReader(service, snapshot)
    common = dict(league_id=prepared['league_id'], season=prepared['season'],
                  current_week=prepared['current_week'], next_n=prepared['next_n'],
                  roster_positions=data['league']['roster_positions'],
                  regular_season_weeks=prepared['calendar']['regular_season_weeks'],
                  playoff_rounds=prepared['playoff_round_weeks'],
                  calendar_reference=prepared['calendar_reference'], bye_evidence=bye)
    # Compatibility already proves the canonical pre-trade roster/generation.
    # Reuse its accepted lineups rather than solving identical assignments on
    # every proposal. Copy the derived view so callers cannot mutate the cache.
    pre = {'teams': {rid: deepcopy(prepared['teams'][rid]) for rid in (active, partner)}}
    post = prepare_team_strength(reader, rosters=after,
        lineup_solver=getattr(service, 'lineup_solver', None), **common)
    roster_ids = {'active': active, 'partner': partner}
    weekly = {side: {week: {'pre': row, 'post': post['teams'][rid]['weekly'][week],
                           'delta': _delta(row['optimal']['projected_points'],
                                          post['teams'][rid]['weekly'][week]['optimal']['projected_points'])}
                     for week, row in pre['teams'][rid]['weekly'].items()}
              for side, rid in roster_ids.items()}
    timing = resolve_weeks(data, proposal, prepared, weekly, service, now=now)
    sides = {}
    for label, rid in (('active', active), ('partner', partner)):
        pre_team, post_team = pre['teams'][rid], post['teams'][rid]
        ordinal = 0 if label == 'active' else 1
        selected = timing['sides'].get(label, {}).get('week', prepared['current_week'])
        pre_horizons, post_horizons = pre_team['horizons'], post_team['horizons']
        context_week = None
        if selected != prepared['current_week']:
            context_week = weekly[label].get(prepared['current_week'])
            requested = {name: tuple(w for w in horizon['weeks_requested'] if w >= selected)
                         if selected is not None and horizon['weeks_requested'] is not None else None
                         for name, horizon in pre_horizons.items()}
            requested['current_week'] = (selected,) if selected is not None else None
            if selected is not None:
                requested['next_n'] = next_weeks(selected, prepared['next_n'],
                                                 prepared['calendar']['regular_season_weeks'],
                                                 prepared['playoff_round_weeks'])
            pre_horizons = {name: _horizon(weeks, pre_team['weekly']) for name, weeks in requested.items()}
            post_horizons = {name: _horizon(weeks, post_team['weekly']) for name, weeks in requested.items()}
            weekly[label] = {week: row for week, row in weekly[label].items()
                             if selected is not None and week >= selected}
        sides[label] = {
            'roster_id': rid,
            'roster_capacity': capacity_evidence(before[ordinal], after[ordinal], data['league']['roster_positions']),
            'horizons': {name: {
                'pre_total': horizon['total'], 'post_total': post_horizons[name]['total'],
                'delta': _delta(horizon['total'], post_horizons[name]['total']),
                'weeks_requested': horizon['weeks_requested'],
                'pre_supported_weeks': horizon['weeks_supported'],
                'post_supported_weeks': post_horizons[name]['weeks_supported'],
                'availability': ('not_applicable' if horizon['availability'] == 'not_applicable'
                                 and post_horizons[name]['availability'] == 'not_applicable'
                                 else 'complete' if horizon['availability'] == post_horizons[name]['availability'] == 'complete'
                                 else 'partial_or_unavailable'),
            } for name, horizon in pre_horizons.items()},
            'weekly': weekly[label],
        }
        if context_week is not None:
            # Earlier points do not take part in the verdict or package ranking.
            snapshot_id = (snapshot or {}).get('projection_snapshot_id')
            if snapshot_id and all(context_week[phase].get('projection_snapshot_id') == snapshot_id
                                   for phase in ('pre', 'post')):
                timing['sides'][label]['earlier_context_delta'] = context_week['delta']
        for horizon in sides[label]['horizons'].values():
            comparable = {week: sides[label]['weekly'][week]['delta']
                          for week in horizon['weeks_requested'] or []
                          if week in sides[label]['weekly'] and sides[label]['weekly'][week]['delta'] is not None}
            horizon['comparable_weeks'] = list(comparable)
            horizon['supported_week_delta_subtotal'] = (
                float(sum((Decimal(str(delta)) for delta in comparable.values()), Decimal(0)))
                if comparable else None)
            horizon['subtotal_meaning'] = 'comparable supported weeks only; not a complete horizon projection'
    return {'availability': 'supported', 'sides': sides,
            'timing': timing,
            'comparison': 'pre_trade_optimal_vs_post_trade_optimal',
            'projection_generation': prepared['projection_generation'],
            'season': prepared['season'], 'current_week': prepared['current_week'],
            'scoring_profile_id': snapshot.get('scoring_profile_id'),
            'team_strength_generation': prepared['semantic_generation'],
            'methodology': prepared['methodology_version'], 'league_id': prepared['league_id'],
            'hypothetical_only': True, 'canonical_mutations': 0, 'durable_writes': 0,
            'reason_codes': []}
