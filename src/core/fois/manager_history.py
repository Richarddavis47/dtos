"""Bounded descriptions of already attributed decisions. Never used to score."""

from collections import Counter, defaultdict
from math import isfinite
from statistics import median
import re

OUTCOMES = {
    "strong_positive_outcome": "favorable",
    "positive_outcome": "favorable",
    "mixed_neutral": "mixed",
    "negative_outcome": "unfavorable",
    "strong_negative_outcome": "unfavorable",
}


def season_decisions(trades):
    """Preserve package observations, never total unlike historical price scales."""
    ids = Counter((r.season, r.transaction_id) for r in trades)
    years = sorted(
        {r.season for r in trades if type(r.season) is int and 2000 <= r.season <= 2100}
    )[-20:]
    rows = defaultdict(list)
    for r in trades:
        if (
            r.season in years
            and r.transaction_id
            and ids[r.season, r.transaction_id] == 1
        ):
            rows[r.season].append(r)
    summaries = []
    for year, group in sorted(rows.items(), reverse=True):
        counts = Counter()
        examples = []
        relative = []
        for r in group:
            counts["trades"] += 1
            if r.process_score is not None:
                counts["rated"] += 1
            outcome = OUTCOMES.get(r.outcome_classification)
            if outcome and r.outcome_score is not None:
                counts[outcome if r.outcome_maturity == "mature" else "developing"] += 1
            if r.competitive_window_at_trade:
                counts["window"] += 1
            if r.incoming_asset_types and r.outgoing_asset_types:
                counts["packages"] += 1
                for direction, types, assets in (
                    ("in", r.incoming_asset_types, r.incoming_asset_ids),
                    ("out", r.outgoing_asset_types, r.outgoing_asset_ids),
                ):
                    counts[direction] += types.count("pick")
                    counts["first_" + direction] += sum(
                        bool(re.fullmatch(r"PICK-\d{4}-R1-ORIG\d+", a)) for a in assets
                    )
                if len(r.outgoing_asset_types) > 1 and tuple(
                    r.incoming_asset_types
                ) == ("player",):
                    counts["many_for_one"] += 1
            given, received = r.known_outgoing_value, r.known_incoming_value
            if (
                r.occurred_at
                and r.market_comparable is True
                and r.market_coverage_ratio == 1
                and all(
                    type(n) in (int, float) and isfinite(n) and n >= 0
                    for n in (given, received)
                )
            ):
                counts["priced"] += 1
                if given > 0:
                    relative.append(100 * (received - given) / given)
                examples.append(
                    dict(
                        date=r.occurred_at[:10],
                        given=given,
                        received=received,
                        outcome=outcome if r.outcome_maturity == "mature" else None,
                    )
                )
        summaries.append(
            dict(
                year=year,
                counts=dict(counts),
                n=len(relative),
                average=round(sum(relative) / len(relative), 2) if relative else None,
                median=round(median(relative), 2) if relative else None,
                example=max(examples, key=lambda e: e["date"], default=None),
            )
        )
    return summaries


def scouting(profile):
    """Read the manager's existing validated behavior counters, never franchise proxies."""
    from src.core.gm_behavioral_intelligence import GM_BEHAVIOR_METHOD_VERSION

    if not profile or profile.get("method_version") != GM_BEHAVIOR_METHOD_VERSION:
        return ""
    dimensions = {r.get("key"): r for r in profile.get("dimensions") or ()}
    findings = []
    for key, labels, asset in (
        (
            "draft_capital",
            {"acquire_pick": "picks acquired", "dispose_pick": "picks sent"},
            True,
        ),
        (
            "positional",
            {"acquire_QB": "quarterbacks acquired", "dispose_QB": "quarterbacks sent"},
            True,
        ),
        (
            "package_style",
            {
                "consolidation": "trades for fewer assets",
                "diversification": "trades for more assets",
            },
            False,
        ),
        ("timing", {"offseason": "offseason trades"}, False),
    ):
        dim = dimensions.get(key) or {}
        counts = (
            dim.get("supporting_asset_counts" if asset else "supporting_counts") or {}
        )
        for code, label in labels.items():
            if type(counts.get(code)) is int and counts[code] > 0:
                findings.append(f"{label.capitalize()} · {counts[code]}")
    return ". ".join(findings) + ("." if findings else "")


def acquisition_years(rows, drafting):
    """Small independent samples of the existing attributed history, with no grade."""
    years = defaultdict(Counter)
    for r in rows:
        if type(r.season) is not int or not 2000 <= r.season <= 2100:
            continue
        counts = years[r.season]
        counts["moves"] += 1
        if drafting:
            if r.value_over_expected is not None:
                counts["compared"] += 1
                counts["above"] += int(r.value_over_expected > 0)
                counts["below"] += int(r.value_over_expected < 0)
        elif (
            type(r.faab_bid) in (float, int)
            and isfinite(r.faab_bid)
            and r.faab_bid >= 0
        ):
            counts["known"] += 1
            counts["spent"] += r.faab_bid
    return [
        dict(year=y, counts=dict(years[y])) for y in sorted(years, reverse=True)[:20]
    ]
