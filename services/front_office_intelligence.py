"""Application-facing Front Office Intelligence views."""
from __future__ import annotations

from src.core.intelligence.trade_window import trade_window_reason

from dataclasses import replace
from datetime import datetime, timezone
from typing import Any

from config import LEAGUE_ID
from src.core.intelligence import intelligence_orchestrator
from src.core.historical_memory.read_model import historical_graph
from src.core.history_context import canonical_history_store
from services.fois import fois_service
from src.core.fois.models import FOIS_MODEL_VERSION
from src.core.fois.category_findings import current_category_fields, earlier_assessment
from src.platform.league_context import current_league_context
from src.core.fois.identity import canonical_league_identity, identity_from_team


def prepared_lineup_coverage(data, roster_id):
    """Use the same admitted before-trade lineup and backup facts as Trade."""
    from services.lineup_coverage import missing_cover
    from src.core.intelligence.roster_diagnostics import _projection_service
    from src.core.intelligence.team_strength import compatible_profile
    from src.core.projection_intelligence.service import projection_row_compatible

    reader = _projection_service(data)
    pinned = reader.snapshot() or {}
    prepared = compatible_profile(data, pinned)
    if not prepared:
        return None
    team = next((team for team in data.get('teams', []) if team['roster_id'] == roster_id), {})
    identities = {str(p.get('id') or p.get('player_id')): p.get('full_name') or p.get('name')
                  for p in team.get('players', [])}
    weekly = (prepared['teams'].get(str(roster_id)) or {}).get('weekly') or {}
    coverage = []
    for week, row in sorted(weekly.items(), key=lambda item: int(item[0])):
        week = int(week)
        expected = pinned.get('projection_snapshot_id') if week == pinned.get('week') else (
            pinned.get('horizon_snapshot_ids') or {}).get(str(week))
        slots = (row.get('coverage') or {}).get('unsupported_slots') or []
        reserve = row.get('reserve_capacity') or {}
        qualification = reserve.get('qualification') or {}
        missing = [pid for pid in reserve.get('missing_player_ids') or [] if pid in identities]
        compatible = bool(expected and row.get('projection_snapshot_id') == expected
                          and qualification.get('projection_snapshot_id') == expected
                          and qualification.get('scoring_profile_id') == pinned.get('scoring_profile_id'))
        values = {}
        if compatible and missing:
            leaf = reader.week_snapshot(week, generation_snapshot=pinned) or {}
            if (leaf.get('projection_snapshot_id') == expected and leaf.get('league_id') == pinned.get('league_id')
                    and leaf.get('season') == pinned.get('season') and leaf.get('week') == week
                    and leaf.get('scoring_profile_id') == pinned.get('scoring_profile_id')):
                published = leaf.get('players') or {}
                values = {pid: {**published[pid], 'compatible': projection_row_compatible(leaf, pid, published[pid])}
                          for pid in missing if pid in published}
        reserve_slots = reserve.get('unsupported_slots') or []
        coverage.append({
            'week': week, 'compatible': compatible, 'starting_slots': slots if compatible else [],
            'reserve_slots': reserve_slots if compatible else [],
            'known_subtotal': reserve.get('known_subtotal') if compatible else None,
            'covered': reserve.get('supported_slots') if compatible else None,
            'complete': compatible and qualification.get('calculation_supported') is True,
            'state': qualification.get('conclusion_state') if compatible else None,
            'observed': [clock for clock in qualification.get('source_timestamps') or [] if clock] if compatible else [],
            'gaps': list(missing_cover(missing, values, identities, list(dict.fromkeys(slots + reserve_slots)))) if compatible else [],
        })
    return {'week': pinned['week'], 'weeks': coverage}



def _projected_backup_positions(diagnostic, snapshot, *, now):
    """Read existing disjoint reserve assignments, preserving partial coverage."""
    from src.core.projection_intelligence.sleeper_provider import freshness_state

    if (not diagnostic or not snapshot
            or diagnostic.get('projection_generation') != snapshot.get('projection_snapshot_id')
            or not (evidence := diagnostic.get('evidence') or {}).get('calculation_supported')
            or (evidence.get('refresh') or {}).get('retained_publication')):
        return set()
    values = snapshot.get('players') or {}
    players = set()
    for row in diagnostic.get('eligibility') or ():
        pid = row['player_id']
        value = values.get(pid) or {}
        if (not row['excluded'] and row['status'] == 'active'
                and value.get('source_freshness') in (None, 'Fresh')
                and freshness_state(value.get('source_timestamp'), now=now) == 'Fresh'):
            players.add(pid)
    return {pos for pos, row in (diagnostic.get('positions') or {}).items()
            if players.intersection(row.get('disjoint_reserve_ids') or ())}

