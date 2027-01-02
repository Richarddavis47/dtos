"""Application-facing Trade Intelligence view assembly."""
from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any
from hashlib import sha256
import json
from time import perf_counter
from src.platform.trade_execution import trade_checkpoint
from services.trade_search_policy import package_identity_order

from src.core.intelligence import AssetContext, TradeAsset, TradeEvidenceContext, TradeProposal, apply_positional_ranks, build_asset_pool, build_league_model, build_trade_evidence_context, evaluate_bilateral, generate_proposals, package_blocks_recommendation
from src.core.valuation.calibration import cached_market_facts
from src.core.player_ownership import PlayerOwnershipIndex, targeted_player_action
from services.trade_cheaper_repair import (
    REPAIR_EVALUATION_BUDGET, REPAIR_OPTION_LIMIT, cheaper_phase,
    market_cost, no_cheaper_reason, repair_family,
)


class RepairMode(StrEnum):
    """Canonical, mutually exclusive Trade Center repair modes."""

    MAKE_THIS_TRADE_WORK = "MAKE_THIS_TRADE_WORK"
    ALTERNATIVE_CONSTRUCTION = "ALTERNATIVE_CONSTRUCTION"
    ALTERNATIVE_TARGET = "ALTERNATIVE_TARGET"
    BETTER_OFFER = "BETTER_OFFER"
    WALK_AWAY = "WALK_AWAY"


_REPAIR_MODE_ALIASES = {
    "make this trade work": RepairMode.MAKE_THIS_TRADE_WORK,
    "make_this_trade_work": RepairMode.MAKE_THIS_TRADE_WORK,
    "alternative construction": RepairMode.ALTERNATIVE_CONSTRUCTION,
    "alternative_construction": RepairMode.ALTERNATIVE_CONSTRUCTION,
    "alternative target": RepairMode.ALTERNATIVE_TARGET,
    "alternative_target": RepairMode.ALTERNATIVE_TARGET,
    "better_offer": RepairMode.BETTER_OFFER,
    "walk_away": RepairMode.WALK_AWAY,
}


class ManagerContextRequired(ValueError):
    """Raised when a league is known but the controlled franchise is not."""


class TradeInputError(ValueError):
    """Expected proposal rejection, distinct from an intelligence failure."""

    def __init__(self, code: str, message: str, assets: tuple[str, ...] = ()):
        super().__init__(message)
        self.code, self.assets = code, assets


def validate_targeted_player_action(data: dict, asset_id: str, active_id: int, workflow: str) -> dict | None:
    ownership = targeted_player_action(data, asset_id, active_id)
    required = "SHOP_ASSET" if workflow == "shop" else "TRADE_FOR"
    if ownership is not None and required not in ownership["actions"]:
        reason = ownership["reason"] or ("Shop Asset requires a player on My Team." if workflow == "shop" else "Trade For requires a player owned by another franchise.")
        raise TradeInputError("player_action_unavailable", f'{ownership["label"]}. {reason}', (asset_id,))
    return ownership


def validate_trade_ownership(workspace: dict, payload: dict) -> None:
    active, partner = int(payload.get("active_roster_id") or 0), int(payload.get("partner_roster_id") or 0)
    pools = workspace["pools"]
    if active not in pools or partner not in pools or active == partner:
        raise TradeInputError("legality_rejected", "Choose two distinct franchises in this league.")
    for field in ("assets_sent", "assets_received"):
        values = payload.get(field)
        if not isinstance(values, (list, tuple)) or any(not isinstance(value, str) or not value for value in values):
            raise TradeInputError("invalid_proposal", "Select assets using the current trade workspace.")
    sent, received = tuple(payload["assets_sent"]), tuple(payload["assets_received"])
    if not sent or not received:
        raise TradeInputError("legality_rejected", "Select at least one asset on each side.")
    if len(set((*sent, *received))) != len(sent) + len(received):
        raise TradeInputError("duplicate_asset", "An asset cannot appear twice or on both sides.")
    assets = {a.asset_id: a for pool in pools.values() for a in pool}
    missing = tuple(str(i) for i in (*sent, *received) if i not in assets)
    if missing:
        raise TradeInputError("missing_asset", "Trade needs refreshing: selected assets are no longer available in this league.", missing)
    index = workspace.get("player_ownership")
    if index is not None:
        unresolved = tuple(i for i in (*sent, *received) if assets[i].kind == "player" and index.resolve(i, active)["state"] == "UNKNOWN")
        if unresolved:
            raise TradeInputError("ownership_unavailable", "Current player ownership is unresolved. Refresh league evidence before evaluating this proposal.", unresolved)
    wrong = tuple(i for ids, owner in ((sent, active), (received, partner)) for i in ids if assets[i].source_roster_id != owner)
    if wrong:
        names = ", ".join(assets[i].label for i in wrong)
        raise TradeInputError("ownership_changed", f"Trade needs refreshing: {names} no longer belongs to the selected sending franchise.", wrong)
    from src.core.intelligence import trade_pick_identity_errors
    invalid_picks = tuple(i for i in (*sent, *received) if trade_pick_identity_errors(assets[i]))
    if invalid_picks:
        raise TradeInputError('pick_identity_invalid', 'The exact pick identity or current owner is inconsistent. Refresh the workspace.', invalid_picks)


def personal_context(payload, workspace=None):
    """Only the authenticated router may install this server-owned context."""
    return payload.get('_personal_context') or (workspace or {}).get('personal_context') or {}


def generated_personal_payload(payload):
    """Saved protections constrain suggestions, never rewrite a manual offer."""
    context = personal_context(payload)
    if not context:
        return payload
    overrides = payload.get('override_saved_protections') or []
    if (not isinstance(overrides, (list, tuple)) or len(overrides) > 256
            or any(not isinstance(key, str) or not key for key in overrides)):
        raise TradeInputError('invalid_proposal', 'Use exact assets to override a saved protection for this trade only.')
    locks = {key for key, flags in (context.get('preferences') or {}).items()
             if flags.get('protect') and key not in overrides}
    if not locks:
        return payload
    return {**payload, 'protected_assets': sorted(set(payload.get('protected_assets') or ()) | locks)}


def personal_preference_key(row, preferences):
    if not preferences:
        return ()
    proposal = row.get('proposal') or {}
    incoming, outgoing = proposal.get('assets_received') or (), proposal.get('assets_sent') or ()
    matched = [i for i in incoming if (preferences.get(i) or {}).get('target')]
    avoided = [i for i in incoming if (preferences.get(i) or {}).get('avoid')]
    spent = [i for i in outgoing if (preferences.get(i) or {}).get('target')]
    row['personal_preference_matches'] = {'targets_received': matched, 'avoid_received': avoided,
                                           'targets_sent': spent, 'meaning': 'Your explicit intent, not trade eligibility or an opponent preference.'}
    return ({'SMASH ACCEPT': 0, 'WORTH PURSUING': 1}.get(row.get('evaluation', {}).get('recommendation'), 2),
            bool(avoided), not bool(matched), bool(spent))


def personal_order(rows, context):
    """Stable preference order within existing verdict groups; never promotion."""
    preferences = context.get('preferences')
    return sorted(rows, key=lambda row: personal_preference_key(row, preferences)) if preferences else rows


def personal_workspace(workspace, payload):
    context = personal_context(payload, workspace)
    if not context:
        return workspace
    result = {**workspace, 'personal_context': context}
    if context.get('mode') != 'custom':
        return result
    neutral = workspace.get('neutral_pools') or workspace['pools']
    values = context.get('values') or {}
    result['neutral_pools'] = neutral
    result['pools'] = {rid: tuple(replace(a, trade_value=values.get(a.asset_id)) for a in pool)
                       for rid, pool in neutral.items()}
    return result


def _personal_evaluation(evaluation, proposal, context, *, active_team, partner_team, league,
                         ownership, horizon_impact, evidence_context, team_windows, manager_strategies):
    """Use the same evidence and policy for personal cost, preserving neutral reality.

    The second reconciliation performs no source reads or lineup solving. Partner
    prices, plausibility, confidence and production always remain canonical.
    """
    if context.get('mode') != 'custom':
        return evaluation
    values = context.get('values') or {}
    from math import isclose
    neutral_prices = context.get('neutral_values') or {}
    mismatched = [a.asset_id for a in (*proposal.assets_sent, *proposal.assets_received)
        if a.asset_id in values and values[a.asset_id] is not None and
        (a.trade_value is None or neutral_prices.get(a.asset_id) is None or
         not isclose(float(a.trade_value), float(neutral_prices[a.asset_id]), rel_tol=0, abs_tol=1e-8))]
    if mismatched:
        raise TradeInputError('personal_market_incompatible',
                              'Neutral and Custom prices are from different Market updates. Review updated prices before continuing.',
                              tuple(mismatched))
    personal_proposal = replace(proposal,
        assets_sent=tuple(replace(a, trade_value=values.get(a.asset_id)) for a in proposal.assets_sent),
        assets_received=tuple(replace(a, trade_value=values.get(a.asset_id)) for a in proposal.assets_received))
    if horizon_impact is None:
        raise TradeInputError('personal_evidence_unavailable', 'Custom valuation requires compatible prepared lineup evidence.')
    custom = evaluate_bilateral(personal_proposal, active_team=active_team, partner_team=partner_team,
        league=league, ownership=ownership, horizon_impact=horizon_impact,
        evidence_context=evidence_context, team_windows=team_windows, manager_strategies=manager_strategies)
    personal_market = custom['market_evidence']
    neutral = {key: evaluation.get(key) for key in ('recommendation', 'generated_trade_eligible',
        'dominant_reason', 'major_drawback', 'why_you_would_do_it', 'market_evidence', 'values', 'reason_codes')}
    neutral_dimensions = evaluation.get('dimensions') or {}
    # Package tier and opponent compensation use canonical evidence in either mode.
    custom['package_adjustment'] = evaluation.get('package_adjustment')
    custom['dimensions']['counterparty_plausibility'] = neutral_dimensions.get('counterparty_plausibility')
    custom['dimensions']['strategic_fit']['partner'] = neutral_dimensions['strategic_fit']['partner']
    custom['dimensions']['package_quality']['partner'] = neutral_dimensions['package_quality']['partner']
    custom['dimensions']['best_for']['partner'] = neutral_dimensions['best_for']['partner']
    custom['dimensions']['confidence'] = neutral_dimensions['confidence']
    custom['dimensions']['value_fairness'] = neutral_dimensions['value_fairness']
    custom['dimensions']['personal_value_fairness'] = {
        'label': 'Your Custom valuation balance', 'assessment': personal_market['availability'].upper(),
        'explanation': 'Rank-slot values express your saved order, not an opponent valuation or historical quote.'}
    custom['market_evidence'] = evaluation['market_evidence']
    custom['neutral_assessment'] = neutral
    custom['personal_value_evidence'] = {**personal_market, 'unit': 'personal_rank_slot_value',
        'ranking_availability': context.get('availability', 'full'),
        'method': context.get('method'), 'revision': context.get('revision'),
        'baseline_generation': context.get('baseline_generation'), 'market_generation': context.get('market_generation')}
    custom['neutral_values'] = evaluation['values']
    custom['perspectives']['bilateral_reality'] = (neutral_dimensions.get('counterparty_plausibility') or {}).get('assessment')
    if custom.get('recommendation_trace'):
        custom['recommendation_trace']['scope'] = 'Your personal rank-slot valuation with unchanged canonical legal-lineup production; neutral Market and counterparty evidence remain separately disclosed.'
    custom['why_they_would_do_it'] = evaluation.get('why_they_would_do_it')
    custom['counterparty_summary'] = evaluation.get('counterparty_summary')
    plausible = (neutral_dimensions.get('counterparty_plausibility') or {}).get('assessment')
    canonical_complete = evaluation['market_evidence']['availability'] == 'full'
    confidence = (neutral_dimensions.get('confidence') or {}).get('assessment')
    severe = 'SEVERE_MARKET_LOSS' in (evaluation.get('reason_codes') or [])
    if severe:
        custom['recommendation'] = 'REJECT'
        custom['reason_codes'] = sorted(set(custom.get('reason_codes') or []) | {'NEUTRAL_SEVERE_MARKET_LOSS'})
    if personal_market['availability'] != 'full':
        custom['recommendation'] = None
        custom['recommendation_availability'] = 'unavailable'
        custom['major_drawback'] = 'Required personal valuation is unavailable for an asset; the saved baseline cannot price this full package.'
    # The personal reconciliation's bilateral flag was computed with the
    # user's prices on BOTH sides. It is not authoritative for the opponent.
    # Re-admit only the supported personal active-side conclusion against the
    # unchanged neutral counterpart and actual roster-capacity evidence.
    strategy_sides = custom['dimensions']['strategic_fit']
    capacity_unresolved = any((strategy_sides[side].get('roster_capacity') or {}).get('additional_spots_to_resolve')
                              for side in ('active', 'partner'))
    custom['generated_trade_eligible'] = bool(custom.get('legal') and canonical_complete
        and not package_blocks_recommendation(custom)
        and personal_market['availability'] == 'full' and plausible in ('STRONG', 'PLAUSIBLE')
        and confidence in ('MEDIUM', 'HIGH') and not severe and not capacity_unresolved
        and custom.get('recommendation') in ('SMASH ACCEPT', 'WORTH PURSUING'))
    for field in ('reason_codes', 'major_risks'):
        codes = set(custom.get(field) or ())
        codes.discard('LOW_COUNTERPARTY_PLAUSIBILITY')
        if plausible == 'LOW':
            codes.add('LOW_COUNTERPARTY_PLAUSIBILITY')
        custom[field] = sorted(codes)
    custom['perspectives']['for_your_team'] = custom.get('recommendation') or 'UNAVAILABLE'
    if custom.get('recommendation_trace'):
        custom['recommendation_trace'].update(confidence=confidence,
            counterparty_plausibility=plausible,
            counterparty_evidence_basis='neutral canonical Market and supported opponent roster evidence')
    # Existing decision prose names the numerical cost context. Keep neutral
    # evidence untouched and visibly qualify every selected Custom conclusion.
    for key in ('dominant_reason', 'major_drawback', 'why_you_would_do_it'):
        custom[key] = str(custom.get(key) or '').replace('canonical Market', 'personal valuation').replace('Market', 'personal valuation')
    # These amounts are derived manager intent, not provider quotes. Preserve
    # canonical partner structures and neutral Market evidence without mutation.
    basis = 'personal_rank_slot_value'
    personal_active = custom['dimensions']['strategic_fit']['active']
    personal_active['valuation_basis'] = basis
    custom['dimensions']['package_quality']['active']['valuation_basis'] = basis
    capital = personal_active.get('future_capital') or {}
    capital['valuation_basis'] = basis
    if capital.get('assessment'):
        capital['assessment']['valuation_basis'] = basis
    for row in (*capital.get('sent', ()), *capital.get('received', ())):
        row['valuation_basis'] = basis
    fit = personal_active.get('capital_strategy_fit') or {}
    if fit.get('explanation'):
        fit['explanation'] = fit['explanation'].replace('canonical Market', 'personal valuation').replace('Market', 'personal valuation')
    custom['valuation_basis'] = basis
    custom['dominant_reason'] = 'Custom DTOS personal assessment. ' + custom['dominant_reason']
    custom['major_drawback'] = ('Neutral DTOS: ' + str(evaluation.get('recommendation') or 'unavailable') +
        '. Neutral Market cost remains separate. ' + custom['major_drawback'])
    if severe:
        custom['dominant_reason'] = 'Custom interest cannot override the existing severe neutral Market-loss safeguard.'
        custom['major_drawback'] = (f"Neutral Market: you send {evaluation['values']['sent']} and receive {evaluation['values']['received']}. "
                                    'The severe neutral value loss prevents an endorsement, even when your personal values favor the acquisition.')
        custom['recommendation_trace']['rule_reasons'].insert(0, 'NEUTRAL_SEVERE_MARKET_LOSS')
    if not canonical_complete:
        custom['major_drawback'] = 'Required neutral Market pricing is missing; the actual acquisition cost cannot be fully assessed. ' + custom['major_drawback']
    custom['provenance']['personal_valuation'] = {key: context.get(key) for key in
        ('mode', 'revision', 'baseline_generation', 'market_generation', 'method', 'scope')}
    return custom


def _requested_strategy(workspace, payload):
    """Request-local manager intent; search preferences do not change judgment."""
    from src.core.intelligence import resolve_trade_strategy
    explicit = payload.get('strategy')
    if explicit is not None and resolve_trade_strategy(explicit)['strategy'] is None:
        raise TradeInputError('invalid_strategy', 'Choose WIN NOW, RETOOL or REBUILD.')
    if explicit is not None:
        workspace['requested_strategy'] = explicit


