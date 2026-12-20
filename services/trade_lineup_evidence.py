"""Pure admission of completed lineup comparisons, never projection or solving.

A failed window does not invalidate independent weeks. Validation compares the
recorded values/identities; it never fills a missing delta or changes a price.
"""

from decimal import Decimal, InvalidOperation
from math import isclose, isfinite


def number(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and isfinite(value)
    )


def same_number(left, right):
    return (
        number(left) and number(right) and isclose(left, right, rel_tol=0, abs_tol=1e-8)
    )


def remaining_lineup_points(result, admissions):
    """Summarize only recorded, calendar-scoped weeks after the selected week."""
    selected = (((result.get('provenance') or {}).get('inputs') or {}).get('projection_evidence') or {}).get('week')
    timing = ((result.get('multi_horizon_impact') or {}).get('timing') or {}).get('sides') or {}
    if not timing and (type(selected) is not int or not 1 <= selected <= 18):
        return None
    strategies = (result.get('dimensions') or {}).get('strategic_fit') or {}
    sides = {}
    for side, evidence in admissions.items():
        week_selected = (timing[side].get('week') if side in timing else selected)
        horizons = (strategies.get(side) or {}).get('horizons') or {}
        periods = [(horizons.get(name) or {}).get('weeks_requested')
                   for name in ('rest_of_regular_season', 'playoff_window')]
        known = [period for period in periods if isinstance(period, (list, tuple))
                 and all(type(week) is int and 1 <= week <= 18 for week in period)]
        weeks = sorted({week for period in known for week in period
                        if type(week_selected) is int and week > week_selected})
        compared = [week for week in weeks if number((evidence['weekly'].get(week) or {}).get('delta'))]
        missing_reasons = {lineup_point_gap(evidence, week) for week in weeks if week not in compared}
        sides[side] = {
            'weeks': weeks, 'compared': compared, 'calendar_complete': len(known) == len(periods),
            'selected_week': week_selected,
            'subtotal': total(evidence['weekly'][week]['delta'] for week in compared) if compared else None,
            'provisional': any(evidence['weekly'][week]['state'] != 'supported' for week in compared),
            'selected_reason': None
            if number((evidence['horizons'].get('current_week') or {}).get('delta'))
            else lineup_point_gap(evidence, week_selected),
            'future_reason': next(iter(missing_reasons)) if len(missing_reasons) == 1 else None,
        }
    side_weeks = {row['selected_week'] for row in sides.values()}
    return {'selected_week': next(iter(side_weeks)) if len(side_weeks) == 1 else None, 'sides': sides}


def lineup_point_gap(evidence, week):
    """Explain a withheld value using the already admitted phase facts."""
    if evidence['identity_state'] == 'incompatible':
        return 'incompatible'
    if evidence['identity_state'] == 'unavailable':
        return 'missing_context'
    row = evidence['weekly'].get(week)
    if row is None:
        return 'missing_week'
    if row['pre'] is None:
        return 'missing_both' if row['post'] is None else 'missing_before'
    if row['post'] is None:
        return 'missing_after'
    return 'unverified_change'


def total(values):
    return float(sum((Decimal(str(v)) for v in values), Decimal(0)))


def weekly_total_display(value):
    """Expanded analytical totals: retain useful precision, cap binary artifacts."""
    if not number(value):
        return 'Unavailable'
    try:
        rounded = Decimal(str(value)).quantize(Decimal('0.0001'))
        return '0' if rounded == 0 else format(rounded, 'f').rstrip('0').rstrip('.')
    except InvalidOperation:
        return 'Unavailable'


def diagnostic_summary_display(diagnostic):
    """Format only the known producer's numerical sentence, after hashing."""
    from src.ui.intelligence_presentation import manager_points
    source = diagnostic.get('summary') or ''
    marker = ' Sleeper-projected points.'
    if (source.startswith('Package optimal lineup: ') and marker in source
            and 'pre_optimal_points' in diagnostic and 'post_optimal_points' in diagnostic):
        tail = source.partition(marker)[2]
        return ('Package optimal lineup: ' + manager_points(diagnostic['pre_optimal_points'])
                + ' → ' + manager_points(diagnostic['post_optimal_points']) + marker + tail)
    return source