def build_front_office_center(data: dict[str, Any], roster_id: int | None = None, *, strategy_cookie: str | None = None) -> dict[str, Any]:
    teams = data.get("teams") or []
    if not teams:
        raise ValueError("No Front Office is available.")
    valid_ids = {int(team.get("roster_id") or 0) for team in teams}
    from services.strategy_session import selected_strategy
    from src.platform.account_context import current_account

    league_id = str((data.get("league") or {}).get("league_id") or LEAGUE_ID)
    account = current_account()
    membership = account.membership if account else None
    owned = membership.roster_id if membership and membership.league_id == league_id else None
    selected = roster_id if roster_id in valid_ids else owned if owned in valid_ids else min(valid_ids)
    controlled = owned == selected
    from services.trade_workspace_context import workspace_binding
    goal = selected_strategy(strategy_cookie, league_id, selected) if controlled else ''
    intelligence = intelligence_orchestrator.analyze(
        data, selected, {'strategy': goal} if goal else None, include_trade_opportunities=False,
    )
    model = intelligence.front_office_model
    reports = model.reports
    now = datetime.now(timezone.utc)
    snapshot = intelligence.context.projection_snapshot
    backup_positions = {rid: _projected_backup_positions(report.decision.diagnostics, snapshot, now=now)
                        for rid, report in reports.items()}
    partners = []
    for key in reports:
        if key == selected:
            continue
        pair = model.compatibility(selected, key)
        partners.append(replace(pair,
            first_leads=tuple(pos for pos in pair.first_needs
                              if pos not in pair.first_matches and pos in backup_positions[pair.second_roster_id]),
            second_leads=tuple(pos for pos in pair.second_needs
                               if pos not in pair.second_matches and pos in backup_positions[pair.first_roster_id])))
    partners.sort(key=lambda pair: (
        -(bool(pair.first_matches or pair.first_leads) and bool(pair.second_matches or pair.second_leads)),
        -len(pair.first_matches) - len(pair.second_matches),
        -len(pair.first_leads) - len(pair.second_leads),
        reports[pair.second_roster_id if pair.first_roster_id == selected else pair.first_roster_id].team_name.casefold(),
        pair.first_roster_id, pair.second_roster_id,
    ))
    graph = historical_graph(canonical_history_store, league_id, data)
    histories = {str(selected): graph.franchise_history(str(selected))}
    selected_team = next((row for row in teams if int(row.get("roster_id") or 0) == selected), {})
    identity = identity_from_team(
        canonical_league_identity(data.get("league") or {}), selected_team,
    )
    gm_id = identity.gm_id if identity.owner_id is not None else None
    fois_score = (
        fois_service.repository.score_for_gm(league_id, gm_id, FOIS_MODEL_VERSION)
        if gm_id else None
    )
    context = current_league_context()
    ready = context is None or (context.league_id == league_id and context.fois_state == "ready")
    weekly_action = weekly_gap = None
    from src.core.intelligence.league_clock import saved_week

    stale = saved_week(data)
    if controlled and not stale:
        from services.front_office_brief import prepared_first_action, select_insights, weekly_evidence_gap
        from src.core.intelligence.roster_diagnostics import _projection_service
        from src.core.intelligence.team_strength import compatible_profile

        reader = _projection_service(data)
        profile = compatible_profile(data, snapshot)
        diagnostic = reports[selected].decision.diagnostics
        weekly_gap = weekly_evidence_gap(diagnostic, data.get('week'))
        facts = {'roster_id': selected, 'strategy': goal, 'week': data.get('week'),
                 'league_name': (data.get('league') or {}).get('name') or 'Selected league',
                 'diagnostics': {'teams': {str(selected): diagnostic}}, 'strength': profile}
        findings = select_insights(facts, (), ())
        weekly_action = prepared_first_action(data, selected, profile, reader, findings)
    from services.planning_activity import events, patterns
    from src.core.intelligence.league_scope import scoped_evidence
    from src.core.gm_behavioral_intelligence.negotiation import quarterback_format, repeated_patterns

    slots = quarterback_format(data.get("roster_positions") or (data.get("league") or {}).get("roster_positions"))
    manager_tendencies = {
        rid: repeated_patterns(row, as_of=now.date(), quarterback_format=slots).describe()
        for rid, row in scoped_evidence(data, "gm_behavioral_intelligence").rows.items()
    }
    activity = events(data) if data.get('league', {}).get('league_id') and data['league'].get('season') else None
    return {
        "observed": getattr(getattr(intelligence, 'league', None), 'observed_behavior', None),
        "manager_trade_tendencies": manager_tendencies,
        "patterns": {i: patterns(data, activity, i) for i in reports} if activity else {},
        "active": reports[selected],
        "weekly_action": weekly_action,
        "weekly_gap": weekly_gap,
        "week": data.get("week"),
        "lineup_coverage": prepared_lineup_coverage(data, selected),
        "reports": tuple(reports[key] for key in sorted(reports)),
        "compatibilities": tuple(partners),
        "closed_trade_window": trade_window_reason(data.get("league") or {}, data.get("week")),
        "partner_search_league": league_id if controlled and not stale else None,
        "partner_search_binding": workspace_binding(league_id, selected) if controlled else None,
        "partner_search_strategy": goal,
        "relationships": tuple({
            "first_roster_id": edge.first_roster_id, "second_roster_id": edge.second_roster_id,
            "bilateral_trades": edge.bilateral_trades,
            "compatibility_score": model.compatibility(edge.first_roster_id, edge.second_roster_id).discovery_score,
        } for edge in model.relationships),
        "unified_recommendation": intelligence.recommendation,
        "brain": intelligence.brain,
        "brain_recommendation": intelligence.brain_decision,
        "decision_confidence": intelligence.brain_decision.confidence,
        "historical_contract_version": histories[next(iter(histories))]["schema_version"] if histories else None,
        "franchise_histories": histories,
        "fois": ({
            "gm_id": fois_score.gm_id,
            "gm_name": fois_score.gm_name,
            "executive_score": fois_score.overall_score,
            "grade": fois_score.overall_letter_grade,
            "confidence": fois_score.confidence,
            **current_category_fields(fois_score, current_source=ready),
            "evidence_state": "retained_not_revalidated"
                if earlier_assessment(fois_score, current_source=ready) else fois_score.evidence_state,
            "generated_at": fois_score.generated_at,
            "management_momentum": fois_score.management_momentum,
            "snapshot_id": fois_score.score_key,
            "model_version": fois_score.model_version,
        } if fois_score else {
            "evidence_state": "unavailable",
            "reason": "No persisted FOIS executive snapshot is available.",
        }),
    }