@dataclass(frozen=True)
class ControlledManagerContext:
    league_id: str
    roster_id: int
    manager_id: str | None
    source: str


def resolve_controlled_manager_context(
    data: dict[str, Any], active_roster_id: int | None,
) -> ControlledManagerContext:
    """Resolve an explicit, league-scoped manager without guessing a roster."""
    teams = list(data.get("teams") or [])
    if not teams:
        raise ValueError("No Front Office is available for Trade Intelligence.")
    by_roster = {int(team.get("roster_id") or 0): team for team in teams}
    if active_roster_id is None:
        raise ManagerContextRequired("Choose the franchise you control before using Trade Center.")
    roster_id = int(active_roster_id)
    if roster_id not in by_roster:
        raise ManagerContextRequired("The selected franchise is not part of this league context.")
    team = by_roster[roster_id]
    return ControlledManagerContext(
        league_id=str((data.get("league") or {}).get("league_id") or data.get("league_id") or ""),
        roster_id=roster_id,
        manager_id=str(team.get("owner_id") or team.get("user_id") or team.get("owner") or "") or None,
        source="explicit_front_office",
    )


def _repair_mode(payload: dict[str, Any], instruction: str) -> RepairMode:
    explicit = payload.get("repair_mode")
    value = str(explicit if explicit is not None else instruction).strip().casefold().replace("-", " ")
    normalized = " ".join(value.split())
    mode = _REPAIR_MODE_ALIASES.get(normalized) or _REPAIR_MODE_ALIASES.get(normalized.replace(" ", "_"))
    if mode is not None:
        return mode
    if explicit is not None:
        raise ValueError(f"Unknown trade repair mode: {explicit}")
    return RepairMode.MAKE_THIS_TRADE_WORK


def build_trade_center(data: dict[str, Any], active_roster_id: int | None = None) -> dict[str, Any]:
    teams = list(data.get("teams") or [])
    if not teams:
        raise ValueError("No Front Office is available for Trade Intelligence.")
    manager = resolve_controlled_manager_context(data, active_roster_id)
    roster_id = manager.roster_id
    active_team = next(team for team in teams if int(team.get("roster_id") or 0) == roster_id)
    # Navigation is not a second legacy recommendation search. The explicit
    # Recommended workflow owns bounded discovery and canonical evaluation.
    return {"active_team": active_team, "teams": teams, "manager_context": manager,
            "canonical_results": [], "dossiers": (), "value_impacts": {}, "search_state": "not_started"}


def build_trade_workflow_context(
    data: dict[str, Any], active_roster_id: int | None = None,
) -> dict[str, Any]:
    """Return only the league identity needed for an initial workflow render."""
    teams = list(data.get("teams") or [])
    if not teams:
        raise ValueError("No Front Office is available for Trade Intelligence.")
    manager = resolve_controlled_manager_context(data, active_roster_id)
    roster_id = manager.roster_id
    active_team = next(
        team for team in teams if int(team.get("roster_id") or 0) == roster_id
    )
    return {"active_team": active_team, "teams": teams, "manager_context": manager}


WORKFLOWS = (
    {"id": "calculator", "label": "Trade Calculator", "description": "Compare canonical Market values, preview balancing and request deeper analysis."},
    {"id": "create", "label": "Build a Trade", "description": "Manually build and evaluate any bilateral proposal."},
    {"id": "trade_for", "label": "Trade For", "description": "Choose another team's asset and find realistic acquisition paths."},
    {"id": "shop", "label": "Shop Asset", "description": "Choose an owned asset and find legitimate markets."},
    {"id": "recommended", "label": "Recommended Trades", "description": "Review the few bilateral opportunities DTOS believes deserve attention."},
)


def _context(decision) -> AssetContext:
    needs = tuple(position for position, row in ((decision.diagnostics or {}).get('positions') or {}).items()
                  if row.get('objective_need'))
    return AssetContext(
        decision.profile.league_id, decision.profile.roster_id, decision.profile.league_settings,
        decision.competitive_window.classification.value, decision.profile.strategy, needs,
        {position: room.total_players for position, room in decision.profile.position_rooms.items()},
        decision.profile.market_context.get("position_counts") or {},
    )


def build_trade_workspace(data: dict[str, Any], active_roster_id: int | None = None, *, market_only: bool = False,
                          canonical_market_facts: dict | None = None) -> dict[str, Any]:
    teams = list(data.get("teams") or [])
    if not teams:
        raise ValueError("No Front Office is available for Trade Intelligence.")
    manager = resolve_controlled_manager_context(data, active_roster_id)
    roster_id = manager.roster_id
    # Calculator readiness uses the same canonical adapters, without FOIS or
    # legal-lineup preparation. Context cannot alter an acquisition price.
    decisions = {} if market_only else {identifier: report.decision for identifier, report in build_league_model(data).reports.items()}
    player_ids = {str(player.get("id") or player.get("player_id")) for team in teams for player in team.get("players") or ()}
    market_facts = canonical_market_facts if canonical_market_facts is not None else cached_market_facts(data.get("market_data") or {}, player_ids)
    from src.core.valuation import CalibrationStatus
    market_values = {key: (fact.value, fact.confidence, CalibrationStatus(fact.calibration_status))
                     for key, fact in market_facts.items()}
    pools = {}
    for team in teams:
        identifier = int(team.get("roster_id") or 0)
        context = AssetContext(manager.league_id, identifier, data.get('league') or {}) if market_only else _context(decisions[identifier])
        pools[identifier] = build_asset_pool(data, team, context, market_values, market_facts=market_facts)
    pools = apply_positional_ranks(pools)
    from services.trade_capital_inventory import inventory_baseline
    capital_inventory = inventory_baseline(data, roster_id)
    windows = {str(identifier): {'classification': decision.competitive_window.classification.value,
                                'confidence': decision.competitive_window.confidence,
                                'generation': (decision.competitive_window.production_profile or {}).get('generation')}
               for identifier, decision in decisions.items() if decision.competitive_window is not None}
    from src.core.projection_intelligence.service import canonical_projection_identity
    projection_identity = canonical_projection_identity(_trade_projection_service(data).snapshot(), manager.league_id)
    return {"active_roster_id": roster_id, "manager_context": manager, "teams": teams, "pools": pools, "workflows": WORKFLOWS, "player_ownership": PlayerOwnershipIndex(data),
            'projection_evidence': projection_identity, 'capital_inventory': capital_inventory,
            'competitive_windows': windows, 'canonical_market_facts': market_facts}