def counterparty_summary_display(result):
    source = result.get('counterparty_summary') or result.get('why_they_would_do_it')
    diagnostic = (((result.get('dimensions') or {}).get('roster_diagnostics') or {}).get('sides') or {}).get('partner') or {}
    original = diagnostic.get('summary')
    if original and source and source.endswith(original):
        return source[:-len(original)] + diagnostic_summary_display(diagnostic)
    return source


def completed_lineup_evidence(result, side="active"):
    inputs = (result.get("provenance") or {}).get("inputs") or {}
    projection = inputs.get("projection_evidence") or {}
    impact = result.get("multi_horizon_impact") or {}
    strategies = (result.get("dimensions") or {}).get("strategic_fit") or {}
    strategy = strategies.get(side) or {}
    diagnostic = (
        ((result.get("dimensions") or {}).get("roster_diagnostics") or {}).get("sides")
        or {}
    ).get(side) or {}
    snapshots = projection.get("horizon_snapshot_ids") or {}
    required = ("league_id", "season", "week", "scoring_profile_id", "generation")
    missing = any(projection.get(key) in (None, "") for key in required)
    missing |= (
        not inputs.get("league_id")
        or not inputs.get("projection_generation")
        or not impact.get("projection_generation")
        or not impact.get("league_id")
    )
    pairs = [
        (inputs.get("league_id"), projection.get("league_id")),
        (inputs.get("league_id"), impact.get("league_id")),
        (inputs.get("projection_generation"), projection.get("generation")),
        (projection.get("generation"), impact.get("projection_generation")),
    ]
    # New producers repeat the pinned context explicitly; old completed views
    # remain bound through their generation and per-week snapshot references.
    pairs += [
        (projection.get(key), impact.get(key))
        for key in ("season", "scoring_profile_id")
        if impact.get(key) is not None
    ]
    if impact.get("current_week") is not None:
        pairs.append((projection.get("week"), impact["current_week"]))
    conflict = any(
        a is not None and b is not None and str(a) != str(b) for a, b in pairs
    )
    identity_state = (
        "incompatible" if conflict else "unavailable" if missing else "compatible"
    )
    common = {
        "season": projection.get("season"),
        "league_id": inputs.get("league_id"),
        "scoring_profile_id": projection.get("scoring_profile_id"),
        "projection_generation": inputs.get("projection_generation"),
    }
    numeric_state = diagnostic.get("numeric_impact_state") or "unavailable"
    timing = ((impact.get('timing') or {}).get('sides') or {}).get(side)
    selected = timing.get('week') if timing else projection.get('week')
    weekly = {}
    for key, row in (
        ((impact.get("sides") or {}).get(side) or {}).get("weekly") or {}
    ).items():
        try:
            week = int(key)
        except (TypeError, ValueError):
            continue
        # Current-week rows use the enriched published root snapshot; future
        # weeks use the pinned horizon manifest's individual snapshot handles.
        expected = (
            projection.get("projection_snapshot_id")
            if week == projection.get("week")
            else snapshots.get(str(week))
        )
        phases = {}
        conditional = numeric_state != "supported"
        for phase in ("pre", "post"):
            observed = row.get(phase) or {}
            points = (observed.get("optimal") or {}).get("projected_points")
            reference = observed.get("projection_snapshot_id")
            qualification = (observed.get("reserve_capacity") or {}).get(
                "qualification"
            ) or {}
            phase_conflict = any(
                observed.get(k) is not None and str(observed[k]) != str(v)
                for k, v in (
                    ("week", week),
                    ("season", projection.get("season")),
                    ("scoring_profile_id", projection.get("scoring_profile_id")),
                )
            )
            phase_conflict |= bool(
                qualification.get("scoring_profile_id") is not None
                and qualification["scoring_profile_id"]
                != projection.get("scoring_profile_id")
            )
            valid = (
                identity_state == "compatible"
                and bool(expected)
                and reference == expected
                and observed.get("available") is True
                and number(points)
                and not phase_conflict
            )
            phases[phase] = points if valid else None
            conditional |= qualification.get("conclusion_state") != "current"
        delta = row.get("delta")
        valid_delta = (
            phases["pre"] is not None
            and phases["post"] is not None
            and same_number(delta, total([phases["post"], -phases["pre"]]))
        )
        weekly[week] = {
            **common,
            "week": week,
            **phases,
            "delta": delta if valid_delta else None,
            "state": "incompatible"
            if conflict
            else "unavailable"
            if not valid_delta
            else "provisional"
            if conditional
            else "supported",
        }
    horizons = {}
    for name, row in (strategy.get("horizons") or {}).items():
        requested = row.get("weeks_requested") or []
        valid_weeks = (
            bool(requested)
            and all(type(w) is int for w in requested)
            and len(set(requested)) == len(requested)
        )
        if name == "current_week":
            valid_weeks &= requested == [selected]
        complete = (
            valid_weeks
            and row.get("availability") == "complete"
            and set(row.get("pre_supported_weeks") or []) == set(requested)
            and set(row.get("post_supported_weeks") or []) == set(requested)
            and all((weekly.get(w) or {}).get("delta") is not None for w in requested)
        )
        delta = row.get("delta")
        if complete:
            complete = (
                same_number(
                    row.get("pre_total"), total([weekly[w]["pre"] for w in requested])
                )
                and same_number(
                    row.get("post_total"), total([weekly[w]["post"] for w in requested])
                )
                and same_number(delta, total([weekly[w]["delta"] for w in requested]))
            )
        comparable = row.get("comparable_weeks") or []
        supported = (
            [w for w in requested if (weekly.get(w) or {}).get("delta") is not None]
            if valid_weeks
            else []
        )
        subtotal = row.get("supported_week_delta_subtotal")
        subtotal_valid = (
            bool(supported)
            and comparable == supported
            and same_number(subtotal, total([weekly[w]["delta"] for w in supported]))
        )
        horizons[name] = {
            **common,
            "delta": delta if complete else None,
            "pre_total": row.get("pre_total") if complete else None,
            "post_total": row.get("post_total") if complete else None,
            "state": "incompatible"
            if conflict
            else "not_applicable"
            if row.get("availability") == "not_applicable" and row.get("weeks_requested") == [] and delta is None
            else "unavailable"
            if not complete
            else "provisional"
            if any(weekly[w]["state"] != "supported" for w in requested)
            else "supported",
            "weeks": requested,
            "coverage": row.get("availability"),
            "availability_state": numeric_state,
            "subtotal": subtotal if subtotal_valid else None,
            "comparable_weeks": supported if subtotal_valid else [],
        }
    production = strategy.get("production_evidence") or {}
    counted = production.get("weeks_counted_once") or []
    mean = production.get("mean_weekly_delta")
    valid_mean = (
        bool(counted)
        and len(set(counted)) == len(counted)
        and all((weekly.get(w) or {}).get("delta") is not None for w in counted)
    )
    if valid_mean:
        valid_mean = same_number(
            mean, total([weekly[w]["delta"] for w in counted]) / len(counted)
        )
    invalid = any(
        row.get("delta") is not None and horizons[name]["delta"] is None
        for name, row in (strategy.get("horizons") or {}).items()
    )
    invalid |= any(
        row.get("delta") is not None
        and (weekly.get(int(week)) or {}).get("delta") is None
        for week, row in (
            ((impact.get("sides") or {}).get(side) or {}).get("weekly") or {}
        ).items()
        if str(week).isdigit()
    )
    invalid |= mean is not None and not valid_mean
    return {
        "identity_state": identity_state,
        "invalid_comparison": bool(invalid),
        "weekly": weekly,
        "horizons": horizons,
        "mean_weekly_delta": mean if valid_mean else None,
        "weeks_counted_once": counted if valid_mean else [],
    }


def completed_lineup_admissions(result):
    """One local view per side, freshly built at each consumption boundary.

    Callers may reuse this immutable-by-convention view during one synchronous
    formatting call. Nothing is cached globally or attached to the result.
    """
    return {
        side: completed_lineup_evidence(result, side) for side in ("active", "partner")
    }
