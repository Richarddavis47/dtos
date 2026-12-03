"""Deterministic organizational behavior analysis from cached fantasy actions."""
from __future__ import annotations

from itertools import combinations
from typing import Any
from src.core.fois.configuration import DEFAULT_FOIS_CONFIGURATION

from src.core.asset_intelligence import AssetContext, Evidence
from src.core.asset_intelligence.portfolio import evaluate_pick_portfolio
from src.core.decision_engine import TeamDecision
from src.core.front_office_intelligence.models import (
    ActivityProfile, AssetPreference, CompatibilityReport, FrontOfficeReport,
    LeagueFrontOfficeModel, NegotiationForecast, RelationshipEdge,
)


def _canonical_transactions(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Return only synchronized current actions; history arrives via Step 5 evidence."""
    return list(data.get("transactions") or [])


def _roster_ids(item: dict[str, Any]) -> set[int]:
    values = item.get("roster_ids") or []
    for mapping in (item.get("adds"), item.get("drops")):
        if isinstance(mapping, dict):
            values = [*values, *mapping.values()]
    result = set()
    for value in values:
        try:
            result.add(int(value))
        except (TypeError, ValueError):
            continue
    return result


def _activity(data: dict[str, Any], roster_id: int, pick_count: int) -> ActivityProfile:
    counts = {"trade": 0, "waiver": 0, "free_agent": 0, "drop": 0}
    from src.core.intelligence.league_scope import scoped_evidence
    shared = scoped_evidence(data, "front_office_evidence").rows.get(str(roster_id))
    from src.core.gm_behavioral_intelligence.diagnostics import league_gm_observations
    observed = data.get('_league_gm_observations') or league_gm_observations.report(data)
    counts['trade'] = (int(shared.get('transaction_count') or 0) if shared is not None else
        int(((observed.get('teams') or {}).get(str(roster_id), {}).get('franchise') or {}).get('trades') or 0))
    activity = ((observed.get('activity') or {}).get('teams', {}).get(str(roster_id)) or {}).get('franchise') or {}
    counts['waiver'] = activity.get('completed_waivers', 0)
    counts['free_agent'] = activity.get('completed_adds', 0)
    counts['drop'] = activity.get('completed_drops', 0)
    nontrade_events = max(0, activity.get('completed_transactions', 0) - activity.get('completed_trades', 0))
    scope = 'manager-attributed trades in retained canonical evidence' if shared is not None else 'completed franchise trades in observed source buckets'
    level = f"{counts['trade']} {scope}; observation period not established"
    evidence = (
        Evidence("Observed completed trades", str(counts["trade"]), counts["trade"], scope + '. ' + observed['coverage']['explanation'] + ' Franchise activity is not automatically current-manager behavior.', "Sleeper completed transactions"),
        Evidence("Completed non-trade transactions", str(nontrade_events), nontrade_events, "Unique completed decisions; additions and drops are separately counted asset movements, never extra transactions. Failed, pending, cancelled and unknown attempts remain separate franchise observations.", "Sleeper cached transactions"),
        Evidence("Draft assets owned", str(pick_count), pick_count, "Current owned picks provide observable draft-strategy context.", "Sleeper cached pick ledger"),
    )
    return ActivityProfile(level, counts["trade"], counts["waiver"], counts["free_agent"], counts["drop"], pick_count, evidence, activity)


def _profile(decision: TeamDecision, data: dict[str, Any]) -> FrontOfficeReport:
    profile = decision.profile
    activity = _activity(data, profile.roster_id, profile.draft_pick_count)
    if decision.competitive_window is None:
        raise ValueError("Front Office Intelligence requires the canonical competitive-window contract.")
    asset_context = AssetContext(profile.league_id, profile.roster_id, profile.league_settings, decision.competitive_window.classification.value, profile.strategy)
    pick_portfolio = evaluate_pick_portfolio(profile.picks, asset_context)
    philosophies: list[str] = []
    if decision.current_outlook.score is None or decision.future_outlook.score is None:
        philosophies.append("Competitive direction unavailable")
    elif decision.current_outlook.score >= decision.future_outlook.score + 10:
        philosophies.append("Win Now")
    elif decision.future_outlook.score >= decision.current_outlook.score + 10:
        philosophies.append("Long-Term Builder")
    else:
        philosophies.append("Balanced")
    if profile.draft_pick_count >= 10:
        philosophies.append("Draft-capital holdings")
    # Portfolio magnitude cannot establish a manager's investment philosophy.
    minimum_tendencies = DEFAULT_FOIS_CONFIGURATION.minimum_sample_sizes['tendencies']
    known = len(profile.known_ages)
    young_share = profile.young_player_count / known if known else 0
    veteran_share = profile.veteran_player_count / known if known else 0
    preferences: list[AssetPreference] = []
    if known and young_share >= .35:
        preferences.append(AssetPreference("Youth-heavy current roster", "Current holdings", (Evidence("Age 24 and under", f"{profile.young_player_count} of {known}", young_share * 100, "Current holdings do not establish a historical preference for acquiring youth.", "Sleeper roster ages"),)))
    if known and veteran_share >= .35:
        preferences.append(AssetPreference("Veteran-heavy current roster", "Current holdings", (Evidence("Age 28 and older", f"{profile.veteran_player_count} of {known}", veteran_share * 100, "Current holdings do not establish a historical preference for acquiring veterans.", "Sleeper roster ages"),)))
    if profile.draft_pick_count >= 10:
        preferences.append(AssetPreference("Draft-capital holdings", "Current holdings", (Evidence("Draft assets owned", str(profile.draft_pick_count), profile.draft_pick_count, "Owned picks describe current capital, not an observed acquisition preference.", "Sleeper cached pick ledger"),)))
    if not preferences:
        preferences.append(AssetPreference("No strong preference established", "Neutral", (Evidence("Preference sample", "Insufficient differentiating evidence", 0, "DTOS does not assign an asset preference without an observable threshold.", "Cached roster and transaction history", False),)))
    from src.core.intelligence.league_scope import scoped_evidence
    shared_behavior = scoped_evidence(data, 'gm_behavioral_intelligence', expected_league_id=profile.league_id).rows.get(str(profile.roster_id)) or {}
    first, last = shared_behavior.get("first_observed_at"), shared_behavior.get("last_observed_at")
    period = f" from {str(first)[:10]} to {str(last)[:10]}" if first and last else "; observation period unavailable"
    scope = 'manager-attributed trades in retained evidence' if scoped_evidence(data, 'front_office_evidence').rows.get(str(profile.roster_id)) is not None else 'completed franchise trades in observed buckets'
    if scope.startswith('completed franchise'):
        period = '; observation period unavailable; historical manager attribution may be incomplete'
    style = f"{activity.trades} observed completed trades ({scope}){period}. Activity does not establish skill or selectivity."
    from src.core.gm_behavioral_intelligence.diagnostics import league_gm_observations
    observed = data.get('_league_gm_observations') or league_gm_observations.report(data)
    current_summary = scoped_evidence(data, 'front_office_evidence').rows.get(str(profile.roster_id))
    manager_sample = (int(current_summary.get('transaction_count') or 0) if current_summary is not None else
        int(((observed.get('teams') or {}).get(str(profile.roster_id), {}).get('manager') or {}).get('trades') or 0))
    confidence = min(90, 35 + min(known, 20) + min(manager_sample * 5, 25) + (10 if profile.draft_pick_count else 0))
    evidence = activity.evidence + tuple(item for pref in preferences for item in pref.evidence) + (
        Evidence("Negotiation style sample", str(manager_sample), manager_sample,
                 f"Behavioral tendencies require at least {minimum_tendencies} relevant trade observations. Roster ages and pick holdings do not establish trading habits.",
                 "Current-manager qualified observations", manager_sample >= minimum_tendencies),
        Evidence("Competitive window", decision.competitive_window.classification.value, 0,
            "Shared generation-bound assessment; missing direction is not rebuild behavior.", "Canonical team assessment",
            decision.competitive_window.classification.value != "Unavailable"),
        Evidence("Future capital", str(pick_portfolio.score), 0,
            "Independent pick evidence; no player/pick scalar comparison.", "Asset Intelligence"),
    )
    facts = (decision.diagnostics or {}).get('positions') or {}
    strengths = tuple(pos for pos, row in facts.items() if row['strength']) or ('No supported positional strength established.',)
    constraints = tuple(pos for pos, row in facts.items() if row.get('objective_need')) or ('No supported positional need established.',)
    window = decision.competitive_window
    summary = f"{profile.team_name} is currently classified as {window.classification.value} with a {', '.join(philosophies).lower()} approach. {style}. This profile describes cached fantasy-football actions only."
    from src.core.intelligence.roster_diagnostics import diagnostic_qualification
    qualification = diagnostic_qualification(decision.diagnostics)
    if qualification:
        summary += ' ' + qualification
    from src.core.intelligence.league_scope import scoped_evidence
    shared = scoped_evidence(data, "front_office_evidence").rows.get(str(profile.roster_id))
    return FrontOfficeReport(profile.roster_id, profile.owner_name, profile.team_name, summary, window, tuple(philosophies), style, activity, tuple(preferences), strengths, constraints, confidence, evidence, decision, shared)


def _needs(decision: TeamDecision) -> set[str]:
    return {pos for pos, row in ((getattr(decision, 'diagnostics', None) or {}).get('positions') or {}).items()
            if row.get('objective_need')}


def _surpluses(decision: TeamDecision) -> set[str]:
    return {pos for pos, row in ((getattr(decision, 'diagnostics', None) or {}).get('positions') or {}).items()
            if row['surplus_assets']}


def _discovery_needs(decision: TeamDecision) -> tuple[str, ...]:
    diagnostics = decision.diagnostics or {}
    if (diagnostics.get('strategy') or {}).get('strategy') == 'REBUILD':
        return ()
    supported = {position for position, row in (diagnostics.get('positions') or {}).items()
                 if row.get('objective_need') and row.get('conclusion_state') in {'current', 'provisional'}}
    for position, evidence in (diagnostics.get('presentation_positions') or {}).items():
        if (evidence.get('starter_need') and evidence.get('comparisons_supported')
                and evidence.get('conclusion_state') in {'current', 'provisional'}):
            supported.add(position)
    return tuple(sorted(supported))


def _discovery_matches(recipient: FrontOfficeReport, supplier: FrontOfficeReport, needs) -> tuple[str, ...]:
    positions = (supplier.decision.diagnostics or {}).get('positions') or {}
    return tuple(position for position in needs
                 if (positions.get(position) or {}).get('conclusion_state') in {'current', 'provisional'} and any(
        str(observation['roster_id']) == str(recipient.roster_id)
        for asset in (positions.get(position) or {}).get('surplus_assets') or ()
        for observation in asset.get('recipient_opportunities') or ()
    ))


def _compatibility(data: dict[str, Any], first: FrontOfficeReport, second: FrontOfficeReport) -> CompatibilityReport:
    first_matches = _needs(first.decision) & _surpluses(second.decision)
    second_matches = _needs(second.decision) & _surpluses(first.decision)
    from src.core.gm_behavioral_intelligence.diagnostics import league_gm_observations
    observed = data.get('_league_gm_observations') or league_gm_observations.report(data)
    bilateral = (int((first.front_office_evidence.get('partner_counts') or {}).get(str(second.roster_id)) or 0)
        if first.front_office_evidence is not None else
        int((((observed.get('teams') or {}).get(str(first.roster_id), {}).get('franchise') or {}).get('counterparties') or {}).get(str(second.roster_id)) or 0))
    score = min(100, 40 + 15 * len(first_matches) + 15 * len(second_matches))
    shared = tuple(sorted(first_matches | second_matches))
    needs_available = all(
        (report.decision.diagnostics or {}).get('coverage') == 'supported current week'
        for report in (first, second)
    )
    angles = []
    for recipient, supplier, matches in ((first, second, first_matches), (second, first, second_matches)):
        if matches:
            angles.append(f"{recipient.team_name}'s supported {', '.join(sorted(matches))} need with {supplier.team_name}'s observed depth surplus")
    if angles:
        opening = "Consider " + "; ".join(angles) + ". Check the offer's Market, roster and capital tradeoffs separately."
    elif needs_available:
        opening = "No specific need-based negotiation angle is established. Review the offer's Market, roster and capital tradeoffs."
    else:
        opening = "No specific need-based negotiation angle is established. Current roster-need evidence is unavailable or incomplete; history supports no specific need-based inference."
    conflicts = tuple(sorted(_needs(first.decision) & _needs(second.decision)))
    from src.core.intelligence.roster_diagnostics import diagnostic_qualification
    qualifications = sorted({notice for report in (first, second)
                             if (notice := diagnostic_qualification(report.decision.diagnostics))})
    if qualifications:
        opening += ' ' + ' '.join(qualifications)
    themes = tuple((["Roster Balance"] if shared else ["Value Discovery"]))
    evidence = (
        Evidence("Complementary position needs", ", ".join(shared) or ("None" if needs_available else "Unavailable"), len(shared) * 15, "Decision Engine needs are compared with the other roster's observable depth surplus; this is current roster context, not a historical preference.", "Decision Engine", bool(shared) or needs_available),
        Evidence("Conflicting priorities", ", ".join(conflicts) or "None", -len(conflicts) * 5, "Shared needs may reduce easy asset matches.", "Decision Engine"),
        Evidence("Previous franchise trades", str(bilateral), 0, "Completed franchise interactions are historical facts, not proof that both current managers negotiated or are willing to trade. They do not increase current roster compatibility.", "Sleeper completed transactions"),
    )
    forecast = NegotiationForecast(
        opening,
        "Current roster needs can inform an offer, but holdings do not establish documented acquisition preferences or a counteroffer pattern.",
        None,
        "Do not exceed the Trade Intelligence package boundary or sacrifice the Active Front Office's independent future outlook.",
        ("Player plus pick", "Tier-down package", "Equivalent positional target"),
        tuple(second.constraints[:2]),
        ("Acceptance probability is unavailable: attempted/rejected offer evidence and calibration are not available. Compatibility is an uncalibrated roster-context indicator, not a probability.",),
        evidence,
    )
    difficulty = "Favorable" if score >= 75 else "Workable" if score >= 55 else "Difficult"
    first_needs, second_needs = _discovery_needs(first.decision), _discovery_needs(second.decision)
    return CompatibilityReport(
        first.roster_id, second.roster_id, score, difficulty, shared, conflicts, themes, bilateral, forecast, evidence,
        first_needs, second_needs, _discovery_matches(first, second, first_needs),
        _discovery_matches(second, first, second_needs),
        needs_available and all(
            ((report.decision.diagnostics or {}).get('evidence') or {}).get('conclusion_state') in {'current', 'provisional'}
            for report in (first, second)
        ),
    )


def build_league_model(data: dict[str, Any], decisions: dict[int, TeamDecision] | None = None) -> LeagueFrontOfficeModel:
    from src.core.intelligence.league_scope import league_id_from_data, scoped_evidence

    league_id = league_id_from_data(data)
    private_evidence = scoped_evidence(
        data, "front_office_evidence", expected_league_id=league_id,
    )
    if "front_office_evidence" in data:
        data = {**data, "front_office_evidence": private_evidence.rows}
    if data.get("front_office_evidence") is None:
        data = {
            **data, "transactions": _canonical_transactions(data),
            "_canonical_history_transactions_loaded": True,
        }
    teams = data.get("teams") or []
    if decisions is None:
        from src.core.intelligence.orchestrator import intelligence_orchestrator

        first_roster = int(teams[0].get("roster_id") or 0)
        # Building canonical Front Office context must not trigger a second,
        # legacy recommendation search as an incidental dependency.
        return intelligence_orchestrator.analyze(data, first_roster, include_trade_opportunities=False).front_office_model
    if any(str(decision.profile.league_id) != league_id for decision in decisions.values()):
        raise ValueError("Decision Engine output belongs to a different league.")
    from src.core.gm_behavioral_intelligence.diagnostics import league_gm_observations
    if '_league_gm_observations' not in data:
        data = {**data, '_league_gm_observations': league_gm_observations.report(data)}
    reports = {roster_id: _profile(decision, data) for roster_id, decision in decisions.items()}
    compatibilities = {}
    relationships = []
    for first_id, second_id in combinations(sorted(reports), 2):
        report = _compatibility(data, reports[first_id], reports[second_id])
        compatibilities[(first_id, second_id)] = report
        relationships.append(RelationshipEdge(first_id, second_id, report.bilateral_trades, report.score))
    return LeagueFrontOfficeModel(reports, compatibilities, tuple(relationships))


class FrontOfficeIntelligence:
    def league(self, data: dict[str, Any], decisions: dict[int, TeamDecision] | None = None) -> LeagueFrontOfficeModel:
        return build_league_model(data, decisions)

    def report(self, data: dict[str, Any], roster_id: int, decision: TeamDecision | None = None) -> FrontOfficeReport:
        if decision is not None:
            if decision.profile.roster_id != roster_id:
                raise ValueError("The supplied Decision Engine report belongs to a different Front Office.")
            return _profile(decision, data)
        model = self.league(data)
        if roster_id not in model.reports:
            raise ValueError(f"Front Office {roster_id} is not available.")
        return model.reports[roster_id]


front_office_intelligence = FrontOfficeIntelligence()
