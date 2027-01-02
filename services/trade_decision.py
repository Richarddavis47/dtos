"""Decision presentation over completed shared evidence; no scoring or discovery."""

from hashlib import sha256
import json
from math import isfinite


def assessment_state(result):
    """Completeness of this completed attempt, independently of its freshness.

    HTTP/source admission establishes compatibility. Missing conclusions do not
    turn a new attempt into an older assessment, or invent a verdict.
    """
    decision = result.get("decision_context") or {}
    market_supported = (result.get("market_evidence") or {}).get("availability") == "full"
    conclusion_supported = result.get("recommendation_availability") == "bounded"
    complete = market_supported and conclusion_supported and isinstance(result.get("legal"), bool)
    return {
        "state": "fresh_complete" if complete else "fresh_incomplete",
        "attempt": "completed",
        "market_supported": market_supported,
        "recommendation_supported": conclusion_supported,
        "limitation": None if complete else decision.get("blocker") or decision.get("limitation")
        or "This evaluation could not establish a complete supported recommendation. Inspect the available evidence and reevaluate.",
    }


def final_decision(result, *, _admissions=None):
    """Present existing bilateral admission; never turn user-side upside into eligibility."""
    from services.trade_search_policy import classify

    from services.trade_lineup_evidence import completed_lineup_admissions
    evidence = (_admissions or completed_lineup_admissions(result)).values()
    state = classify(result)
    label = result.get("recommendation")
    qualified = result.get("generated_trade_eligible") is True
    headline = label or ("Choose an analysis goal" if state == 'ANALYSIS GOAL REQUIRED' else "Recommendation unavailable")
    qualification = ("A temporary analysis choice is needed for this draft-capital trade-off; no recommendation is established."
                     if state == 'ANALYSIS GOAL REQUIRED' else None)
    if not qualified and label in ("SMASH ACCEPT", "WORTH PURSUING"):
        headline = {
            "COUNTERPARTY LIMITED": "COUNTERPARTY LIMITED",
            "HARD INVALID": "NOT EXECUTABLE",
            "MISSING REQUIRED EVIDENCE": "Recommendation unavailable",
        }.get(state, "Not a qualified recommendation")
        if state != "HARD INVALID" and (result.get("market_evidence") or {}).get("availability") != "full":
            headline = "Recommendation unavailable"
        qualification = (
            "Not a qualified bilateral recommendation. Your side has supported upside, "
            "but the other team's benefit or compensation is not established. This does not predict acceptance."
            if state == "COUNTERPARTY LIMITED" else
            "Not a qualified bilateral recommendation. Review the missing evidence or execution limits before pursuing."
        )
    if label in ("SMASH ACCEPT", "WORTH PURSUING") and (
        any(row['identity_state'] != 'compatible' or row['invalid_comparison'] for row in evidence)
    ):
        headline = "Recommendation unavailable"
        state = "MISSING REQUIRED EVIDENCE"
        qualified = False
        qualification = "Not a qualified bilateral recommendation. The recorded lineup comparisons cannot be verified against their source context."
    return {"headline": headline, "classification": state, "qualified": qualified,
            "side_assessment": label, "qualification": qualification}


def lineup_comparisons(result, side="active", *, _admissions=None):
    """Read completed, pinned comparisons only. Roster availability is a separate qualification."""
    from services.trade_lineup_evidence import completed_lineup_evidence
    return (_admissions[side] if _admissions is not None else completed_lineup_evidence(result, side))['horizons']


