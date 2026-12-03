"""Application-facing Front Office Intelligence views."""
from __future__ import annotations

from typing import Any

from config import LEAGUE_ID
from src.core.intelligence import intelligence_orchestrator
from src.core.historical_memory.read_model import historical_graph
from src.core.history_context import canonical_history_store
from services.fois import fois_service
from src.core.fois.models import FOIS_MODEL_VERSION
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
    partners = [model.compatibility(selected, key) for key in reports if key != selected]
    partners.sort(key=lambda pair: (
        -len(pair.first_matches) - len(pair.second_matches),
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
    return {
        "active": reports[selected],
        "lineup_coverage": prepared_lineup_coverage(data, selected),
        "reports": tuple(reports[key] for key in sorted(reports)),
        "compatibilities": tuple(partners),
        "partner_search_league": league_id if controlled else None,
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
            "strongest_category": fois_score.strongest_category,
            "weakest_category": fois_score.weakest_category,
            "management_momentum": fois_score.management_momentum,
            "snapshot_id": fois_score.score_key,
            "model_version": fois_score.model_version,
        } if fois_score else {
            "evidence_state": "unavailable",
            "reason": "No persisted FOIS executive snapshot is available.",
        }),
    }