def evaluate_trade_request(
    data: dict[str, Any], payload: dict[str, Any], *, workspace: dict[str, Any] | None = None,
    evidence_context: TradeEvidenceContext | None = None, projection_reader=None,
) -> dict[str, Any]:
    trade_checkpoint()
    active_id = int(payload.get("active_roster_id") or 0)
    partner_id = int(payload.get("partner_roster_id") or 0)
    workspace = workspace or build_trade_workspace(data, active_id)
    context = personal_context(payload, workspace)
    if workspace.get('neutral_pools') is not None:
        workspace = {**workspace, 'pools': workspace['neutral_pools']}
    if payload.get('strategy') is not None:
        _requested_strategy({}, payload)
    from src.core.intelligence.manager_evidence import consumer_identity as manager_source_identity
    manager_boundary = manager_source_identity(data)
    if evidence_context is not None and evidence_context.manager_source_identity != manager_boundary:
        raise TradeInputError('canonical_evidence_changed', 'Manager/source evidence changed. Retry the same proposal.')
    validate_trade_ownership(workspace, payload)
    locked = set(payload.get('protected_assets') or ()) & set(payload['assets_sent'])
    locked |= set(payload.get('excluded_assets') or ()) & set((*payload['assets_sent'], *payload['assets_received']))
    if locked:
        raise TradeInputError('legality_rejected', 'The proposal violates an exact protected or excluded asset constraint.', tuple(sorted(locked)))
    teams = {int(team.get("roster_id") or 0): team for team in workspace["teams"]}
    if active_id not in teams or partner_id not in teams or active_id == partner_id:
        raise ValueError("A valid bilateral pair of distinct teams is required.")
    assets = {asset.asset_id: asset for pool in workspace["pools"].values() for asset in pool}
    sent_ids = tuple(str(item) for item in payload.get("assets_sent") or ())
    received_ids = tuple(str(item) for item in payload.get("assets_received") or ())
    unknown = [item for item in (*sent_ids, *received_ids) if item not in assets]
    if unknown:
        raise ValueError("An asset is missing from this league’s trade list. Check your package and try again.")
    proposal = TradeProposal(active_id, partner_id, tuple(assets[item] for item in sent_ids), tuple(assets[item] for item in received_ids), str(payload.get("package_type") or "Manual"))
    if context.get('mode') == 'custom':
        missing_personal = tuple(item for item in (*sent_ids, *received_ids)
                                 if (context.get('values') or {}).get(item) is None)
        if missing_personal:
            from services.personal_rankings import trade_custom_price_reason
            reasons = ' '.join(f'{assets[item].label}: {trade_custom_price_reason(context, item)}'
                               for item in missing_personal[:2])
            raise TradeInputError('personal_evidence_unavailable',
                f'A personal value is missing. {reasons} Review affected assets in My DTOS or use Neutral DTOS.', missing_personal)
    ownership = {asset.asset_id: asset.source_roster_id for asset in assets.values()}
    wrong_sent = [item for item in sent_ids if ownership[item] != active_id]
    wrong_received = [item for item in received_ids if ownership[item] != partner_id]
    if wrong_sent or wrong_received:
        raise ValueError("Trade assets no longer match the selected managers' canonical ownership.")
    if str(payload.get('workflow') or 'create') != 'create':
        _require_acquisition_prices(proposal.assets_sent + proposal.assets_received)
    try:
        from src.core.projection_intelligence.service import canonical_projection_identity
        # Pin the same published handle used by legal-lineup reconstruction.
        # Search readers are already pinned and retain their bounded memo.
        projections = projection_reader or _trade_projection_service(data)
        if not isinstance(projections, _SearchProjectionReader):
            projections = _SearchProjectionReader(projections)
        projection_identity = canonical_projection_identity(projections.snapshot(), str((data.get('league') or {}).get('league_id') or ''))
        horizon_impact = None
        if str(payload.get('workflow') or 'create') in {'create', 'trade_for', 'shop', 'recommended', 'adjust', 'create_alternative'}:
            from src.core.intelligence import evaluate_horizon_impact
            horizon_impact = evaluate_horizon_impact(data, proposal, projections)
        prepared_context = evidence_context or build_trade_evidence_context(
            data, (assets[item] for item in (*sent_ids, *received_ids)))
        evaluation = evaluate_bilateral(
            proposal, active_team=teams[active_id], partner_team=teams[partner_id], league=data.get("league") or {},
            player_database=data.get("players") or {}, ownership=ownership,
            horizon_impact=horizon_impact,
            team_windows=workspace.get('competitive_windows'),
            manager_strategies={str(active_id): payload.get('strategy') or workspace.get('requested_strategy') or teams[active_id].get('strategy'),
                                str(partner_id): teams[partner_id].get('strategy')},
            evidence_context=prepared_context,
        )
        evaluation = _personal_evaluation(evaluation, proposal, context,
            active_team=teams[active_id], partner_team=teams[partner_id], league=data.get('league') or {},
            ownership=ownership, horizon_impact=horizon_impact, evidence_context=prepared_context,
            team_windows=workspace.get('competitive_windows'), manager_strategies={
                str(active_id): payload.get('strategy') or workspace.get('requested_strategy') or teams[active_id].get('strategy'),
                str(partner_id): teams[partner_id].get('strategy')})
        from src.core.intelligence.roster_diagnostics import package_diagnostics
        diagnostic = package_diagnostics(data, proposal, projections.snapshot(), horizon_impact,
            {str(active_id): payload.get('strategy') or workspace.get('requested_strategy') or teams[active_id].get('strategy'),
             str(partner_id): teams[partner_id].get('strategy')}, projection_reader=projections)
        evaluation.setdefault('dimensions', {})['roster_diagnostics'] = diagnostic
        active_diagnostic = diagnostic['sides']['active']
        partner_diagnostic = diagnostic['sides']['partner']
        timing = (horizon_impact or {}).get('timing') or {}
        timing_sides = timing.get('sides') or {}
        same_opening_week = {side: (side not in timing_sides or timing_sides[side].get('week') == timing.get('source_week'))
                             for side in ('active', 'partner')}
        from src.core.gm_behavioral_intelligence.diagnostics import partner_context
        partner_history = partner_context(prepared_context.league_observations, partner_id,
            partner_diagnostic, (asset.position for asset in proposal.assets_sent if asset.position))
        from src.core.intelligence import qualify_partner_explanation
        partner_history = qualify_partner_explanation(evaluation, partner_history,
            prepared_context.behavior_by_roster.get(str(partner_id)),
            patterns=prepared_context.repeated_by_roster.get(str(partner_id)), proposal=proposal)
        evaluation['dimensions']['league_partner_context'] = partner_history
        evaluation['why_this_partner'] = partner_history.get('short_summary') or partner_history['summary']
        if same_opening_week['active'] and active_diagnostic['coverage'] == 'supported current week' and active_diagnostic['need_positions_received']:
            evaluation['why_you_would_do_it'] = (evaluation.get('why_you_would_do_it') or '') + ' Addresses supported ' + ', '.join(active_diagnostic['need_positions_received']) + ' lineup/depth context; package effects remain separate.'
        qualifications = active_diagnostic.get('evidence', {}).get('limitations') or []
        if qualifications and same_opening_week['active']:
            evidence = active_diagnostic['evidence']
            from src.ui.intelligence_presentation import projection_evidence_summary
            evaluation['why_you_would_do_it'] = (evaluation.get('why_you_would_do_it') or '') + ' ' + projection_evidence_summary(evidence, concise=True)
        if same_opening_week['partner']:
            evaluation['counterparty_summary'] = (evaluation.get('counterparty_summary') or '') + ' ' + partner_diagnostic['summary']
    except TradeInputError as exc:
        if exc.code == 'personal_market_incompatible':
            raise
        raise RuntimeError("Canonical trade evaluation unavailable") from exc
    except Exception as exc:
        # Once input/ownership checks passed, an evaluator exception is not a
        # stale proposal and must not expose internal exception text to users.
        raise RuntimeError("Canonical trade evaluation unavailable") from exc
    if manager_source_identity(data) != manager_boundary:
        raise TradeInputError('canonical_evidence_changed', 'Manager/source evidence changed during evaluation. Retry the same proposal.')
    if canonical_projection_identity(projections.service.snapshot(), projection_identity['league_id'])['generation'] != projection_identity['generation']:
        raise TradeInputError('canonical_evidence_changed', 'Canonical projection evidence changed during evaluation. Try the same offer again.')
    if context:
        evaluation["personalization"] = {key: context.get(key) for key in ("mode", "revision", "baseline_generation", "market_generation", "method", "scope")}
        preferences = context.get("preferences") or {}
        evaluation["personal_preference_conflicts"] = [{"asset_id": key, "kind": "protect" if flags.get("protect") and key in sent_ids else "avoid"}
            for key, flags in preferences.items() if (flags.get("protect") and key in sent_ids) or (flags.get("avoid") and key in received_ids)]
        evaluation["personal_preference_warnings"] = [
            ("Saved protection conflicts with outgoing " if flags.get("protect") and key in sent_ids else "Saved avoid preference conflicts with incoming ") + key
            for key, flags in preferences.items() if (flags.get("protect") and key in sent_ids) or (flags.get("avoid") and key in received_ids)]
    identity_input = {
        "league_id": str((data.get("league") or {}).get("league_id") or data.get("league_id") or ""),
        "active_roster_id": active_id, "partner_roster_id": partner_id,
        "assets_sent": sorted(sent_ids), "assets_received": sorted(received_ids),
        "market_generation": str((data.get("market_data") or {}).get("generation") or (data.get("market_data") or {}).get("generated_at") or "current"),
        "projection_generation": projection_identity['generation'],
        "projection_evidence": projection_identity,
        "historical_generation": evaluation.get("provenance", {}).get("historical_context_generation"),
        "evaluator": "bilateral_trade_v3",
    }
    from services.trade_decision import assessment_state, decision_context, selected_player_facts
    from services.trade_capital_inventory import capital_record, inventory_baseline
    from services.trade_franchise import VERSION, protect
    from services.trade_efficiency import VERSION as comparison_version
    identity_input['comparison_version'] = comparison_version
    evaluation['draft_capital_record'] = capital_record(workspace.get('capital_inventory') or inventory_baseline(data, active_id), proposal)
    identity_input["decision_version"] = VERSION
    identity_input["succession_policy"] = "attributed_availability_v2"
    detail = protect(data, evaluation, proposal, projections, identity_input)
    identity_input["result_digest"] = sha256(json.dumps(evaluation, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()
    evaluation["provenance"]["evaluation_id"] = sha256(json.dumps(identity_input, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:24]
    if detail and (projections.defer_lineup_details or getattr(projections, 'compare_offers', False)):
        projections.offer_profiles[evaluation['provenance']['evaluation_id']] = detail[2]
    evaluation["provenance"]["inputs"] = identity_input
    evaluation['decision_context'] = decision_context(evaluation, incoming=proposal.assets_received, outgoing=proposal.assets_sent)
    evaluation['assessment_state'] = assessment_state(evaluation)
    player_facts = selected_player_facts(data, (*proposal.assets_sent, *proposal.assets_received), projections,
        scoring_supported=active_diagnostic.get('evidence', {}).get('scoring') == 'supported')
    evaluation['player_facts'] = player_facts
    deferred_detail = getattr(projections, 'defer_lineup_details', False)
    if detail:
        if detail[0]:
            evaluation["decision_depth"] = detail[0]
        if not projections.defer_lineup_details:
            evaluation["lineup_detail_context"] = detail[1]
    if not deferred_detail and not detail:
        from services.trade_lineup_detail import bind_lineup_details
        bind_lineup_details(data, evaluation, projections, proposal)
    _record_offer_evidence(evaluation, identity_input['league_id'], slot_details=not deferred_detail,
        manual=None if deferred_detail else (data, payload, context))
    evaluation["actions"] = ["EDIT TRADE", "ADJUST OFFER"]
    if not evaluation["generated_trade_eligible"]:
        evaluation["repair_paths"] = ["MAKE THIS TRADE WORK", "ALTERNATIVE CONSTRUCTION", "ALTERNATIVE TARGET"]
    def summary(item: TradeAsset) -> dict[str, Any]:
        player_id = item.asset_id.removeprefix("player:") if item.kind == "player" else None
        original = teams.get(item.original_roster_id) if item.kind == "pick" else None
        return {
            "asset_id": item.asset_id, "label": item.label, "kind": item.kind,
            "position": item.position, "positional_rank": item.positional_rank,
            "market_value": item.trade_value, "market_fact": item.market_fact, "projected_range": item.projected_range,
            **({'personal_value': (context.get('values') or {}).get(item.asset_id)} if context.get('mode') == 'custom' else {}),
            "year": item.season, "round": item.round,
            "original_franchise": item.original_roster_id, "current_owner": item.current_owner_id,
            **({"original_franchise_name": (original or {}).get("team_name")} if item.kind == "pick" else {}),
            "exact_slot": item.exact_slot,
            **({'pick_tier_label': item.pick_tier_label, 'pick_price_label': item.pick_price_label}
               if item.pick_tier_label else {}),
            "player_facts": player_facts.get(item.asset_id),
            "range_confidence": item.projected_range_confidence,
            "headshot_url": (
                f"https://sleepercdn.com/content/nfl/players/{player_id}.jpg"
                if player_id else None
            ),
        }

    partner_name = str(teams[partner_id].get("team_name") or teams[partner_id].get("owner") or "Unassigned Franchise")
    return {
        "workflow": str(payload.get("workflow") or "create"),
        "proposal": {"active_roster_id": active_id, "partner_roster_id": partner_id, "assets_sent": sent_ids, "assets_received": received_ids},
        "proposal_presentation": {
            "partner_team_name": partner_name,
            "send": [summary(assets[item]) for item in sent_ids],
            "receive": [summary(assets[item]) for item in received_ids],
            "best_for": evaluation.get("dimensions", {}).get("best_for", {}).get("active", "UNRESOLVED"),
            "confidence": evaluation.get("dimensions", {}).get("confidence", {}).get("assessment", "UNRESOLVED"),
        },
        "evaluation": evaluation,
    }


def _require_acquisition_prices(assets: tuple[TradeAsset, ...]) -> None:
    missing = tuple(asset.asset_id for asset in assets if asset.trade_value is None)
    if missing:
        raise TradeInputError(
            "market_evidence_unavailable",
            "Market Balance is unavailable because selected assets lack acquisition-price evidence.",
            missing,
        )


def _proposal_payload(proposal: TradeProposal, workflow: str = "adjust") -> dict[str, Any]:
    return {
        "workflow": workflow,
        "active_roster_id": proposal.active_roster_id,
        "partner_roster_id": proposal.partner_roster_id,
        "assets_sent": [asset.asset_id for asset in proposal.assets_sent],
        "assets_received": [asset.asset_id for asset in proposal.assets_received],
        "package_type": proposal.package_type,
    }


def _bounded_adjustment_candidates(
    workspace: dict[str, Any], payload: dict[str, Any], *, allow_target_change: bool = False, search_diagnostics=None,
    construction_preference=None,
) -> tuple[TradeProposal, ...]:
    """Build deterministic nearby and generated alternatives from cached pools only."""
    active_id = int(payload.get("active_roster_id") or 0)
    partner_id = int(payload.get("partner_roster_id") or 0)
    pools = workspace["pools"]
    if active_id not in pools or partner_id not in pools:
        raise ValueError("A valid bilateral pair is required for trade assistance.")
    sent_ids = tuple(str(item) for item in payload.get("assets_sent") or ())
    received_ids = tuple(str(item) for item in payload.get("assets_received") or ())
    by_id = {asset.asset_id: asset for pool in pools.values() for asset in pool}
    if any(item not in by_id for item in (*sent_ids, *received_ids)):
        raise ValueError("Trade assistance cannot use unknown assets.")
    protected = {str(item) for item in payload.get("protected_assets") or ()}
    excluded = {str(item) for item in payload.get("excluded_assets") or ()}
    revising = payload.get('repair_mode') == RepairMode.BETTER_OFFER
    required_incoming = set(payload.get('required_incoming_assets') or ())
    sent = tuple(by_id[item] for item in sent_ids if item not in protected | excluded)
    received = tuple(by_id[item] for item in received_ids)
    _require_acquisition_prices(sent + received)
    allowed_active = tuple(a for a in pools[active_id] if a.asset_id not in protected | excluded
                           and (not payload.get('replacement_position') or a.kind == 'pick'
                                or a.position == payload['replacement_position'])
                           and (not payload.get('replacement_kind') or a.kind == payload['replacement_kind']))
    if payload.get('repair_mode') == RepairMode.WALK_AWAY:
        # Sample two independent single-asset additions at the ends of the
        # priced range. Same return package, partner and exact terms in both.
        neutral = {asset.asset_id: asset.trade_value for asset in workspace.get('neutral_pools', pools)[active_id]}
        additions = sorted((asset for asset in allowed_active if asset.asset_id not in sent_ids
                            and asset.trade_value is not None and neutral[asset.asset_id] is not None),
                           key=lambda asset: (asset.trade_value, asset.asset_id))
        sample = additions if len(additions) < 2 else (additions[0], additions[-1])
        return tuple(TradeProposal(active_id, partner_id, (*sent, asset), received, 'Assisted Addition')
                     for asset in sample)
    allowed_ids = {a.asset_id for a in allowed_active}
    sent = tuple(a for a in sent if a.asset_id in allowed_ids)
    allowed_partner = tuple(a for a in pools[partner_id] if a.asset_id not in excluded)
    candidates = []
    cheap_count = 0
    if revising:
        targets = tuple(a for a in allowed_partner if a.asset_id in (required_incoming or set(received_ids)))
    else:
        targets = allowed_partner if allow_target_change else tuple(a for a in allowed_partner if a.asset_id in received_ids)
    for target in targets[:12]:
        for phase in range(2):
            trade_checkpoint()
            diagnostics = {}
            candidates.extend(generate_proposals(active_id, partner_id, allowed_active, allowed_partner,
                required_received_asset_id=target.asset_id, construction_only=True, search_phase=phase,
                search_diagnostics=diagnostics, construction_preference=construction_preference))
            cheap_count += diagnostics.get('cheap_package_pairs_inspected', 0)
    base_count = len(candidates)
    if sent and received:
        candidates.append(TradeProposal(active_id, partner_id, sent, received, 'Constrained Original'))
    active_options = sorted(
        (asset for asset in allowed_active if asset.trade_value is not None and asset.asset_id not in set(sent_ids)
         and (not payload.get('replacement_position') or asset.position == payload['replacement_position'])
         and (not payload.get('addition_kind') or asset.kind == payload['addition_kind'])
         and (not payload.get('replacement_kind') or asset.kind == payload['replacement_kind'])),
        key=lambda asset: (abs(asset.trade_value - max((item.trade_value for item in received), default=0)), -asset.trade_value, asset.asset_id),
    )[:10]
    partner_options = sorted(
        (asset for asset in pools[partner_id] if asset.trade_value is not None and asset.asset_id not in excluded | set(received_ids)),
        key=lambda asset: (abs(asset.trade_value - max((item.trade_value for item in sent), default=0)), -asset.trade_value, asset.asset_id),
    )[:10]
    if received:
        for asset in active_options:
            candidates.append(TradeProposal(active_id, partner_id, (*sent, asset), received, "Assisted Addition"))
            for index in range(len(sent)):
                if sent[index].asset_id not in protected:
                    candidates.append(TradeProposal(active_id, partner_id, sent[:index] + (asset,) + sent[index + 1:], received, "Assisted Replacement"))
        for asset in partner_options:
            if sent:
                candidates.append(TradeProposal(active_id, partner_id, sent, (*received, asset), "Assisted Return"))
            if allow_target_change:
                for index in range(len(received)):
                    candidates.append(TradeProposal(active_id, partner_id, sent, received[:index] + (asset,) + received[index + 1:], "Alternative Target"))
        if len(sent) > 1:
            candidates.extend(TradeProposal(active_id, partner_id, sent[:index] + sent[index + 1:], received, "Assisted Reduction") for index in range(len(sent)) if sent[index].asset_id not in protected)
        if len(received) > 1:
            candidates.extend(TradeProposal(active_id, partner_id, sent, received[:index] + received[index + 1:], "Assisted Reduction") for index in range(len(received)))
    unique: dict[tuple[tuple[str, ...], tuple[str, ...]], TradeProposal] = {}
    required_targets = required_incoming if revising else set(received_ids)
    for proposal in candidates:
        sent_key = tuple(sorted(asset.asset_id for asset in proposal.assets_sent))
        received_key = tuple(sorted(asset.asset_id for asset in proposal.assets_received))
        if (not sent_key or not received_key or protected.intersection(sent_key)
                or excluded.intersection((*sent_key, *received_key))
                or not set(payload.get('required_outgoing_assets') or ()).issubset(sent_key)
                or (revising and (not required_targets.issubset(received_key) or not set(received_ids).intersection(received_key)))
                or (not revising and not allow_target_change and not required_targets.issubset(received_key))):
            continue
        unique.setdefault((sent_key, received_key), proposal)
    if search_diagnostics is not None:
        search_diagnostics.update(cheap_package_pairs_inspected=cheap_count + len(candidates) - base_count,
            constructed_candidates=min(len(unique), 160), constraint_filtered=len(candidates) - len(unique),
            unique_package_budget=160, target_asset_ids=sorted(required_targets))
    from src.core.gm_behavioral_intelligence.negotiation import match_priority
    return tuple(sorted(unique.values(), key=lambda p: (
        (len({a.asset_id for a in p.assets_sent}.symmetric_difference(sent_ids))
         + len({a.asset_id for a in p.assets_received}.symmetric_difference(received_ids))) if revising else 0,
        abs(sum(a.trade_value for a in p.assets_sent) - sum(a.trade_value for a in p.assets_received)),
        sum(a.trade_value for a in p.assets_sent),
        match_priority(construction_preference(p.assets_sent, p.assets_received) if construction_preference else ()),
        tuple(a.asset_id for a in p.assets_sent), tuple(a.asset_id for a in p.assets_received))))[:REPAIR_EVALUATION_BUDGET]


def _revision_dominates(left, right):
    """Strict improvement for comparable terms only, never a cross-unit score."""
    a, b = left['evaluation'], right['evaluation']
    for key in ('market_evidence', 'personal_value_evidence'):
        prices = [row.get(key) or {} for row in (a, b)]
        if key == 'personal_value_evidence' and not any(prices):
            continue
        if any(price.get('availability') != 'full' for price in prices):
            return False
        for side in ('sent', 'received'):
            x, y = [(price.get(side) or {}).get('total') for price in prices]
            if x is None or x != y:
                return False
    if left.get('personal_preference_matches') != right.get('personal_preference_matches'):
        return False
    better = False
    for side in ('active', 'partner'):
        first, second = [row['dimensions']['strategic_fit'][side] for row in (a, b)]
        if first.get('future_capital') != second.get('future_capital'):
            return False
        if first.get('roster_capacity') != second.get('roster_capacity'):
            return False
        for name in ('production_evidence', 'reserve_quality'):
            x, y = first.get(name) or {}, second.get(name) or {}
            weeks = x.get('weeks_counted_once')
            if not weeks or weeks != y.get('weeks_counted_once'):
                return False
            before, after = y.get('mean_weekly_delta'), x.get('mean_weekly_delta')
            if before is None or after is None or after < before:
                return False
            better |= after > before
        period = 'lineup_comparisons' if side == 'active' else 'partner_lineup_comparisons'
        new, old = [row['decision_context'][period].get('current_week') or {} for row in (a, b)]
        if (not new.get('weeks') or new['weeks'] != old.get('weeks') or new.get('state') != old.get('state')
                or new.get('delta') is None or old.get('delta') is None or new['delta'] < old['delta']):
            return False
        better |= new['delta'] > old['delta']
    return better


def _better_offer_revisions(data, payload, workspace, evidence, reader, boundary):
    """Compare the exact starting package with small revisions to one negotiation."""
    from collections import Counter
    from services.trade_search_policy import classify, rank_key

    keys = ('active_roster_id', 'partner_roster_id', 'assets_sent', 'assets_received')
    original = {key: payload[key] for key in keys}
    sent, received = set(original['assets_sent']), set(original['assets_received'])
    protected = set(payload.get('protected_assets') or ())
    excluded = set(payload.get('excluded_assets') or ())
    origin = payload.get('origin_workflow')
    anchor = payload.get('origin_asset_id')
    if origin in ('shop', 'trade_for') and (not isinstance(anchor, str) or not anchor):
        raise TradeInputError('invalid_proposal', 'Choose an exact locked target from the original package.')
    required_sent = {anchor} if origin == 'shop' else set()
    required_received = {anchor} if origin == 'trade_for' else set()
    if required_sent - sent or required_received - received:
        raise TradeInputError('invalid_proposal', 'The original package must include its exact locked target.')
    neutral = workspace.get('neutral_pools', workspace['pools'])
    assets = {asset.asset_id: asset for pool in neutral.values() for asset in pool}
    counts = Counter()
    evaluated = 0
    options = []

    def finish(state, message=None):
        trade_checkpoint()
        if _trade_search_boundary(data) != boundary:
            raise TradeInputError('canonical_evidence_changed', 'The league evidence changed during the revision search. Try again.')
        return _with_lineup_details(data, {
            'requested_mode': RepairMode.BETTER_OFFER.value, 'state': state, 'quiet_state': message,
            'original_proposal': original, 'results': options, 'count': len(options), 'preview_only': True,
            'search_evidence': {'full_evaluations': evaluated, 'evaluation_budget': REPAIR_EVALUATION_BUDGET,
                                'rejection_reason_counts': dict(counts), 'bounded': True},
        }, reader)

    if required_sent & (protected | excluded) or required_received & excluded:
        return finish('CONSTRAINT_CONFLICT', 'The exact target conflicts with a protection or exclusion. Your locks are still in place.')
    try:
        _require_acquisition_prices(tuple(assets[item] for item in (*original['assets_sent'], *original['assets_received'])))
        evaluated += 1
        baseline = evaluate_trade_request(data, {**original, 'workflow': 'adjust', 'strategy': payload.get('strategy')},
            workspace=workspace, evidence_context=evidence, projection_reader=reader)['evaluation']
    except TradeInputError as exc:
        if exc.code not in {'market_evidence_unavailable', 'personal_evidence_unavailable'}:
            raise
        message = ('This offer is missing a canonical Market price. Review prices before comparing revisions.'
                   if exc.code == 'market_evidence_unavailable' else str(exc))
        return finish('MISSING_REQUIRED_EVIDENCE', message)
    if baseline.get('generated_trade_eligible') and not package_blocks_recommendation(baseline) and not (sent & protected or (sent | received) & excluded):
        return finish('ALREADY_SUPPORTED', 'This package now clears the recommendation checks on the prepared evidence.')

    def partner_production(evaluation):
        fit = evaluation['dimensions']['strategic_fit']['partner']
        return fit['production_evidence'], fit['horizons'].get('current_week', {})

    prior, prior_week = partner_production(baseline)
    timing = (baseline.get('decision_context', {}).get('lineup_timing') or {}).get('sides', {}).get('partner', {})
    if not prior_week and timing.get('state') == 'closed':
        return finish('NO_CREDIBLE_ADJUSTMENT',
                      f'{timing["reason"]} There is no current lineup impact to compare. '
                      'Return to your draft and choose Even out the price to preview price changes.')

    candidates = _bounded_adjustment_candidates({**workspace, 'pools': neutral}, {**payload,
        'required_outgoing_assets': required_sent, 'required_incoming_assets': required_received},
        allow_target_change=True,
        construction_preference=evidence.construction_preference(original["partner_roster_id"]))
    prior_selected = prior_week.get('delta')
    week_threshold = max(1, (prior_week.get('pre_total') or 0) * .03)
    prior_week_loss = prior_selected is not None and prior_selected <= -week_threshold
    partner_loss = prior['material_loss'] or prior_week_loss
    preferences = personal_context(payload).get('preferences')
    retained = {}
    for proposal in candidates:
        trade_checkpoint()
        revised = _proposal_payload(proposal, 'adjust')
        outgoing, incoming = set(revised['assets_sent']), set(revised['assets_received'])
        if (outgoing, incoming) == (sent, received):
            continue
        if evaluated >= REPAIR_EVALUATION_BUDGET:
            break
        evaluated += 1
        try:
            row = evaluate_trade_request(data, {**revised, 'strategy': payload.get('strategy'),
                'protected_assets': sorted(protected), 'excluded_assets': sorted(excluded)},
                workspace=workspace, evidence_context=evidence, projection_reader=reader)
        except TradeInputError as exc:
            if exc.code == 'canonical_evidence_changed':
                raise
            counts['MISSING REQUIRED EVIDENCE' if exc.code in {'market_evidence_unavailable', 'personal_evidence_unavailable'} else 'HARD INVALID'] += 1
            continue
        current = row['evaluation']
        classification = classify(current)
        if classification != 'CREDIBLE RECOMMENDATION' or not _trade_for_eligible(current):
            counts[classification] += 1
            continue
        production, week = partner_production(current)
        comparable = bool(prior['weeks_counted_once'] and prior['weeks_counted_once'] == production['weeks_counted_once']
                          and prior['mean_weekly_delta'] is not None and production['mean_weekly_delta'] is not None)
        weekly_comparable = (prior_selected is not None and week.get('delta') is not None
                             and prior_week.get('weeks_requested') == week.get('weeks_requested'))
        if partner_loss and (not comparable
                             or production['mean_weekly_delta'] - prior['mean_weekly_delta'] < prior['material_weekly_threshold']
                             or (prior_week_loss and (not weekly_comparable or week['delta'] - prior_selected < week_threshold))):
            counts['PARTNER_LINEUP_LOSS_UNRESOLVED'] += 1
            continue
        row['revision_evidence'] = {'partner_mean_before': prior['mean_weekly_delta'],
            'partner_mean_after': production['mean_weekly_delta'], 'partner_comparison_weeks': prior['weeks_counted_once']} if comparable else {}
        history = (current["dimensions"].get("league_partner_context") or {})
        old_history = baseline["dimensions"].get("league_partner_context") or {}
        if history.get("package_history_match") and history["package_history_match"] != old_history.get("package_history_match"):
            row["revision_evidence"]["new_historical_fit"] = history["package_history_match"]
        difference = len(sent ^ outgoing) + len(received ^ incoming)
        key = (difference, personal_preference_key(row, preferences), rank_key(row))
        family = repair_family(revised, assets)
        if any(_revision_dominates(prior_row, row) for _, prior_row in retained.values()):
            continue
        for other_family, (_, prior_row) in list(retained.items()):
            if _revision_dominates(row, prior_row):
                del retained[other_family]
        if family not in retained or key < retained[family][0]:
            retained[family] = (key, row)
            if len(retained) > 2:
                del retained[max(retained, key=lambda item: retained[item][0])]
    options = [row for _, row in sorted(retained.values(), key=lambda item: item[0])]
    if options:
        return finish('ADJUSTMENT_AVAILABLE')
    reasons = []
    if counts['MISSING REQUIRED EVIDENCE']:
        reasons.append('Some packages lack the prices or lineup evidence needed for both teams.')
    if partner_loss:
        reasons.append('No checked package improved the other team’s projected lineup loss while also passing the recommendation checks for your goal.')
    elif counts['COUNTERPARTY LIMITED']:
        reasons.append('The checked packages did not establish enough benefit for the other team.')
    if counts['ANALYSIS GOAL REQUIRED']:
        reasons.append('Some draft-capital trade-offs need a temporary analysis goal.')
    if not reasons:
        reasons.append('None of the checked packages fit both teams under your goal and exact locks.')
    state = 'MISSING_REQUIRED_EVIDENCE' if counts['MISSING REQUIRED EVIDENCE'] else 'NO_CREDIBLE_ADJUSTMENT'
    return finish(state, 'No credible revision found in this search. ' + ' '.join(reasons))


def _walk_away_impact(before, after, week):
    """Compare the two completed assessments with the same retained baseline."""
    def compare(old, new):
        if old.get('delta') is None or new.get('delta') is None:
            return None
        return {'delta': round(new['delta'] - old['delta'], 2),
                'provisional': any(row.get('state', row.get('conclusion_state')) == 'provisional'
                                   for row in (old, new))}

    def lineup(evaluation, key='lineup_comparisons'):
        row = (evaluation['decision_context'].get(key) or {}).get('current_week') or {}
        return row if row.get('weeks') == [week] and row.get('state') in ('supported', 'provisional') else {}

    def reserves(evaluation):
        rows = evaluation['dimensions']['strategic_fit']['active']['reserve_quality_by_week']
        return rows.get(week) or rows.get(str(week)) or {}

    partner = 'partner_lineup_comparisons'
    return {'week': week, 'lineup': compare(lineup(before), lineup(after)),
            'partner': compare(lineup(before, partner), lineup(after, partner)),
            'reserves': compare(reserves(before), reserves(after))}


def _walk_away_checks(data, payload, workspace, evidence, reader, boundary):
    from services.trade_search_policy import supported_exploration

    keys = ('active_roster_id', 'partner_roster_id', 'assets_sent', 'assets_received')
    original = {key: payload[key] for key in keys}
    sent, received = set(original['assets_sent']), set(original['assets_received'])
    anchor = payload.get('origin_asset_id')
    if payload.get('origin_workflow') != 'trade_for' or not isinstance(anchor, str) or anchor not in received:
        raise TradeInputError('invalid_proposal', 'Keep the exact Trade For target in this offer before checking additions.')
    protected, excluded = set(payload.get('protected_assets') or ()), set(payload.get('excluded_assets') or ())
    response = {'requested_mode': RepairMode.WALK_AWAY.value, 'preview_only': True,
                'original_proposal': original, 'results': [], 'cutoff_asset_id': None,
                'quiet_state': 'The checked additions establish no clear walk-away point.'}
    evaluated = 0

    def finish(state):
        trade_checkpoint()
        if _trade_search_boundary(data) != boundary:
            raise TradeInputError('canonical_evidence_changed', 'The league evidence changed during the price check. Try again.')
        return {**response, 'state': state, 'count': len(response['results']),
                'search_evidence': {'full_evaluations': evaluated, 'evaluation_budget': 3, 'bounded': True}}

    if sent & protected or (sent | received) & excluded:
        response['quiet_state'] = 'The current offer conflicts with a protection or exclusion. Your exact locks are intact.'
        return finish('CONSTRAINT_CONFLICT')

    def assess(proposal):
        nonlocal evaluated
        evaluated += 1
        return evaluate_trade_request(data, {**proposal, 'workflow': 'adjust', 'strategy': payload.get('strategy'),
            'protected_assets': payload.get('protected_assets'), 'excluded_assets': payload.get('excluded_assets')},
            workspace=workspace, evidence_context=evidence, projection_reader=reader)

    try:
        before = assess(original)['evaluation']
    except TradeInputError as exc:
        if exc.code not in {'market_evidence_unavailable', 'personal_evidence_unavailable'}:
            raise
        response['quiet_state'] = str(exc)
        return finish('MISSING_REQUIRED_EVIDENCE')
    inputs = before['provenance']['inputs']
    timing = (before.get('decision_context') or {}).get('lineup_timing') or {}
    active_timing = (timing.get('sides') or {}).get('active')
    week = active_timing.get('week') if active_timing else (inputs.get('projection_evidence') or {}).get('week')
    decision = before['decision_context']
    response.update(evaluation={'provenance': {'inputs': inputs}},
                    current_verdict=decision['final_decision']['headline'], strategy=decision['strategy']['resolved'])
    proposals = _bounded_adjustment_candidates(workspace, {**payload, 'repair_mode': RepairMode.WALK_AWAY})
    if not proposals:
        response['quiet_state'] = 'No priced additions are available under your ownership and exact protections. No walk-away point was established.'
        return finish('NO_OPTIONS')

    candidates = []
    for proposal in proposals:
        revised = _proposal_payload(proposal)
        try:
            row = assess(revised)
        except TradeInputError as exc:
            if exc.code not in {'market_evidence_unavailable', 'personal_evidence_unavailable'}:
                raise
            continue  # An incompatible price cannot establish either side of a cutoff.
        evaluation = row['evaluation']
        final = evaluation['decision_context']['final_decision']
        facts = row['proposal_presentation']['send'][-1]
        added_projection = (facts.get('player_facts') or {}).get('projection') or {}
        addition_projection_missing = facts['kind'] == 'player' and (
            added_projection.get('week') != week or added_projection.get('value') is None)
        supported = (not addition_projection_missing and supported_exploration(evaluation)
                     and final['classification'] != 'MISSING REQUIRED EVIDENCE')
        execution_blocked = final['classification'] == 'HARD INVALID'
        credible = supported and final['qualified'] and _trade_for_eligible(evaluation)
        fails_goal = supported and final['side_assessment'] in ('NOT WORTH IT', 'REJECT')
        personal = evaluation.get('personal_value_evidence') or {}
        # The incoming package and existing outgoing terms are fixed, so the
        # provider quote and the personal slot price remain separate.
        custom_price = proposal.assets_sent[-1].trade_value if personal else None
        verdict, reason = 'Evidence incomplete', evaluation['decision_context'].get('blocker') or 'Compatible evidence is incomplete.'
        if execution_blocked:
            verdict, reason = 'Roster issue', evaluation['major_drawback']
        elif supported:
            verdict, reason = final['headline'], evaluation['why_you_would_do_it']
        elif addition_projection_missing:
            reason = added_projection.get('reason') or 'A supported projection for the added player is unavailable.'
        change = {'proposal': revised, 'asset': {key: facts[key] for key in
                  ('asset_id', 'label', 'kind', 'year', 'round', 'original_franchise', 'exact_slot')},
                  'market_cost': facts['market_value'], 'custom_cost': custom_price, 'custom_method': personal.get('method'),
                  'impact': ({'week': week, 'lineup': None, 'reserves': None} if addition_projection_missing
                             else _walk_away_impact(before, evaluation, week)),
                  'verdict': verdict, 'classification': final['classification'],
                  'owner_assessment': final['side_assessment'] if supported else None, 'credible': credible,
                  'reason': reason,
                  'partner_limit': evaluation['why_they_would_do_it'] if final['classification'] == 'COUNTERPARTY LIMITED' else None}
        response['results'].append(change)
        candidates.append((proposal.assets_sent[-1].trade_value, credible, fails_goal, change))

    if len(candidates) == 2 and supported_exploration(before):
        smaller, larger = candidates
        if smaller[0] < larger[0] and smaller[1] and larger[2] and all(item[3]['impact']['lineup'] for item in candidates):
            response['cutoff_asset_id'] = larger[3]['asset']['asset_id']
            basis = 'Custom value' if larger[3]['custom_cost'] is not None else 'Neutral Market cost'
            response['quiet_state'] = f'By {basis}, the smaller addition still fits. The larger tested addition goes past your walk-away point.'
    if not candidates:
        response['quiet_state'] = 'Compatible prices were unavailable for the checked additions. No walk-away point was established.'
    return finish('CHECKED' if candidates else 'MISSING_REQUIRED_EVIDENCE')


def assist_trade_request(data: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """Return calculated repair/adjustment options, never static action labels."""
    trade_checkpoint()
    payload = generated_personal_payload(payload)
    started = perf_counter()
    boundary = _trade_search_boundary(data)
    reader = _search_reader(data, payload, boundary)
    active_id = int(payload.get("active_roster_id") or 0)
    workspace = build_trade_workspace(data, active_id)
    workspace = personal_workspace(workspace, payload)
    _requested_strategy(workspace, payload)
    validate_trade_ownership(workspace, payload)
    evidence_context = build_trade_evidence_context(
        data, (asset for pool in workspace["pools"].values() for asset in pool),
    )
    original_sent = set(str(item) for item in payload.get("assets_sent") or ())
    original_received = set(str(item) for item in payload.get("assets_received") or ())
    instruction = str(payload.get("instruction") or payload.get("action") or "make this trade work").strip()
    lowered = instruction.casefold()
    requested_mode = _repair_mode(payload, instruction)
    if requested_mode is RepairMode.BETTER_OFFER:
        return _better_offer_revisions(data, payload, workspace, evidence_context, reader, boundary)
    if requested_mode is RepairMode.WALK_AWAY:
        return _walk_away_checks(data, payload, workspace, evidence_context, reader, boundary)
    cheaper = 'cheaper' in lowered
    younger_target_change = 'younger' in lowered and payload.get('origin_workflow') not in ('shop', 'trade_for')
    target_preservation_required = cheaper or payload.get('origin_workflow') == 'trade_for' or (requested_mode is not RepairMode.ALTERNATIVE_TARGET and not younger_target_change)
    enriched = dict(payload)
    protected = {str(item) for item in payload.get("protected_assets") or ()}
    excluded = {str(item) for item in payload.get("excluded_assets") or ()}
    active_assets = workspace["pools"].get(active_id, ())
    all_assets = tuple(asset for pool in workspace["pools"].values() for asset in pool)
    by_id = {asset.asset_id: asset for asset in all_assets}
    exact_asset = payload.get('constraint_asset_id')
    if exact_asset:
        if exact_asset not in {a.asset_id for a in active_assets}:
            raise ValueError('Select an exact owned asset for this adjustment constraint.')
        if ('this pick' in lowered and by_id[exact_asset].kind != 'pick') or ('this player' in lowered and by_id[exact_asset].kind != 'player'):
            raise ValueError('The selected exact asset does not match the requested player/pick constraint.')
        if any(prefix in lowered for prefix in ('keep', 'protect', 'do not trade', "don't trade")):
            protected.add(exact_asset)
        elif any(prefix in lowered for prefix in ('replace', 'exclude')):
            excluded.add(exact_asset)
    no_picks = not exact_asset and any(text in lowered for text in ('do not trade picks', "don't trade picks", 'no outgoing picks'))
    if no_picks:
        protected.update(a.asset_id for a in active_assets if a.kind == 'pick')
    for asset in active_assets:
        label = asset.label.casefold()
        if any(f'{prefix}{label}' in lowered for prefix in ("don't trade ", "do not trade ", "keep ", "protect ")):
            protected.add(asset.asset_id)
    for asset in all_assets:
        label = asset.label.casefold()
        if any(f'{prefix}{label}' in lowered for prefix in ("replace ", "exclude ", "not this ")):
            excluded.add(asset.asset_id)
    enriched["protected_assets"] = sorted(protected)
    enriched["excluded_assets"] = sorted(excluded)
    unresolved_reference = (
        any(prefix in lowered for prefix in ("don't trade", "do not trade", "keep ", "protect ")) and not protected and not no_picks
    ) or (any(prefix in lowered for prefix in ("replace ", "exclude ", "not this ")) and not excluded)
    if unresolved_reference:
        return {
            "instruction": instruction,
            "requested_mode": requested_mode.value,
            "returned_modes": [],
            "target_preservation_required": target_preservation_required,
            "count": 0,
            "results": [],
            "quiet_state": "Choose or name the specific player or pick so DTOS can apply that constraint safely.",
            "calculated": True,
            "provider_requests": 0,
            "asset_market_constructions": 0,
            "constraints": {"protected_assets": sorted(protected), "excluded_assets": sorted(excluded)},
            "interpretation_error": "specific_asset_required",
            "target_asset_ids": sorted(original_received),
            "target_preserved": None,
            "search_completed": False,
        }
    required_outgoing = set()
    if payload.get('origin_workflow') == 'shop':
        target = str(payload.get('origin_asset_id') or '')
        if target not in original_sent:
            raise ValueError('The original shopped asset must identify an outgoing asset in this proposal.')
        required_outgoing.add(target)
    enriched['required_outgoing_assets'] = sorted(required_outgoing)
    outgoing_pick_required = 'add outgoing pick' in lowered
    if (protected & excluded or (no_picks and outgoing_pick_required)
            or required_outgoing & (protected | excluded)
            or (target_preservation_required and original_received & excluded)):
        blocking_ids = sorted((protected & excluded) | (required_outgoing & (protected | excluded))
                              | (original_received & excluded)
                              | (protected if no_picks and outgoing_pick_required else set()))
        blocking_names = ', '.join(f'{by_id[item].label if item in by_id else item} ({item})' for item in blocking_ids)
        return {'instruction': instruction, 'requested_mode': requested_mode.value, 'returned_modes': [],
                'count': 0, 'results': [], 'state': 'CONSTRAINT_CONFLICT',
                'quiet_state': 'The constraint conflicts with the preserved trade objective. Change the objective explicitly.',
                'search_completed': False, 'target_preserved': None,
                'constraints': {'protected_assets': sorted(protected), 'excluded_assets': sorted(excluded)},
                'blocking_asset_ids': blocking_ids,
                'conflict_explanation': f'Your exact lock on {blocking_names} conflicts with the required trade objective. No package was evaluated for this conflicting request.',
                'smallest_optional_relaxation': f'Remove the conflicting exact lock on {blocking_names}, or explicitly choose a different trade objective.'}
    original_sent_assets = tuple(by_id[item] for item in original_sent if item in by_id)
    original_received_assets = tuple(by_id[item] for item in original_received if item in by_id)
    requested_position = next((position for position in ("WR", "RB", "QB", "TE") if f"{position.casefold()}s instead" in lowered or f"{position.casefold()} instead" in lowered or f"use {position.casefold()}" in lowered), None)
    requested_kind = "pick" if "pick" in lowered and "instead" in lowered else None
    add_pick = "add a pick" in lowered or 'add pick' in lowered or outgoing_pick_required
    another_player = "another player back" in lowered or "get player back" in lowered
    expand = "expand" in lowered or "bigger deal" in lowered
    younger = "younger" in lowered
    win_now = "win-now" in lowered or "win now" in lowered
    enriched['replacement_position'] = requested_position
    enriched['replacement_kind'] = requested_kind
    enriched['addition_kind'] = 'pick' if add_pick else None
    if cheaper:
        # Cost repair keeps the current negotiation objective even if another
        # instruction also asks about target alternatives.
        target_preservation_required = True
        missing_prices = [a.asset_id for a in (*original_sent_assets, *original_received_assets)
                          if market_cost((a,)) is None]
        if missing_prices:
            return {'instruction': instruction, 'requested_mode': requested_mode.value,
                'returned_modes': [], 'count': 0, 'results': [], 'near_misses': [],
                'preview_only': True, 'original_proposal': {k: payload[k] for k in
                    ('active_roster_id', 'partner_roster_id', 'assets_sent', 'assets_received')},
                'state': 'MISSING_REQUIRED_EVIDENCE', 'result_state': 'MISSING REQUIRED EVIDENCE',
                'quiet_state': 'A cheaper comparison is unavailable: required canonical Market prices are missing for '
                    + ', '.join(f'{by_id[i].label} ({i})' for i in missing_prices) + '.',
                'constraints': {'protected_assets': sorted(protected), 'excluded_assets': sorted(excluded)},
                'target_preservation_required': True, 'target_asset_ids': sorted(original_received),
                'target_preserved': None, 'search_completed': False, 'calculated': True,
                'provider_requests': 0, 'asset_market_constructions': 0,
                'search_evidence': {'full_evaluations': 0, 'evaluated': 0,
                    'evaluation_budget': REPAIR_EVALUATION_BUDGET, 'budget_reached': False,
                    'missing_asset_ids': missing_prices, 'repair_stop_reason': 'MISSING_CURRENT_MARKET_PRICE'}}
    original_started = perf_counter()
    assess_original = win_now or requested_mode is RepairMode.ALTERNATIVE_TARGET
    original_result = evaluate_trade_request(data, dict(payload, workflow='adjust', protected_assets=[], excluded_assets=[]), workspace=workspace,
                                            evidence_context=evidence_context, projection_reader=reader) if assess_original else None
    evaluation_count = 1 if assess_original else 0
    evaluation_seconds = perf_counter() - original_started if assess_original else 0.0
    from services.trade_search_policy import SearchFunnel, result_state
    from collections import Counter
    funnel = SearchFunnel(REPAIR_EVALUATION_BUDGET, [int(payload['partner_roster_id'])], workspace['pools'])
    construction_seconds = 0.0
    proposals = []
    repair_prunes, missing_candidates = Counter(), set()
    cheaper_count, credible_families = 0, set()
    repair_stop_reason = 'CONSTRUCTIONS_EXHAUSTED'
    candidates = []

    def proposal_stream():
        nonlocal construction_seconds, cheaper_count, repair_stop_reason
        seen = set()
        for phase in (range(3) if cheaper else range(1)):
            stage = perf_counter()
            diagnostics = {}
            if cheaper:
                batch, diagnostics = cheaper_phase(workspace, enriched, phase, seen)
                repair_prunes.update(diagnostics['prune_reason_counts'])
                cheaper_count += diagnostics['cheaper_by_price_candidates']
                missing_candidates.update(diagnostics['missing_asset_ids'])
            else:
                batch = _bounded_adjustment_candidates(workspace, enriched,
                    allow_target_change=not target_preservation_required, search_diagnostics=diagnostics)
            construction_seconds += perf_counter() - stage
            proposals.extend(batch)
            funnel.construction(int(payload['partner_roster_id']), batch, diagnostics)
            for proposal in batch:
                if cheaper and len(credible_families) >= REPAIR_OPTION_LIMIT:
                    repair_stop_reason = 'SUFFICIENT_USEFUL_ALTERNATIVES'
                    return
                if cheaper and evaluation_count >= funnel.budget:
                    repair_stop_reason = 'EVALUATION_BUDGET_EXHAUSTED'
                    return
                yield proposal
            if cheaper and len(credible_families) >= REPAIR_OPTION_LIMIT:
                repair_stop_reason = 'SUFFICIENT_USEFUL_ALTERNATIVES'
                return

    def prune(reason):
        funnel.counts['constructions_pruned'] += 1
        if cheaper:
            repair_prunes[reason] += 1

    for proposal in proposal_stream():
        # Instruction predicates precede expensive assessment; canonical quality
        # is never patched to satisfy a preference.
        if requested_position and not any(a.position == requested_position for a in proposal.assets_sent):
            prune('REQUESTED_OUTGOING_POSITION_NOT_MET')
            continue
        if requested_kind and not any(a.kind == requested_kind for a in proposal.assets_sent):
            prune('REQUESTED_OUTGOING_KIND_NOT_MET')
            continue
        sent_set = {a.asset_id for a in proposal.assets_sent}
        received_set = {a.asset_id for a in proposal.assets_received}
        if sent_set == original_sent and received_set == original_received:
            prune('UNCHANGED_CURRENT_PROPOSAL')
            continue
        if cheaper:
            invalid_objective = (required_outgoing - sent_set) or (original_received - received_set)
            if invalid_objective:
                prune('REQUIRED_SHOP_ANCHOR_MISSING' if required_outgoing - sent_set else 'REQUIRED_INCOMING_TARGET_MISSING')
                continue
            if protected & sent_set or excluded & (sent_set | received_set):
                prune('EXACT_LOCK_CONFLICT')
                continue
            cost = market_cost(proposal.assets_sent)
            if cost is None or cost >= market_cost(original_sent_assets):
                prune('MISSING_MARKET_PRICE' if cost is None else 'EQUAL_OR_HIGHER_OUTGOING_COST')
                continue
        if add_pick:
            old_picks = {a.asset_id for a in (*original_sent_assets, *original_received_assets) if a.kind == 'pick'}
            new_picks = {a.asset_id for a in (proposal.assets_sent if outgoing_pick_required else
                                             (*proposal.assets_sent, *proposal.assets_received)) if a.kind == 'pick'}
            if not new_picks - old_picks:
                prune('NO_ADDITIONAL_PICK')
                continue
        if another_player and not {a.asset_id for a in proposal.assets_received if a.kind == 'player'} - original_received:
            prune('NO_ADDITIONAL_RETURN_PLAYER')
            continue
        if expand and len(proposal.assets_sent) + len(proposal.assets_received) <= len(original_sent) + len(original_received):
            prune('EXPANDED_PACKAGE_REQUIRED')
            continue
        if younger:
            old_players = [a for a in original_received_assets if a.kind == 'player']
            new_players = [a for a in proposal.assets_received if a.kind == 'player']
            if (not old_players or not new_players or any(a.age is None for a in (*old_players, *new_players))
                    or sum(a.age for a in new_players) / len(new_players) >= sum(a.age for a in old_players) / len(old_players)):
                prune('YOUNGER_RETURN_NOT_SUPPORTED')
                continue
        stage = perf_counter()
        candidate_payload = _proposal_payload(proposal)
        if cheaper:
            candidate_payload.update(strategy=payload.get('strategy'),
                protected_assets=sorted(protected), excluded_assets=sorted(excluded))
        try:
            result = evaluate_trade_request(data, candidate_payload, workspace=workspace,
                evidence_context=evidence_context, projection_reader=reader)
        except TradeInputError as exc:
            if not cheaper:
                raise
            # Input gates are hard reasons, never an accepted cheaper preview.
            evaluation_seconds += perf_counter() - stage
            evaluation_count += 1
            funnel.counts['evaluated'] += 1
            field = 'missing_evidence' if exc.code == 'market_evidence_unavailable' else 'hard_invalid'
            funnel.counts[field] += 1
            funnel.reasons[exc.code] += 1
            continue
        evaluation_seconds += perf_counter() - stage
        evaluation_count += 1
        if not _trade_for_eligible(result['evaluation']):
            funnel.assessed(result)
            continue
        sent = set(result["proposal"]["assets_sent"])
        received = set(result["proposal"]["assets_received"])
        sent_assets = tuple(by_id[item] for item in sent)
        received_assets = tuple(by_id[item] for item in received)
        if requested_kind and not any(asset.kind == requested_kind for asset in sent_assets):
            funnel.assessed(result, filtered=True, filter_reason='REQUESTED_OUTGOING_KIND_NOT_MET')
            continue
        if requested_position and not any(asset.position == requested_position for asset in sent_assets):
            funnel.assessed(result, filtered=True, filter_reason='REQUESTED_OUTGOING_POSITION_NOT_MET')
            continue
        if add_pick and sum(asset.kind == "pick" for asset in (*sent_assets, *received_assets)) <= sum(asset.kind == "pick" for asset in (*original_sent_assets, *original_received_assets)):
            funnel.assessed(result, filtered=True, filter_reason='NO_ADDITIONAL_PICK')
            continue
        if another_player and sum(asset.kind == "player" for asset in received_assets) <= sum(asset.kind == "player" for asset in original_received_assets):
            funnel.assessed(result, filtered=True, filter_reason='NO_ADDITIONAL_RETURN_PLAYER')
            continue
        if expand and len(sent_assets) + len(received_assets) <= len(original_sent_assets) + len(original_received_assets):
            funnel.assessed(result, filtered=True, filter_reason='EXPANDED_PACKAGE_REQUIRED')
            continue
        if cheaper and sum(asset.trade_value for asset in sent_assets) >= sum(asset.trade_value for asset in original_sent_assets):
            funnel.assessed(result, filtered=True, filter_reason='LOWER_MARKET_COST_REQUIRED')
            continue
        if expand:
            packages = (result['evaluation'].get('dimensions') or {}).get('package_quality') or {}
            new_incoming = {a.asset_id.removeprefix('player:') for a in received_assets if a.kind == 'player' and a.asset_id not in original_received}
            new_outgoing = {a.asset_id.removeprefix('player:') for a in sent_assets if a.kind == 'player' and a.asset_id not in original_sent}
            if (not new_incoming and not new_outgoing
                    or not new_incoming.issubset((packages.get('active') or {}).get('incoming_lineup_contributors') or [])
                    or not new_outgoing.issubset((packages.get('partner') or {}).get('incoming_lineup_contributors') or [])):
                funnel.assessed(result, filtered=True, filter_reason='ADDED_PLAYER_HAS_NO_SUPPORTED_LINEUP_CONTRIBUTION')
                continue
        if win_now:
            def near(result):
                return (((result['evaluation'].get('dimensions') or {}).get('strategic_fit') or {}).get('active') or {}).get('horizons') or {}
            current, original = near(result), near(original_result)
            comparable = [(current.get(h) or {}, original.get(h) or {}) for h in ('current_week', 'next_n')]
            if (any(a.get('availability') != 'complete' or b.get('availability') != 'complete'
                    or a.get('weeks_requested') != b.get('weeks_requested')
                    or a.get('delta') is None or b.get('delta') is None for a, b in comparable)
                    or not any(a['delta'] > b['delta'] for a, b in comparable)
                    or any(a['delta'] < b['delta'] for a, b in comparable)):
                funnel.assessed(result, filtered=True, filter_reason='WIN_NOW_NO_SUPPORTED_NEAR_TERM_IMPROVEMENT')
                continue
            longer = [(current.get(h) or {}, original.get(h) or {}) for h in ('rest_of_regular_season', 'playoff_window')]
            if any(a.get('availability') == b.get('availability') == 'complete'
                   and a.get('delta') is not None and b.get('delta') is not None
                   and a['delta'] < b['delta'] for a, b in longer):
                funnel.assessed(result, filtered=True, filter_reason='WIN_NOW_SUPPORTED_LATER_HORIZON_REGRESSION')
                continue
            def depth(row):
                return (((row['evaluation'].get('dimensions') or {}).get('strategic_fit') or {}).get('active') or {}).get('reserve_slot_changes') or {}
            prior_depth, revised_depth = depth(original_result), depth(result)
            if any(revised_depth[w] < prior_depth[w] for w in revised_depth.keys() & prior_depth.keys()):
                funnel.assessed(result, filtered=True, filter_reason='WIN_NOW_RESERVE_COVERAGE_REGRESSION')
                continue
            def reserve_quality(row):
                return (((row['evaluation'].get('dimensions') or {}).get('package_quality') or {}).get('active') or {}).get('reserve_quality') or {}
            prior_quality, revised_quality = reserve_quality(original_result), reserve_quality(result)
            quality_comparable = bool(prior_quality.get('complete') and revised_quality.get('complete')
                and prior_quality.get('supported_weeks')
                and set(prior_quality['supported_weeks']) == set(revised_quality.get('supported_weeks') or [])
                and prior_quality.get('mean_weekly_delta') is not None
                and revised_quality.get('mean_weekly_delta') is not None)
            quality_regression = (bool(revised_quality.get('material_loss')
                and revised_quality['mean_weekly_delta'] < prior_quality['mean_weekly_delta'])
                if quality_comparable else None)
            # A supported starter upgrade may justify a reserve cost. Keep the
            # shared eligibility decision, disclose that cost, and prefer an
            # otherwise equivalent option that preserves replacement strength.
            result['adjustment_evidence'] = {'concept': (
                'supported_near_term_gain_with_disclosed_reserve_quality_tradeoff' if quality_regression
                else 'supported_near_term_gain_without_comparable_horizon_or_reserve_slot_regression'),
                'reserve_quality_comparison': {
                    'availability': 'supported' if quality_comparable else 'unavailable',
                    'original_mean_weekly_delta': prior_quality.get('mean_weekly_delta'),
                    'candidate_mean_weekly_delta': revised_quality.get('mean_weekly_delta'),
                    'material_regression': quality_regression},
                'unavailable_horizons': [name for name in ('rest_of_regular_season', 'playoff_window')
                                        if current.get(name, {}).get('availability') != 'complete'
                                        or original.get(name, {}).get('availability') != 'complete']}
        distance = len(sent ^ original_sent) + len(received ^ original_received)
        target_changed = not original_received.issubset(received)
        if target_changed:
            old_roles = {(a.kind, a.position if a.kind == 'player' else (a.season, a.round)) for a in original_received_assets}
            new_roles = {(a.kind, a.position if a.kind == 'player' else (a.season, a.round)) for a in received_assets}
            if not old_roles.issubset(new_roles):
                funnel.assessed(result, filtered=True, filter_reason='TARGET_ROLE_OR_POSITION_CHANGED')
                continue
            result['objective_evidence'] = {'scope': 'same requested asset role/position or pick year/round',
                                           'target_changed': True, 'quality': 'shared evaluator, not role matching'}
        funnel.assessed(result)
        if cheaper:
            before = market_cost(original_sent_assets)
            after = market_cost(sent_assets)
            result['adjustment_evidence'] = {'concept': 'strictly_lower_canonical_outgoing_market_cost',
                'current_outgoing_cost': before, 'alternative_outgoing_cost': after,
                'market_cost_reduction': before - after, 'strategy_changes_prices': False}
            credible_families.add(repair_family(result['proposal'], by_id))
        candidates.append((distance, target_changed, abs(1 - result["evaluation"]["values"]["ratio"]), result))
    if cheaper:
        from services.trade_search_policy import rank_key
        candidates.sort(key=lambda row: (row[0], market_cost(tuple(by_id[i] for i in row[3]['proposal']['assets_sent'])), rank_key(row[3])))
        distinct = {}
        for row in candidates:
            distinct.setdefault(repair_family(row[3]['proposal'], by_id), row)
        candidates = list(distinct.values())
    else:
        def reserve_order(row):
            comparison = (row[3].get('adjustment_evidence') or {}).get('reserve_quality_comparison') or {}
            mean = comparison.get('candidate_mean_weekly_delta') if comparison.get('availability') == 'supported' else None
            return (mean is None, bool(comparison.get('material_regression')), -mean if mean is not None else 0)
        candidates.sort(key=lambda row: (row[0], row[2], reserve_order(row), package_identity_order(row[3])))
    target_preserving = [row for row in candidates if not row[1]]
    closest_rows = candidates if younger_target_change else target_preserving
    closest = closest_rows[0][3] if closest_rows else None
    def construction_signature(ids):
        return sorted((a.kind, a.asset_id if a.kind == 'player' else
                       str((a.season, a.round, a.projected_range, a.exact_slot))) for a in (by_id[i] for i in ids))
    original_signature = (construction_signature(original_sent), construction_signature(original_received))
    materially_different = next((row[3] for row in target_preserving if row[0] >= 2 and
        (construction_signature(row[3]['proposal']['assets_sent']), construction_signature(row[3]['proposal']['assets_received'])) != original_signature), None)
    original_credible = bool(original_result and _trade_for_eligible(original_result['evaluation'])
                             and not original_sent & (protected | excluded) and not original_received & excluded)
    alternative_target = next((row[3] for row in candidates if row[1]), None) if not target_preserving and not original_credible else None
    options: list[dict[str, Any]] = []
    if requested_mode is RepairMode.MAKE_THIS_TRADE_WORK and closest:
        closest["repair_type"] = "MAKE THIS TRADE WORK"
        for _, _, _, row in closest_rows[:3]:
            row['repair_type'] = 'MAKE THIS TRADE WORK'
            options.append(row)
    if requested_mode is RepairMode.ALTERNATIVE_CONSTRUCTION and materially_different:
        materially_different["repair_type"] = "ALTERNATIVE CONSTRUCTION"
        options.append(materially_different)
    if requested_mode is RepairMode.ALTERNATIVE_TARGET and alternative_target:
        alternative_target["repair_type"] = "ALTERNATIVE TARGET"
        options.append(alternative_target)
    target_preserved = (
        all(original_received.issubset(row["proposal"]["assets_received"]) for row in options)
        if options else None
    )
    no_path = {
        RepairMode.MAKE_THIS_TRADE_WORK: "No realistic target-preserving repair clears the current ownership, market, package-quality, and bilateral gates.",
        RepairMode.ALTERNATIVE_CONSTRUCTION: "No materially different target-preserving construction clears the current quality gates.",
        RepairMode.ALTERNATIVE_TARGET: "No realistic alternative target clears the current quality gates.",
    }[requested_mode]
    if requested_mode is RepairMode.ALTERNATIVE_TARGET and (original_credible or target_preserving):
        no_path = 'A credible original-target construction exists; an alternative target is not needed for repair.'
    repair_diagnostics = {}
    if cheaper:
        repair_diagnostics = {'repair_objective': 'MAKE_IT_CHEAPER',
            'current_outgoing_market_cost': market_cost(original_sent_assets),
            'cheaper_by_price_candidates': cheaper_count, 'prune_reason_counts': dict(repair_prunes),
            'lock_conflict': repair_prunes['EXACT_LOCK_CONFLICT'],
            'missing_market_price_before_evaluation': repair_prunes['MISSING_MARKET_PRICE'],
            'hard_invalid_before_evaluation': sum(repair_prunes[k] for k in
                ('ASSET_NOT_OWNED', 'INVALID_PICK_IDENTITY', 'DUPLICATE_ASSET', 'EMPTY_OUTGOING_PACKAGE')),
            'missing_asset_ids': sorted(missing_candidates), 'credible_cheaper': funnel.counts['eligible'],
            'repair_stop_reason': repair_stop_reason,
            'unevaluated_constructions': max(0, funnel.counts['constructions_generated']
                - funnel.counts['constructions_pruned'] - funnel.counts['evaluated']),
            'additional_current_offer_evaluations': int(assess_original)}
        repair_diagnostics['budget_reached'] = evaluation_count >= funnel.budget
        no_path = no_cheaper_reason(funnel, repair_diagnostics)
        if missing_candidates:
            no_path += ' Missing prices: ' + ', '.join(by_id[i].label for i in sorted(missing_candidates)) + '.'
    if _trade_search_boundary(data) != boundary:
        raise TradeInputError('canonical_evidence_changed', 'Canonical evidence changed during adjustment. Refresh and try again.')
    return _with_lineup_details(data, {
        "instruction": instruction,
        "requested_mode": requested_mode.value,
        "returned_modes": [requested_mode.value for _ in options],
        "target_preservation_required": target_preservation_required,
        "count": len(options),
        "results": options,
        "preview_only": True, "original_proposal": {k: payload[k] for k in ('active_roster_id', 'partner_roster_id', 'assets_sent', 'assets_received')},
        "near_misses": funnel.near(), "result_state": result_state(funnel, options),
        "quiet_state": None if options else no_path,
        "search_completed": True,
        "next_valid_actions": (
            ["ALTERNATIVE_CONSTRUCTION", "ALTERNATIVE_TARGET", "RELAX_CONSTRAINTS"]
            if target_preservation_required and not options else []
        ),
        "calculated": True,
        "provider_requests": 0,
        "asset_market_constructions": 0,
        "constraints": {"protected_assets": sorted(protected), "excluded_assets": sorted(excluded)},
        "target_asset_ids": sorted(original_received),
        "target_preserved": target_preserved,
        'state': 'ADJUSTMENT_AVAILABLE' if options else 'NO_CREDIBLE_ADJUSTMENT',
        'search_evidence': {**funnel.result(len(options)), 'stages': funnel.stages, 'constructed': len(proposals), 'full_evaluations': evaluation_count,
            **repair_diagnostics,
            'projection_weeks_read': len(reader.weeks), 'provider_requests': 0, 'durable_writes': 0,
            'reuse': reader.lineup_memo.status(),
            'timings_seconds': {'construction': construction_seconds, 'shared_evaluation': evaluation_seconds,
                               'total': perf_counter() - started}},
    }, reader)


def create_trade_alternatives(data: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """Return up to three distinct, editable approaches to the same negotiation goal."""
    payload = generated_personal_payload(payload)
    boundary = _trade_search_boundary(data)
    reader = _SearchProjectionReader(_trade_projection_service(data), defer_lineup_details=True)
    active_id = int(payload.get("active_roster_id") or 0)
    workspace = build_trade_workspace(data, active_id)
    workspace = personal_workspace(workspace, payload)
    _requested_strategy(workspace, payload)
    evidence_context = build_trade_evidence_context(
        data, (asset for pool in workspace["pools"].values() for asset in pool),
    )
    by_id = {asset.asset_id: asset for pool in workspace["pools"].values() for asset in pool}
    sent_ids = tuple(str(item) for item in payload.get("assets_sent") or ())
    received_ids = tuple(str(item) for item in payload.get("assets_received") or ())
    if not sent_ids or not received_ids or any(item not in by_id for item in (*sent_ids, *received_ids)):
        raise ValueError("Build a Trade alternatives require one valid asset on each side.")
    validate_trade_ownership(workspace, payload)
    _require_acquisition_prices(tuple(by_id[item] for item in (*sent_ids, *received_ids)))
    key_asset_id = str(payload.get("protected_asset_id") or max((by_id[item] for item in sent_ids), key=lambda asset: (asset.trade_value, asset.asset_id)).asset_id)
    target_id = max((by_id[item] for item in received_ids), key=lambda asset: (asset.trade_value, asset.asset_id)).asset_id
    original = (frozenset(sent_ids), frozenset(received_ids))
    assessed_packages = {}
    from services.trade_search_policy import SearchFunnel, result_state
    funnel = SearchFunnel(160, [int(payload['partner_roster_id'])], workspace['pools'])
    if payload.get('origin_workflow') == 'shop':
        shop_asset = payload.get('origin_asset_id')
        if shop_asset not in sent_ids:
            raise ValueError('Alternative must preserve the exact original Shop asset.')
        payload = dict(payload, required_outgoing_assets=[shop_asset])

    def evaluated(candidate_payload: dict[str, Any]) -> list[dict[str, Any]]:
        rows = []
        diagnostics = {}
        proposals = _bounded_adjustment_candidates(workspace, candidate_payload, search_diagnostics=diagnostics)
        funnel.construction(int(payload['partner_roster_id']), proposals, diagnostics)
        for proposal in proposals:
            from copy import deepcopy
            key = (proposal.active_roster_id, proposal.partner_roster_id,
                   tuple(sorted(a.asset_id for a in proposal.assets_sent)),
                   tuple(sorted(a.asset_id for a in proposal.assets_received)))
            if key not in assessed_packages:
                if len(assessed_packages) >= funnel.budget:
                    continue
                assessed_packages[key] = evaluate_trade_request(
                    data, _proposal_payload(proposal, "create_alternative"),
                    workspace=workspace, evidence_context=evidence_context, projection_reader=reader,
                )
                funnel.assessed(assessed_packages[key])
            result = deepcopy(assessed_packages[key])
            if _trade_for_eligible(result['evaluation']):
                rows.append(result)
        rows.sort(key=lambda row: (abs(1 - row["evaluation"]["values"]["ratio"]), package_identity_order(row)))
        return rows

    all_rows = evaluated(payload)
    protected_payload = {**payload, "protected_assets": sorted({*payload.get("protected_assets", ()), key_asset_id})}
    protected_rows = evaluated(protected_payload)
    chosen: list[dict[str, Any]] = []
    seen: set[tuple[frozenset[str], frozenset[str]]] = set()

    def choose(rows: list[dict[str, Any]], label: str, predicate) -> None:
        for row in rows:
            sent = frozenset(row["proposal"]["assets_sent"])
            received = frozenset(row["proposal"]["assets_received"])
            identity = (sent, received)
            if identity == original or identity in seen or not predicate(sent, received):
                continue
            row["alternative_type"] = label
            row["protected_asset_id"] = key_asset_id
            row["target_asset_id"] = target_id
            chosen.append(row)
            seen.add(identity)
            return

    choose(protected_rows, f"KEEP {by_id[key_asset_id].label.upper()}", lambda sent, received: key_asset_id not in sent and target_id in received)
    choose(all_rows, "SAME TARGET, DIFFERENT PACKAGE", lambda sent, received: target_id in received and len(sent ^ original[0]) + len(received ^ original[1]) >= 2)
    choose(all_rows, "EXPAND THE DEAL", lambda sent, received: len(sent) + len(received) > len(sent_ids) + len(received_ids))
    if _trade_search_boundary(data) != boundary:
        raise TradeInputError('canonical_evidence_changed', 'Canonical evidence changed during alternative construction. Refresh and try again.')
    return _with_lineup_details(data, {
        "count": len(chosen[:3]), "results": chosen[:3], "protected_asset_id": key_asset_id,
        "preview_only": True, "original_proposal": {k: payload[k] for k in ('active_roster_id', 'partner_roster_id', 'assets_sent', 'assets_received')},
        "near_misses": funnel.near(), "result_state": result_state(funnel, chosen[:3]),
        "search_evidence": {**funnel.result(len(chosen[:3])), 'full_evaluations': len(assessed_packages)},
        "target_asset_id": target_id, "calculated": True, "provider_requests": 0,
        "asset_market_constructions": 0,
        "quiet_state": None if chosen else "No credible alternative within the bounded search. Review the evaluated packages and their blockers.",
    }, reader)


def _distinct_trade_for_offers(rows, by_id):
    """Keep distinct player theses, not nominal substitutions of equivalent picks.

    Identity remains intact in each offer. This groups presentation choices only;
    it does not rewrite pick prices, ranges, ownership or evaluator conclusions.
    """
    def signature(ids):
        parts = []
        for asset_id in ids:
            asset = by_id[asset_id]
            parts.append(('player', asset_id) if asset.kind == 'player' else
                         ('pick', str(asset.season), str(asset.round), str(asset.projected_range), str(asset.exact_slot)))
        return tuple(sorted(parts))
    seen, distinct = set(), []
    for row in rows:
        proposal = row['proposal']
        key = (signature(proposal['assets_sent']), signature(proposal['assets_received']))
        if key not in seen:
            seen.add(key)
            distinct.append(row)
    return distinct


def _trade_for_eligible(evaluation: dict[str, Any]) -> bool:
    """Target acquisition may be optional; never reinterpret the shared judgment."""
    if package_blocks_recommendation(evaluation) or (evaluation.get('franchise_decision') or {}).get('withhold'):
        return False
    if evaluation.get('generated_trade_eligible'):
        return True
    if evaluation.get('recommendation') != 'FAIR / OPTIONAL':
        return False
    dimensions = evaluation.get('dimensions') or {}
    return bool(
        evaluation.get('legal')
        and (evaluation.get('legality') or {}).get('execution_status') == 'NO IDENTIFIED OWNERSHIP OR CAPACITY BLOCKER'
        and (dimensions.get('counterparty_plausibility') or {}).get('assessment') in ('STRONG', 'PLAUSIBLE')
        and (dimensions.get('confidence') or {}).get('assessment') in ('MEDIUM', 'HIGH')
    )


def _trade_projection_service(data):
    from src.platform.league_context import current_league_context
    from src.core.projection_intelligence import projection_service
    runtime = current_league_context()
    league_id = str((data.get('league') or {}).get('league_id') or '')
    if runtime is not None and runtime.league_id != league_id:
        raise TradeInputError('workspace_context_changed', 'Trade search league context changed. Refresh and try again.')
    return runtime.projection if runtime is not None else projection_service


def _record_offer_evidence(evaluation, league_id, *, slot_details=True, manual=None, prepared=None):
    from services.trade_evidence_limits import evidence_limitations
    from services.trade_explanation import render_trade_explanation
    from services.trade_lineup_detail import lineup_detail_view, recorded_lineup_summary

    view = None
    if slot_details:
        from services.trade_lineup_evidence import completed_lineup_admissions
        admissions = completed_lineup_admissions(evaluation)
        view = lineup_detail_view(evaluation, admissions=admissions)
        from services.trade_depth import decision_depth
        data, protected = None, None
        if manual:
            data, payload, context = manual
            protected = set(payload.get('protected_assets') or ())
            protected.update(k for k, flags in (context.get('preferences') or {}).items() if flags.get('protect'))
        from services.trade_strategy_review import review
        depth = evaluation.get('decision_depth') or decision_depth(evaluation, view, data, protected)
        guidance = review(evaluation, view, data or prepared or {}, depth, admissions)
        if guidance.get('lead') or guidance.get('lines'):
            depth['strategy'] = guidance
        if depth:
            evaluation['decision_depth'] = depth
        evaluation['evidence_limitations'] = evidence_limitations(evaluation, lineup_view=view)
        if (summary := recorded_lineup_summary(evaluation, view)) is not None:
            evaluation['recorded_lineup_summary'] = summary
    evaluation['explanation_html'] = render_trade_explanation(
        evaluation, league_id=league_id, _slot_details=slot_details, _slot_view=view)


def _with_lineup_details(data, response, reader):
    """Materialize only returned assessments, never all 180 searched packages.

    Reuse the request's pinned weekly handles and completed assignments. This
    does not reevaluate a package or change any admission/ranking decision.
    """
    from types import SimpleNamespace
    from services.trade_lineup_detail import bind_lineup_details
    seen = set()

    pending = [response]
    while pending:
        row = pending.pop()
        if not isinstance(row, dict) or id(row) in seen:
            continue
        seen.add(id(row))
        e, proposal = row.get('evaluation'), row.get('proposal')
        lid = (((e or {}).get('provenance') or {}).get('inputs') or {}).get('league_id')
        # Legacy/incomplete retained assessments have no trustworthy binding.
        # Leave them qualified as recorded; never fabricate a source identity.
        if e and proposal and lid and not e.get('lineup_detail_context'):
            trade_checkpoint()
            presented = row.get('proposal_presentation') or {}
            kinds = {a['asset_id']: a.get('kind') for a in
                     (*presented.get('send', []), *presented.get('receive', []))}
            ids = (*proposal.get('assets_sent', []), *proposal.get('assets_received', []))
            if reader and all(kinds.get(pid) in {'player', 'pick'} for pid in ids):
                p = SimpleNamespace(active_roster_id=proposal['active_roster_id'],
                    partner_roster_id=proposal['partner_roster_id'],
                    assets_sent=tuple(SimpleNamespace(asset_id=pid, kind=kinds[pid]) for pid in proposal['assets_sent']),
                    assets_received=tuple(SimpleNamespace(asset_id=pid, kind=kinds[pid]) for pid in proposal['assets_received']))
                bind_lineup_details(data, e, reader, p)
            _record_offer_evidence(e, lid, prepared=data)
        for key in ('results', 'near_misses', 'exploratory_results', 'other_trade_ideas', 'variants', 'markets', 'returns'):
            pending.extend(row.get(key) or [])
    return response


class _SearchProjectionReader:
    """Request-local immutable-generation reads; no cross-search cache/storage."""
    def __init__(self, service, *, reuse_scope=None, defer_lineup_details=False):
        from datetime import datetime, timezone
        from src.core.intelligence import SearchLineupMemo
        self.service = service
        self.pinned = service.snapshot()
        self.weeks = {}
        self.timing_observed_at = datetime.now(timezone.utc)
        self.timing_evidence = {}
        self.offer_profiles = {}
        self.timing_rows = []
        self.defer_lineup_details = defer_lineup_details
        self.lineup_memo = SearchLineupMemo(reuse_scope if reuse_scope is not None else object())
        self.lineup_solver = self.lineup_memo.solve

    def snapshot(self):
        return self.pinned

    def week_snapshot(self, week, *, generation_snapshot):
        if generation_snapshot is not self.pinned:
            raise ValueError('Projection search generation mismatch')
        if week not in self.weeks:
            self.weeks[week] = self.service.week_snapshot(week, generation_snapshot=self.pinned)
        return self.weeks[week]


def _search_reader(data, payload, boundary):
    from services.trade_workspace_context import workspace_context
    binding = workspace_context(data, int(payload.get('active_roster_id') or 0))['binding']
    return _SearchProjectionReader(_trade_projection_service(data), reuse_scope=(binding, boundary), defer_lineup_details=True)


def _trade_search_boundary(data: dict[str, Any]) -> str:
    """Ephemeral consistency guard; never persist source payloads or this digest.

    The request already owns a canonical league read. Include all its inputs so
    an in-place update cannot silently escape a hand-maintained generation list.
    Projection publication is separate from the league data object.
    """
    service = _trade_projection_service(data)
    snapshot = service.snapshot() or {}
    identity = {key: snapshot.get(key) for key in (
        'league_id', 'projection_snapshot_id', 'horizon_generation', 'schema_version',
        'model_version', 'contract_version', 'semantic_policy_version', 'scoring_profile_id')}
    return sha256(json.dumps((data, identity), sort_keys=True, separators=(',', ':'), default=str).encode()).hexdigest()


def generate_trade_workflow(data: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """Bounded generation adapter; manual analysis remains available for any construction."""
    trade_checkpoint()
    payload = generated_personal_payload(payload)
    started = perf_counter()
    active_id = int(payload.get("active_roster_id") or 0)
    workflow = str(payload.get("workflow") or "recommended")
    if workflow == 'recommended':
        return _generate_recommended(data, payload)
    from services.trade_search_guidance import search_guidance, summary_text
    targeted_search = workflow in {'trade_for', 'shop'}
    if workflow not in {"trade_for", "shop", "recommended"}:
        raise ValueError("Generated workflow must be trade_for, shop, or recommended.")
    target = str(payload.get("asset_id") or "")
    if targeted_search and not target:
        raise ValueError('Targeted trade search requires a specific canonical asset.')
    validate_targeted_player_action(data, target, active_id, workflow)
    protected = {str(item) for item in payload.get("protected_assets") or ()}
    excluded = {str(item) for item in payload.get("excluded_assets") or ()}
    boundary = _trade_search_boundary(data) if targeted_search else None
    projection_reader = _search_reader(data, payload, boundary) if targeted_search else None
    workspace = build_trade_workspace(data, active_id)
    workspace = personal_workspace(workspace, payload)
    _requested_strategy(workspace, payload)
    teams = {int(team.get("roster_id") or 0): team for team in workspace["teams"]}
    ownership = {asset.asset_id: roster_id for roster_id, pool in workspace["pools"].items() for asset in pool}
    if target and target not in ownership:
        raise ValueError("The selected trade asset is no longer available in the canonical league context.")
    if workflow == "shop" and target and ownership[target] != active_id:
        raise ValueError("Shop Asset requires an asset currently owned by the active Front Office.")
    if workflow == "trade_for" and target and ownership[target] == active_id:
        raise ValueError("Trade For requires an asset currently owned by another franchise.")
    partner_ids = [ownership[target]] if workflow == "trade_for" and target else [identifier for identifier in sorted(teams) if identifier != active_id]
    requested_partner = int(payload.get("partner_roster_id") or 0)
    if requested_partner:
        if requested_partner not in partner_ids:
            raise TradeInputError("legality_rejected", "The selected counterparty does not own the requested target or is not a valid trade partner.")
        partner_ids = [requested_partner]
    target_asset = next(a for a in workspace['pools'][ownership[target]] if a.asset_id == target)
    if (workflow == 'shop' and target in protected | excluded) or (workflow == 'trade_for' and target in excluded):
        objective = 'required outgoing Shop asset' if workflow == 'shop' else 'required incoming Trade For target'
        explanation = f'Your exact lock on {target_asset.label} conflicts with the {objective}. No package was evaluated for this conflicting request.'
        return {'workflow': workflow, 'target_asset_id': target, 'count': 0, 'results': [],
                'state': 'CONSTRAINT_CONFLICT', 'result_state': 'CONSTRAINT CONFLICT',
                'quiet_state': explanation, 'conflict_explanation': explanation,
                'blocking_asset_ids': [target],
                'smallest_optional_relaxation': f'Remove the conflicting exact lock on {target_asset.label}, or explicitly choose a different trade objective.',
                'constraints': {'protected_assets': sorted(protected), 'excluded_assets': sorted(excluded)},
                'search_completed': False, 'search_evidence': {'full_evaluations': 0, 'bounded': True},
                **({'markets': []} if workflow == 'shop' else {}), 'provider_requests': 0}
    if target_asset.trade_value is None:
        message = 'Canonical Market price is unavailable for the selected exact asset.'
        context = personal_context(payload, workspace)
        if context.get('mode') == 'custom':
            from services.personal_rankings import trade_custom_price_reason
            message = (f'Custom price unavailable. {trade_custom_price_reason(context, target)} '
                       'Review My DTOS or switch to Neutral to check the Market price.')
        return {'workflow': workflow, 'target_asset_id': target, 'count': 0, 'results': [],
                'result_state': 'MISSING REQUIRED EVIDENCE', 'quiet_state': message,
                'search_evidence': {'full_evaluations': 0, 'missing_asset_ids': [target], 'bounded': True,
                    'stages': [{'partner_id': ownership[target], 'stage': 'required_target_market_evidence',
                                'unavailable_target_price': True, 'constructed_candidates': 0}]},
                'constraints': {'protected_assets': sorted(protected), 'excluded_assets': sorted(excluded)},
                **({'markets': []} if workflow == 'shop' else {}), 'provider_requests': 0}
    # Use the same verified ownership and active-slot arithmetic as Recommended.
    # Incomplete capacity evidence always defers to bilateral evaluation.
    from services.trade_candidate_admission import admit_workspace
    workspace = admit_workspace(data, workspace, projection_reader.snapshot())
    admission = workspace['candidate_admission']
    if target_asset not in workspace['pools'][ownership[target]]:
        raise TradeInputError('ownership_changed', 'Verify the current owner of the selected asset.', (target,))
    eligible_partner_ids = tuple(partner_ids)
    shop_preference = None
    shop_discovery = []
    shop_markets = []
    if workflow == 'shop':
        from services.shop_asset_search import preference, discover, unsupported_requirement
        shop_preference = preference(payload)
        unsupported = unsupported_requirement(workspace, partner_ids, shop_preference, excluded)
        if unsupported:
            return {'workflow': 'shop', 'count': 0, 'results': [], 'markets': [], 'shop_preference': shop_preference,
                    'result_state': 'UNSUPPORTED GOAL', 'quiet_state': unsupported,
                    'search_evidence': {'full_evaluations': 0, 'bounded': True}, 'provider_requests': 0}
        target_asset = next(a for a in workspace['pools'][active_id] if a.asset_id == target)
        shop_discovery = discover(workspace, partner_ids, target_asset, shop_preference, excluded)
        if target in protected | excluded:
            for row in shop_discovery:
                row['discovered'] = False
                row['reasons'].append('SHOPPED_ASSET_PROTECTED_OR_EXCLUDED')
        partner_ids = [row['roster_id'] for row in shop_discovery if row['discovered']]
    generated = []
    evidence_context = build_trade_evidence_context(
        data, (asset for pool in workspace["pools"].values() for asset in pool),
    )
    proposals_considered = 0
    proposals_rejected = 0
    full_evaluations = 0
    generation_seconds = evaluation_seconds = 0.0
    stage_counts, rejection_reasons = [], {}
    from services.trade_search_policy import SearchFunnel, diverse_rows, result_state
    funnel = SearchFunnel(240, eligible_partner_ids, workspace['pools'])
    assessed = set()
    for phase in range(3):
        trade_checkpoint()
        for partner_id in partner_ids:
            generation_started = perf_counter()
            diagnostics = {}
            outgoing = tuple(a for a in workspace['pools'][active_id] if a.asset_id not in protected | excluded) if targeted_search else workspace['pools'][active_id]
            incoming = tuple(a for a in workspace['pools'][partner_id] if a.asset_id not in excluded) if targeted_search else workspace['pools'][partner_id]
            proposals = generate_proposals(
                active_id, partner_id,
                outgoing, incoming,
                required_sent_asset_id=target if workflow == "shop" else None,
                required_received_asset_id=target if workflow == "trade_for" else None,
                construction_only=targeted_search,
                search_diagnostics=diagnostics,
                search_phase=phase,
                candidate_admission=admission if admission.capacity_supported else None,
                construction_preference=evidence_context.construction_preference(partner_id),
                **({'return_preference': shop_preference} if workflow == 'shop' else {}),
            )
            if phase == 2 and workflow == 'trade_for':
                from services.trade_exchange_candidates import targeted_probes
                intent = workspace.get('requested_strategy') or teams[active_id].get('strategy')
                extra = targeted_probes(data, workspace, projection_reader, intent, target_asset,
                                        partner_id, outgoing, incoming, diagnostics)
                if extra:
                    proposals = (*proposals, *extra)
                    diagnostics['tier_down_probes'] = len(extra)
                    diagnostics['cheap_package_pairs_inspected'] += len(extra)
                    diagnostics['constructed_candidates'] = len(proposals)
            generation_seconds += perf_counter() - generation_started
            stage_counts.append({'partner_id': partner_id, 'initial_league_asset_universe': sum(len(p) for p in workspace['pools'].values()),
                                 'after_ownership': {'sent': len(workspace['pools'][active_id]), 'received': len(workspace['pools'][partner_id])},
                                 'after_constraints': {'sent': len(outgoing), 'received': len(incoming)}, **diagnostics})
            proposals_considered += len(proposals)
            funnel.construction(partner_id, proposals, diagnostics)
            for proposal in proposals:
                sent = tuple(asset.asset_id for asset in proposal.assets_sent)
                received = tuple(asset.asset_id for asset in proposal.assets_received)
                if protected.intersection(sent) or excluded.intersection((*sent, *received)):
                    continue
                if workflow == "trade_for" and target not in received:
                    continue
                if workflow == "shop" and target not in sent:
                    continue
                signature = (partner_id, tuple(sorted(sent)), tuple(sorted(received)))
                if signature in assessed or full_evaluations >= funnel.budget:
                    continue
                assessed.add(signature)
                evaluation_started = perf_counter()
                result = evaluate_trade_request(
                    data, _proposal_payload(proposal, workflow), workspace=workspace,
                    evidence_context=evidence_context,
                    **({'projection_reader': projection_reader} if targeted_search else {}),
                )
                evaluation_seconds += perf_counter() - evaluation_started
                full_evaluations += 1
                qualifies = funnel.assessed(result)
                if targeted_search and (result['evaluation'].get('franchise_decision') or {}).get('headline') == 'CHECK THE TIMING':
                    projection_reader.timing_rows.append(result)
                result['workflow_eligibility'] = {'workflow': workflow, 'eligible': qualifies}
                if qualifies:
                    result["partner_team_name"] = str(teams[partner_id].get("team_name") or teams[partner_id].get("owner") or "Unassigned Franchise")
                    generated.append(result)
                else:
                    proposals_rejected += 1
                    for reason in result['evaluation'].get('recommendation_trace', {}).get('rule_reasons', []):
                        rejection_reasons[reason] = rejection_reasons.get(reason, 0) + 1
                    plausibility = result['evaluation'].get('dimensions', {}).get('counterparty_plausibility', {}).get('assessment')
                    if plausibility in ('LOW', 'INSUFFICIENT EVIDENCE'):
                        key = 'COUNTERPARTY_' + plausibility.replace(' ', '_')
                        rejection_reasons[key] = rejection_reasons.get(key, 0) + 1
        assets = {a.asset_id: a for pool in workspace['pools'].values() for a in pool}
        if (len(diverse_rows(generated, assets, limit=5)) >= 5 or full_evaluations >= funnel.budget
                or not partner_ids or not any(a.asset_id not in protected | excluded for a in workspace['pools'][active_id])
                or projection_reader.snapshot() is None
                or (not generated and full_evaluations and funnel.counts['missing_evidence'] == full_evaluations)):
            break
    if workflow == 'trade_for':
        from services.trade_search_policy import rank_key
        from services.trade_for_acquisition import select_offers
        generated.sort(key=rank_key)
        generated = personal_order(generated, personal_context(payload))
        from services.trade_efficiency import compare
        generated = compare(generated, projection_reader, personal_context(payload))
        neutral = workspace.get('neutral_pools') or workspace['pools']
        neutral_assets = {a.asset_id: a for pool in neutral.values() for a in pool}
        generated = select_offers(generated, neutral_assets, target, _distinct_trade_for_offers)
    elif workflow == 'shop':
        from services.shop_asset_search import rank_returns
        assets = {a.asset_id: a for pool in workspace['pools'].values() for a in pool}
        markets = {}
        for row, ranking in rank_returns(generated, assets, shop_preference):
            row['shop_ranking_evidence'] = ranking
            markets.setdefault(row['proposal']['partner_roster_id'], []).append(row)
        for rid, rows in markets.items():
            from services.trade_efficiency import compare
            rows = compare(rows, projection_reader, personal_context(payload))
            distinct = _distinct_trade_for_offers(rows, assets)[:3]
            shop_markets.append({'counterparty_roster_id': rid, 'returns': distinct,
                'buyer_rationale': distinct[0]['evaluation']['dimensions']['counterparty_plausibility'],
                'ranking_basis': 'explicit shared dimensions; preference ordering, not an independent Shop score'})
        shop_markets = shop_markets[:5]
        generated = [market['returns'][0] for market in shop_markets]
    else:
        generated.sort(key=lambda row: (
            row["evaluation"]["values"]["ratio"] < 1,
            -int(row["evaluation"]["dimensions"]["historical_counterparty_evidence"]["score"]),
            abs(1 - row["evaluation"]["values"]["ratio"]),
            -int(row['evaluation']['dimensions'].get('league_partner_context', {}).get('soft_tie_break') or 0),
            package_identity_order(row),
        ))
    if workflow != 'trade_for':
        generated = personal_order(generated, personal_context(payload))
    for market in shop_markets:
        market['returns'] = personal_order(market['returns'], personal_context(payload))
    limit = 5 if workflow in {"shop", "recommended"} else 3
    next_paths = []
    closest_path = None
    locked_out = (workflow == 'trade_for' and not full_evaluations and bool(workspace['pools'][active_id])
                  and all(a.asset_id in protected or a.asset_id in excluded for a in workspace['pools'][active_id]))
    if not generated and workflow == "trade_for" and target:
        target_asset = next(asset for asset in workspace["pools"][ownership[target]] if asset.asset_id == target)
        next_paths = [
            ("No legitimate offer can be built in this bounded search. All your assets are protected or excluded."
             if locked_out else "No candidate in this bounded search cleared the shared bilateral evaluator."),
            "Review protected/excluded assets or inspect a specific construction in Build a Trade.",
        ]
        closest_path = {
            "target_asset_id": target,
            "target_value": target_asset.trade_value,
            "owner_roster_id": ownership[target],
            "guidance": next_paths[0],
            "availability": "target_context_only_not_a_verified_acquisition_path",
        }
    if targeted_search and _trade_search_boundary(data) != boundary:
        raise TradeInputError('canonical_evidence_changed', 'Canonical evidence changed during trade search. Refresh and run the search again.')
    shown = [row for market in shop_markets for row in market['returns']] if workflow == 'shop' else generated[:limit]
    # Optional returns are still populated Trade For / Shop results. Keep
    # their own assessment and reserve empty-state guidance for empty lists.
    summary = None
    if locked_out:
        # Restoring projections cannot produce an offer from an empty outgoing pool.
        summary = search_guidance(funnel, shown)
        summary['action'] = 'Review your search protections only if you want to offer an asset.'
    elif not shown:
        snapshot = projection_reader.snapshot()
        projection_available = bool(snapshot and str(snapshot.get('league_id')) == str(workspace['manager_context'].league_id))
        summary = search_guidance(funnel, shown, projection_available=projection_available)
        if admission.capacity_rejections and summary['status'] == 'no_packages':
            summary['action'] = 'Some packages required more roster space. Try a swap or include a pick instead of another player.'
    return _with_lineup_details(data, {
        "workflow": workflow, "target_asset_id": target or None,
        'search_guidance': summary,
        "result_state": "HARD INVALID" if target in excluded or (workflow == "shop" and target in protected) else result_state(funnel, generated[:limit]), "near_misses": funnel.near(),
        "count": min(len(generated), limit), "results": generated[:limit],
        "exploratory_results": funnel.explore({a.asset_id: a for pool in workspace["pools"].values() for a in pool}) if workflow == "trade_for" else [],
        "quiet_state": (next_paths[0] + ' ' + summary['action'] if locked_out
                        else summary_text(summary) if summary else None),
        **({'shop_preference': shop_preference, 'markets': shop_markets, 'counterparty_discovery': shop_discovery} if workflow == 'shop' else {}),
        "next_paths": next_paths,
        "closest_path": closest_path,
        "search_evidence": {
            **funnel.result(min(len(generated), limit)),
            'stages': stage_counts, 'rejection_reason_counts': rejection_reasons,
            'timings_seconds': {'candidate_generation': generation_seconds, 'shared_evaluation': evaluation_seconds,
                               'total_workflow': perf_counter() - started},
            'full_evaluations': full_evaluations,
            'construction_admission': admission.summary(),
            "partner_count": len(partner_ids),
            "package_shapes": max((row.get("shape_count", 6) for row in stage_counts), default=6),
            "proposals_considered": proposals_considered,
            "proposals_rejected": proposals_rejected,
            "result_count": min(len(generated), limit),
            "bounded": True,
            "behavior_profiles_loaded": len(evidence_context.behavior_by_roster),
            "trend_summaries_loaded": len(evidence_context.trends_by_asset),
            "historical_context_duration_ms": evidence_context.preparation_duration_ms,
            "reuse": projection_reader.lineup_memo.status(),
            "wrong_league_evidence_rejected": evidence_context.wrong_league_evidence_rejected,
            "wrong_league_evidence_consumed": evidence_context.wrong_league_evidence_consumed,
            "provider_requests": 0,
            "raw_history_scans": 0,
            "profile_rebuilds": 0,
            "trend_rebuilds": 0,
        },
        "generated_only_after_counterparty_gate": True,
        "provider_requests": 0,
        "asset_market_constructions": 0,
        "raw_history_scans": 0,
        "profile_rebuilds": 0,
        "trend_rebuilds": 0,
        "historical_context_generation": evidence_context.generation,
        "wrong_league_evidence_rejected": evidence_context.wrong_league_evidence_rejected,
        "wrong_league_evidence_consumed": evidence_context.wrong_league_evidence_consumed,
        "constraints": {"protected_assets": sorted(protected), "excluded_assets": sorted(excluded)},
    }, projection_reader)


def _generate_recommended(data, payload):
    """Progressive bounded discovery with actual evaluated near misses."""
    payload = generated_personal_payload(payload)
    from services.recommended_trade_search import session_constraints, discover, construct, family_identity, surface_evidence, zero_result_guidance
    from services.trade_search_policy import SearchFunnel, diverse_rows, result_state
    started = perf_counter()
    selected_filter, excluded_families = session_constraints(payload)
    from services.team_trade_need import requested_position, position_matches
    position = requested_position(data, payload.get('recommendation_position'))
    if payload.get('asset_id') or payload.get('partner_roster_id'):
        raise ValueError('Recommended Trades discovers its own targets and counterparties.')
    partner = payload.get('recommendation_partner')
    if partner is not None and (type(partner) is not int or partner <= 0):
        raise ValueError('Choose a supported trade partner in the selected league.')
    if selected_filter == 'sell_high':
        return {'workflow': 'recommended', 'recommendation_partner': partner, 'count': 0, 'results': [], 'result_state': 'UNSUPPORTED GOAL',
                'quiet_state': 'Sell High requires comparable Market movement and a supported sale rationale; that evidence is unavailable.',
                'search_evidence': {'full_evaluations': 0, 'bounded': True}, 'provider_requests': 0, 'durable_writes': 0}
    protected = {str(a) for a in payload.get('protected_assets') or []}
    excluded = {str(a) for a in payload.get('excluded_assets') or []}
    boundary = _trade_search_boundary(data)
    reader = _search_reader(data, payload, boundary)
    workspace = build_trade_workspace(data, int(payload.get('active_roster_id') or 0))
    partner_ids = sorted(rid for rid in workspace['pools'] if rid != workspace['active_roster_id'])
    if partner is not None:
        if partner not in partner_ids:
            raise TradeInputError('legality_rejected', 'The partner is unavailable in this league.')
        partner_ids = [partner]
    workspace = personal_workspace(workspace, payload)
    _requested_strategy(workspace, payload)
    from services.trade_candidate_admission import admit_workspace
    workspace = admit_workspace(data, workspace, reader.snapshot())
    assets = {a.asset_id: a for pool in workspace['pools'].values() for a in pool}
    projection_available = bool(reader.snapshot() and str(reader.snapshot().get('league_id')) == str(workspace['manager_context'].league_id))
    evidence_context = build_trade_evidence_context(data, assets.values())
    funnel = SearchFunnel(180, partner_ids, workspace['pools'])
    evaluated, constructed, seen = [], 0, set()
    construction_seconds = evaluation_seconds = derivation_seconds = 0.0
    tag = {'win_now': 'WIN-NOW OPPORTUNITY', 'value': 'VALUE OPPORTUNITY', 'roster_fit': 'ROSTER CONSTRUCTION',
           'future': 'FUTURE VALUE'}.get(selected_filter)
    discoveries = []
    preparation_seconds = perf_counter() - started
    for phase in range(3):
        trade_checkpoint()
        workspace['recover_upgrades'] = phase == 2 and not evaluated
        discovery = discover(data, workspace, reader, protected, excluded, max_theses=(6, 24, 48)[phase],
                             excluded_families=excluded_families, search_phase=phase,
                             **({'partner_ids': partner_ids} if partner is not None else {}))
        discoveries.append(discovery)
        # Round-robin theses across teams before considering variants.
        packages = []
        for thesis in discovery['theses']:
            trade_checkpoint()
            stage = perf_counter()
            diagnostics = {}
            proposals = construct(workspace, thesis, protected, excluded, search_phase=phase,
                                  search_diagnostics=diagnostics,
                                  construction_preference=evidence_context.construction_preference(thesis["partner_id"]))
            construction_seconds += perf_counter() - stage
            constructed += len(proposals)
            funnel.construction(thesis['partner_id'], proposals, diagnostics)
            packages.append((thesis, proposals))
        for index in range((3, 6, 8)[phase]):
            for thesis, proposals in packages:
                if index >= len(proposals) or len(seen) >= funnel.budget:
                    continue
                p = _proposal_payload(proposals[index], 'recommended')
                key = (p['partner_roster_id'], tuple(sorted(p['assets_sent'])), tuple(sorted(p['assets_received'])))
                if key in seen:
                    continue
                seen.add(key)
                stage = perf_counter()
                row = evaluate_trade_request(data, p, workspace=workspace, evidence_context=evidence_context, projection_reader=reader)
                evaluation_seconds += perf_counter() - stage
                stage = perf_counter()
                row['family_id'] = family_identity(workspace['manager_context'].league_id, row, assets)
                row['opportunity'] = surface_evidence(row)
                row['discovery_thesis'] = thesis
                derivation_seconds += perf_counter() - stage
                filtered = (row['family_id'] in excluded_families
                            or bool(tag and tag not in row['opportunity']['reason_tags'])
                            or not position_matches(row, assets, position))
                qualifies = funnel.assessed(row, filtered=filtered)
                if not filtered and (row['evaluation'].get('franchise_decision') or {}).get('headline') == 'CHECK THE TIMING':
                    reader.timing_rows.append(row)
                row['workflow_eligibility'] = {'workflow': 'recommended', 'eligible': qualifies}
                if qualifies:
                    evaluated.append(row)
        results = diverse_rows(evaluated, assets)
        if len(results) >= 5 or len(seen) >= funnel.budget or not projection_available:
            break
    from services.trade_efficiency import compare
    from services.trade_search_policy import rank_key
    ordered = compare(sorted(evaluated, key=rank_key), reader, personal_context(payload))
    rank = {id(r): i for i, r in enumerate(ordered)}
    results = personal_order(diverse_rows(ordered, assets, ranker=lambda r: rank[id(r)]), personal_context(payload))
    verification_started = perf_counter()
    if _trade_search_boundary(data) != boundary:
        raise TradeInputError('canonical_evidence_changed', 'Canonical evidence changed during recommendation discovery. Refresh and try again.')
    verification_seconds = perf_counter() - verification_started
    # Choose the bounded near-miss display from matching offers. Filtering only
    # after near() truncates could hide supported matching alternatives.
    if position:
        funnel.near_misses = [row for row in funnel.near_misses if position_matches(row, assets, position)]
    # Optional rows remain inspectable, but do not suppress the explanation
    # for a completed search with no qualified bilateral recommendations.
    guidance = None if any(r['evaluation'].get('generated_trade_eligible') is True
                           for row in results for r in (row, *row.get('variants', []))) else zero_result_guidance(
        funnel, discoveries, workspace, projection_available=projection_available,
        optional_count=sum(r.get('search_result_type') == 'OPTIONAL / LOWER-RANKED TRADE' for r in evaluated))
    return _with_lineup_details(data, {'workflow': 'recommended', 'count': len(results), 'results': results,
            'exploratory_results': [row for row in funnel.explore(assets, excluded_families=excluded_families) if position_matches(row, assets, position)],
            'result_state': 'MISSING REQUIRED EVIDENCE' if not projection_available and not results else result_state(funnel, results),
            'near_misses': funnel.near(),
            'quiet_state': guidance['message'] if guidance else None,
            'zero_result_guidance': guidance,
            'search_guidance': guidance['summary'] if guidance else None,
            'recommendation_filter': selected_filter, 'recommendation_position': position,
            'recommendation_partner': partner, 'discovery': discovery,
            'has_more': bool(results and projection_available and (discovery.get('omitted_theses') or len(evaluated) > len(results) or phase < 2)),
            'search_evidence': {**funnel.result(len(results)), 'stages': funnel.stages, 'phases': len(discoveries),
                'construction_admission': workspace['candidate_admission'].summary(),
                'full_evaluations': len(seen), 'packages_constructed': constructed,
                'qualifying_before_session_filter': funnel.counts['eligible'] + funnel.counts['filtered'],
                'timings_seconds': {'preparation': preparation_seconds, 'discovery': sum(d['discovery_seconds'] for d in discoveries), 'candidate_generation': construction_seconds,
                    'shared_evaluation': evaluation_seconds, 'reason_derivation': derivation_seconds,
                    'publication_verification': verification_seconds, 'total_workflow': perf_counter() - started},
                'bounded': True, 'projection_weeks_read': len(reader.weeks), 'provider_requests': 0,
                'reuse': reader.lineup_memo.status(),
                'raw_history_scans': 0, 'durable_writes': 0},
            'constraints': {'protected_assets': sorted(protected), 'excluded_assets': sorted(excluded)},
            'session': {'persistence': 'request_only', 'excluded_family_count': len(excluded_families), 'maximum_families': 256},
            'provider_requests': 0, 'durable_writes': 0, 'generated_only_after_counterparty_gate': True}, reader)


def autocomplete_trade_assets(data: dict[str, Any], query: str, active_roster_id: int | None = None, limit: int = 20) -> dict[str, Any]:
    workspace = build_trade_workspace(data, active_roster_id)
    needle = query.strip().casefold()
    rows = []
    for team in workspace["teams"]:
        roster_id = int(team.get("roster_id") or 0)
        team_name = str(team.get("team_name") or team.get("owner") or "Unassigned Franchise")
        for asset in workspace["pools"][roster_id]:
            searchable = f"{asset.asset_id} {asset.label} {asset.position or ''} {asset.season or ''} {asset.round or ''}".casefold()
            if needle and needle not in searchable:
                continue
            identity = asset.label
            if asset.kind == "pick":
                identity = asset.exact_slot or f"{asset.season} Round {asset.round} — {asset.projected_range or 'UNKNOWN'}"
            rows.append({
                "asset_id": asset.asset_id, "kind": asset.kind, "label": identity,
                "position": asset.position, "owner_roster_id": roster_id, "owner_team_name": team_name,
                "owned_by_active_roster": roster_id == workspace["active_roster_id"],
                "projected_range": asset.projected_range, "range_confidence": asset.projected_range_confidence,
                "exact_slot": asset.exact_slot, "positional_rank": asset.positional_rank,
                **({'pick_tier_label': asset.pick_tier_label, 'pick_price_label': asset.pick_price_label}
                   if asset.pick_tier_label else {}),
                "market_value": asset.trade_value, "market_fact": asset.market_fact,
            })
    rows.sort(key=lambda row: (not str(row["label"]).casefold().startswith(needle), str(row["label"]).casefold(), row["asset_id"]))
    return {"query": query, "count": min(len(rows), limit), "results": rows[:limit], "ownership_revalidation_required": True}


def compare_trade_requests(data: dict[str, Any], proposals: list[dict[str, Any]]) -> dict[str, Any]:
    boundary = _trade_search_boundary(data)
    reader = _SearchProjectionReader(_trade_projection_service(data))
    reader.compare_offers = True
    if not 2 <= len(proposals) <= 4:
        raise ValueError("Compare Trades requires between two and four proposals.")
    active_id = int(proposals[0].get("active_roster_id") or 0)
    if any(int(row.get("active_roster_id") or 0) != active_id for row in proposals):
        raise ValueError("Compare Trades requires one controlled Front Office context.")
    workspace = build_trade_workspace(data, active_id)
    evidence_context = build_trade_evidence_context(
        data, (asset for pool in workspace["pools"].values() for asset in pool),
    )
    evaluations = [
        evaluate_trade_request(
            data, proposal, workspace=workspace, evidence_context=evidence_context, projection_reader=reader,
        ) for proposal in proposals
    ]
    from services.recommended_trade_search import rank
    # Same explicit canonical ordering, not a Market ratio substituted for all
    # strategy dimensions. Temporary family keys do not change the evaluations.
    sortable = [dict(row, family_id=row['evaluation']['provenance']['evaluation_id']) for row in evaluations]
    from services.trade_efficiency import compare
    ranked = compare([{key: value for key, value in row.items() if key != 'family_id'} for row in rank(sortable)],
                     reader, personal_context(proposals[0]))
    if _trade_search_boundary(data) != boundary:
        raise TradeInputError('canonical_evidence_changed', 'Canonical evidence changed during comparison. Refresh and try again.')
    preferred = ranked[0]['evaluation']['provenance']['evaluation_id'] if _trade_for_eligible(ranked[0]['evaluation']) else None
    return {"count": len(ranked), "preferred_evaluation_id": preferred, "comparisons": ranked,
            "basis": ["Canonical Recommendation", "Counterparty Plausibility", "Confidence", "Scoped Horizon Effects"],
            'preference_availability': 'supported' if preferred else 'unavailable'}