def decision_context(result, *, incoming=(), outgoing=(), _admissions=None, _lineup_view=None):
    from services.trade_lineup_evidence import completed_lineup_admissions, counterparty_summary_display, remaining_lineup_points
    admissions = _admissions or completed_lineup_admissions(result)
    dimensions = result.get("dimensions") or {}
    strategy = (dimensions.get("strategic_fit") or {}).get("active") or {}
    intent = strategy.get("manager_strategy") or {}
    capital = strategy.get("future_capital") or {}
    needs_strategy = (
        bool(capital.get("sent") or capital.get("received"))
        and not intent.get("strategy")
        and result.get("recommendation") is None
    )
    diagnostic = ((dimensions.get("roster_diagnostics") or {}).get("sides") or {}).get(
        "active"
    ) or {}
    comparisons = admissions['active']['horizons']
    timing = (result.get('multi_horizon_impact') or {}).get('timing') or {}
    active_timing = (timing.get('sides') or {}).get('active') or {}
    current = comparisons.get("current_week") or {}
    delta = current.get("delta")
    numeric_state = current.get("state") or "unavailable"
    blockers = []
    if result.get("legal") is False:
        blockers.append(
            "Resolve the stated ownership, identity or roster blocker before pursuing this offer."
        )
    market = result.get("market_evidence") or {}
    market_incomplete = market.get("availability") != "full"
    qualification = (
        "Conditional exploration · not an endorsement. Required Market pricing is missing or incompatible."
        if market_incomplete
        and result.get("generated_trade_eligible") is not True
        and result.get("recommendation") in ("SMASH ACCEPT", "WORTH PURSUING")
        else None
    )
    if market_incomplete:
        blockers.append(
            "Some current Market prices are unavailable or incompatible; package comparison is incomplete."
        )
    if needs_strategy:
        blockers.append(
            "Choose WIN NOW, RETOOL or REBUILD to resolve the future-capital strategy trade-off; the supported competitive window has not established a direction."
        )
    strategies = dimensions.get('strategic_fit') or {}
    prior_blockers = len(blockers)
    for side, name in (('active', 'Your team'), ('partner', 'Their team')):
        side_strategy = strategies.get(side) or {}
        requested = sorted({w for h in (side_strategy.get('horizons') or {}).values()
                            for w in h.get('weeks_requested') or []})
        missing = [week for week in requested
                   if (admissions[side]['weekly'].get(week) or {}).get('delta') is None]
        if admissions[side]['identity_state'] == 'incompatible':
            blockers.append(f'{name}: the recorded league, week, scoring or projection version does not match.')
        elif missing:
            weeks_label = 'Week ' if len(missing) == 1 else 'Weeks '
            blockers.append(f'{name}: {weeks_label}{", ".join(map(str, missing))} lack comparable before-and-after starters.')
        elif any(h.get('weeks_requested') is None for h in (side_strategy.get('horizons') or {}).values()):
            blockers.append(f'{name}: the required regular-season or playoff weeks could not be established.')
    if len(blockers) == prior_blockers and strategy.get("projection_coverage_complete") is False:
        blockers.append("Required lineup coverage is incomplete. Review whether the prepared evidence includes the applicable weeks and players.")
    if (strategy.get("roster_capacity") or {}).get("additional_spots_to_resolve"):
        blockers.append(
            "The full package requires roster-space decisions; cut cost is unresolved."
        )
    qualifier = "Conditional " if numeric_state != "supported" else ""
    weeks = current.get("weeks") or []
    week_label = " (" + ("Season " + str(current["season"]) + ", " if current.get("season") else "") + "week " + ", ".join(map(str, weeks)) + ")" if weeks else ""
    if delta is None:
        lineup = "Current-week starting-lineup change" + week_label + " cannot be verified from compatible evidence."
        if any(row.get("delta") is not None for row in comparisons.values()):
            lineup += " Other supported periods are shown separately below; they do not establish this week’s effect."
    elif delta > 0:
        lineup = f"{qualifier}current-week optimal legal-lineup gain{week_label}: {delta:.2f} projected points."
    elif delta < 0:
        lineup = f"{qualifier}current-week optimal legal-lineup cost{week_label}: {abs(delta):.2f} projected points."
    else:
        gain = (strategy.get("reserve_quality") or {}).get("material_gain") is True
        lineup = qualifier + "Current-week optimal starters are unchanged" + week_label + (
            "; supported useful replacement production improves."
            if gain
            else "; do not treat added depth as a starter upgrade."
        )
    if delta is not None and numeric_state != "supported":
        lineup += " This prepared comparison does not establish dependable availability or replacement cover; review the roster limitations."
    if active_timing.get('week') != timing.get('source_week') and active_timing.get('week') is not None:
        lineup = lineup.replace('Current-week', 'Selected-week').replace('current-week', 'selected-week')
    if active_timing.get('state') in {'closed', 'no_week'}:
        lineup = active_timing['reason']
    final = final_decision(result, _admissions=admissions)
    cost = (
        result.get("major_drawback")
        or "The available assessment does not establish a main cost; inspect evidence before deciding."
    )
    if market_incomplete:
        known_cost = cost.removeprefix(
            "No material downside identified in supported evidence; projections remain conditional."
        ).strip()
        cost = "Market cost cannot be fully assessed because required pricing is missing or incompatible."
        if known_cost:
            cost += " " + known_cost
    gained = [asset for asset in incoming if asset.kind == "player"]
    lost = [asset for asset in outgoing if asset.kind == "player"]
    if len(gained) == len(lost) == 1:
        older, younger = gained[0], lost[0]
        if (
            all(
                isinstance(a.age, (int, float))
                and not isinstance(a.age, bool)
                and isfinite(a.age)
                for a in (older, younger)
            )
            and older.age > younger.age
        ):
            cost += f" You give up {younger.label} (age {younger.age:g}) for {older.label} (age {older.age:g}); age does not guarantee future value or health."
    resolved = intent.get("strategy")
    fit = (strategy.get("capital_strategy_fit") or {}).get("explanation")
    context = (
        fit
        if resolved and fit
        else "Competitive direction remains unresolved."
        if needs_strategy
        else result.get("why_you_would_do_it")
        or "No supported positive roster-specific case is established."
    )
    admitted = admissions['active']
    if admitted['identity_state'] != 'compatible' or admitted['invalid_comparison']:
        context = "The recorded production rationale cannot be verified against this source context. Independently supported weeks remain separate; no missing comparison is filled."
        cost = ("Market cost cannot be fully assessed because required pricing is missing or incompatible. " if market_incomplete else "") + "The full roster-production cost cannot be verified; available Market totals and capital are shown separately."
    partner_admitted = admissions['partner']
    by_side = {'active': admitted, 'partner': partner_admitted}
    verified = {side: row['identity_state'] == 'compatible' and not row['invalid_comparison']
                for side, row in by_side.items()}
    partner_context = dimensions.get('league_partner_context') or {}
    conditional = []
    if needs_strategy:
        conditional = [
            "For a contender, weigh supported starter and usable-depth effects against future capital spent.",
            "For a rebuilding team, weigh future flexibility and asset quality against production surrendered. These are conditional considerations, not DTOS verdicts.",
        ]
    limitations = (diagnostic.get("evidence") or {}).get("limitations") or []
    incoming_ids = {asset.asset_id for asset in incoming if asset.kind == "player"}
    uncertain = [
        row
        for row in diagnostic.get("post_eligibility") or []
        if row.get("player_id") in incoming_ids
        and (row.get("excluded") or row.get("status") != "active")
    ]
    availability = (
        "Incoming availability: "
        + "; ".join(
            row["name"] + " · " + (row.get("reason") or row.get("status") or "Unknown")
            for row in uncertain[:3]
        )
        if uncertain
        else ""
    )
    if len(uncertain) > 3:
        availability += f"; {len(uncertain) - 3} more in roster evidence."
    limitation = (
        " ".join(
            t for t in (availability, limitations[0] if limitations else None) if t
        )
        or None
    )
    coverage_explanation = None
    if delta is not None and (
        result.get('recommendation_availability') != 'bounded'
        or strategy.get('projection_coverage_complete') is False
        or market_incomplete
    ):
        comparison_scope = (f"Week {active_timing['week']} is a hypothetical comparison for future planning. "
                            if active_timing.get('state') == 'future_planning'
                            else "This week's lineup comparison uses the available current-week projections; it is not a complete trade recommendation. ")
        coverage_explanation = (
            comparison_scope
            + ("Projections or legal-lineup evidence for other requested periods are incomplete. "
               if strategy.get('projection_coverage_complete') is False else '')
            + ("Missing Market prices prevent a complete cost comparison. " if market_incomplete else '')
            + "The known weekly effect remains useful, but does not fill gaps in the wider assessment."
        )
    from services.trade_decision_summary import decision_summary, package_fairness
    two_sided = decision_summary(result, admissions, lineup_view=_lineup_view)
    # Share the existing explanation vocabulary with cards and Evaluate. The
    # lazy import avoids module setup work; this reads an already final verdict.
    from services.trade_explanation import decision_lead
    from services.trade_verdict_explanation import verdict_explanation
    lead = decision_lead(result, final, admissions)
    change = verdict_explanation(result, final, lead, goal=resolved, goal_needed=needs_strategy, blockers=blockers)
    protection = result.get('franchise_decision') or {}
    if protection.get('headline') == 'SECURE QB COVER FIRST' and final['qualified']:
        final['headline'] = protection['headline']
        lead['decisive_reason'] = protection['reason']
        context = protection['reason']
        two_sided['evidence_next_action'] = protection['next_step']
        change = dict(issue=context, change=protection['next_step'], action='strategy')
    if protection.get('withhold') and final['classification'] in ('STRATEGICALLY POOR', 'COUNTERPARTY LIMITED'):
        context = protection['reason']
        two_sided['evidence_next_action'] = protection['next_step']
        change = dict(issue=context, change=protection['next_step'], action='strategy')
    return {
        **({'franchise_decision': protection} if protection else {}),
        **two_sided,
        **lead,
        "package_fairness": package_fairness(result),
        **({'verdict_change': change} if change else {}),
        "verdict": final["headline"],
        "final_decision": final,
        "qualification": qualification or final["qualification"],
        "summary": context,
        "blocker": " ".join(blockers)
        if not result.get("recommendation") or market_incomplete or final['classification'] == 'MISSING REQUIRED EVIDENCE' else None,
        "strategy": {
            "resolved": resolved,
            "source": intent.get("source") or "unavailable",
            "state": "resolved" if resolved else "unresolved",
            "selection_required": needs_strategy,
        },
        "lineup": {**current, "delta": delta, "state": numeric_state, "explanation": lineup},
        "lineup_comparisons": comparisons,
        **({"lineup_timing": timing} if timing.get('sides') else {}),
        "remaining_lineup_points": remaining_lineup_points(result, admissions),
        "partner_lineup_comparisons": {name: {key: row.get(key) for key in
            ('delta', 'state', 'weeks', 'pre_total', 'post_total', 'subtotal', 'comparable_weeks')}
            for name, row in partner_admitted['horizons'].items()},
        "lineup_phase_admission": {side: {str(week): [row['pre'] is not None, row['post'] is not None, row['delta'] is not None]
            for week, row in view['weekly'].items()} for side, view in by_side.items()},
        "lineup_rationale_verified": verified,
        "lineup_source_generation": (result.get('multi_horizon_impact') or {}).get('team_strength_generation'),
        "lineup_weekly_comparisons": {side: {str(week): row['delta'] for week, row in view['weekly'].items()}
            for side, view in by_side.items()},
        "partner_summary": counterparty_summary_display(result) if verified['partner'] else
            "Their roster-production benefit cannot be verified in this source context.",
        "partner_cost": partner_context.get('current_cost') if verified['partner'] else
            "Their roster-production cost cannot be verified in this source context.",
        "coverage_explanation": coverage_explanation,
        "main_cost": cost,
        "limitation": limitation,
        "conditional": conditional,
        "next_action": protection["next_step"] if protection else "Choose strategy and reevaluate"
        if needs_strategy
        else "Restore current Market pricing and reevaluate; supported lineup findings remain available."
        if market_incomplete
        else "Inspect the main drawback, edit or reevaluate this trade.",
    }


