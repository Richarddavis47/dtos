"""Interpret assessment categories without revising any historical score."""
from math import isfinite

from src.core.fois.models import EvaluationKind

CATEGORY_LABELS = {
    "trading_asset_management": "Trading",
    "drafting_talent_evaluation": "Drafting",
    "waivers_transactions": "Waivers and free agency",
    "lineup": "Lineup management",
    "roster_construction": "Asset management",
    "results": "Competitive results",
}


def category_key(row):
    # Early category rows used the short trading key. The former combined
    # display name is not an alias for roster construction.
    return "trading_asset_management" if row.category_key == "trading" else row.category_key


def category_label(row):
    return CATEGORY_LABELS.get(category_key(row), row.category_name)


def graded_categories(categories):
    """A zero is a grade. Unrecognized or duplicate rows cannot resolve a claim."""
    keys = [category_key(row) for row in categories]
    return tuple(
        row for row in categories
        if category_key(row) in CATEGORY_LABELS and keys.count(category_key(row)) == 1
        and type(row.normalized_score) in (int, float) and isfinite(row.normalized_score)
    )


def category_extremes(categories):
    """Return every tied high and low category, or neither when they are equal."""
    rated = graded_categories(categories)
    if len(rated) < 2:
        return (), ()
    high = max(row.normalized_score for row in rated)
    low = min(row.normalized_score for row in rated)
    if low == high:
        return (), ()
    return (
        tuple(row for row in rated if row.normalized_score == high),
        tuple(row for row in rated if row.normalized_score == low),
    )


def earlier_assessment(score, *, current_source=True):
    return (
        not current_source or not score.evidence_revalidated
        or score.evidence_state == "retained_not_revalidated"
        or score.evaluation_kind != EvaluationKind.CURRENT_CANONICAL.value
    )


def current_category_fields(score, *, current_source=True):
    """Public summary fields describe this assessment's verified category rows."""
    high, low = (), ()
    if not earlier_assessment(score, current_source=current_source):
        high, low = category_extremes(score.category_scores)
    return {
        "strongest_category": category_label(high[0]) if len(high) == 1 else None,
        "weakest_category": category_label(low[0]) if len(low) == 1 else None,
        "strengths": tuple(map(category_label, high)),
        "improvement_areas": tuple(map(category_label, low)),
    }