def selected_player_facts(data, assets, projections, *, scoring_supported=None):
    """Only selected assets; one pinned prepared week, no provider or SQL calls."""
    from services.player_projection_view import player_projection_views
    from src.core.player_value_projection.canonical_production import (
        prepared_production_context,
    )
    from src.core.projection_intelligence.sleeper_provider import freshness_state

    ids = [a.asset_id for a in assets if a.kind == "player"]
    views = player_projection_views(data, ids, projections)
    league = data.get("league") or {}
    league_id = str(league.get("league_id") or "")
    scoring = data.get("scoring_settings") or league.get("scoring_settings") or {}
    if scoring_supported is None:
        from src.core.intelligence.roster_diagnostics import _qualification

        scoring_supported = (
            _qualification(
                data,
                projections.snapshot(),
                tuple(league.get("roster_positions") or ()),
                projection_reader=projections,
            )["scoring"]
            == "supported"
        )
    valid_scoring = scoring_supported is True
    fingerprint = (
        sha256(
            json.dumps(
                scoring, sort_keys=True, separators=(",", ":"), allow_nan=False
            ).encode()
        ).hexdigest()
        if valid_scoring
        else None
    )
    prepared = data.get("canonical_player_production") or {}
    compatible = (
        bool(scoring)
        and str(prepared.get("league_id")) == league_id
        and str(prepared.get("season")) == str(league.get("season"))
        and prepared.get("scoring_fingerprint") == fingerprint
        and bool(prepared.get("generation"))
    )
    pinned = projections.snapshot() or {}
    reader = getattr(projections, "service", projections)
    refresh = (
        reader.refresh_evidence(pinned) if hasattr(reader, "refresh_evidence") else {}
    )
    week = int(data.get("week") or 1)
    snapshot = (
        projections.week_snapshot(week, generation_snapshot=pinned)
        if ids and str(week) in (pinned.get("horizon_snapshot_ids") or {})
        else {}
    )
    result = {}
    for asset in assets:
        if asset.kind != "player":
            continue
        pid = asset.asset_id
        player = (data.get("players") or {}).get(pid) or {}
        projection = dict(views[pid])
        if not valid_scoring:
            projection.update(
                value=None,
                display="Unavailable",
                gap_label="League scoring is unverified",
                availability="unavailable",
                reason="Insufficient supported scoring evidence; missing or unsupported scoring is not zero.",
            )
        source = ((snapshot or {}).get("players") or {}).get(pid) or {}
        projection.update(
            source_observed_at=source.get("source_timestamp"),
            freshness=freshness_state(source.get("source_timestamp")),
            retained_qualification=source.get("source_freshness")
            or source.get("sleeper_freshness"),
            refresh_evidence=refresh,
        )
        production = {
            "points_per_game": None,
            "sample_games": None,
            "season": league.get("season"),
            "league_id": league_id,
            "scoring_fingerprint": fingerprint,
            "source": None,
            "generation": None,
            "observed_at": None,
            "limitations": [
                "Compatible prepared actual production is unavailable; no zero or season rank is inferred."
            ],
        }
        if compatible:
            context = prepared_production_context(
                prepared, league_id=league_id, player_id=pid, data=data
            )
            average = next(
                (
                    w.fantasy_points
                    for w in context.windows
                    if w.label == "Season Average"
                ),
                None,
            )
            production.update(
                points_per_game=None,
                points_per_observation=average,
                sample_games=None,
                sample_observations=next((w.observation_count for w in context.windows if w.label == "Season Average"), None),
                denominator="completed_week_score_observations_not_games_played",
                source=context.source,
                generation=prepared["generation"],
                observed_at=context.updated_at,
                limitations=list(context.limitations),
            )
        age = asset.age
        if (
            not isinstance(age, (int, float))
            or isinstance(age, bool)
            or not isfinite(age)
        ):
            age = None
        result[pid] = {
            "player_id": pid,
            "name": asset.label,
            "nfl_team": player.get("team"),
            "age": age,
            "status": player.get("status") or "Unknown",
            "position": asset.position,
            "eligible_positions": player.get("fantasy_positions")
            or ([asset.position] if asset.position else []),
            "current_market": asset.trade_value,
            "market_evidence": asset.market_fact,
            "market_rank": {
                "label": "Market positional rank",
                "rank": asset.positional_rank,
                "cohort": "Priced rostered players in the selected league",
            },
            "season_fantasy_points_rank": None,
            "points_per_game_rank": None,
            "rank_limitation": "No compatible complete production-rank cohort is prepared.",
            "projection": projection,
            "production": production,
        }
    return result
