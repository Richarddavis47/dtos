"""Period-specific comparisons requested explicitly from Manager Grades."""

from collections import Counter, defaultdict
from statistics import mean

from src.ui.customer_experience import counted
from services.manager_report import comparisons, current_team, timeline
from src.core.fois.category_findings import CATEGORY_LABELS as SECTIONS
from services.manager_outcomes import market_pair
from services.season_review import official_comparison
from services.season_performance import season_performance
from services.manager_seasons import season_sample, outcomes
from services.planning_activity import events, acquisitions
from services.franchise_value import measure, cohort, signature

AREAS = {"overall": "Overall management", **SECTIONS}


def periods(scores, data, area, activity):
    league = data.get("league") or {}
    season = str(league.get("season") or "")
    result = {"history": "Available management history"}
    if (
        season.isdecimal()
        and scores
        and 0 < len(data.get("teams") or []) <= 32
        and scores[0].league_id == str(league.get("league_id"))
    ):
        if (
            (
                area in ("lineup", "results")
                and any(
                    season_performance(data, t.get("roster_id"))["weeks"]
                    for t in (data.get("teams") or [])[:32]
                )
            )
            or (area == "roster_construction" and data.get("value_observed_at"))
            or (
                area == "drafting_talent_evaluation"
                and any(
                    str(d.get("league_id")) == str(league["league_id"])
                    and str(d.get("season")) == season
                    and (d.get("settings") or {}).get("player_type") == 1
                    and d.get("status") == "complete"
                    for d in data.get("drafts") or ()
                )
                and data.get("draft_picks")
            )
            or (
                area in ("trading_asset_management", "waivers_transactions")
                and any(
                    e["kind"]
                    in (
                        ("trade",)
                        if area == "trading_asset_management"
                        else ("waiver", "free_agent")
                    )
                    for e in activity or ()
                )
            )
        ):
            result["current"] = f"{season} · Franchise results"
    if area in (
        "results",
        "trading_asset_management",
        "waivers_transactions",
        "drafting_talent_evaluation",
    ):
        years = sorted(
            {
                r["season"] if area == "results" else r["year"]
                for s in scores
                for r in (timeline(s) if area == "results" else trades(s, area))
            },
            reverse=True,
        )
        if len(years) >= 3 and years[0] - years[2] == 2:
            result["recent"] = f"{years[2]}–{years[0]} · Three seasons"
        result.update({str(year): str(year) for year in years[:20]})
    return result


def trades(score, area="trading_asset_management"):
    cat = next(
        (c for c in score.category_scores if c.category_key == area),
        None,
    )
    return (cat.details or {}).get("seasons", []) if cat else []


def history_result(score, area, year, years):
    if area == "results":
        rows = [r for r in timeline(score) if r["season"] in years]
        if len(rows) != len(years) or not all(
            r.get("league_size") and 1 <= (r.get("finish") or 0) <= r["league_size"]
            for r in rows
        ):
            return None
        positions = [r["finish"] for r in rows]
        label = (
            f"Finished #{positions[0]}"
            if len(rows) == 1
            else f"Average finish · {mean(positions):.2f}"
        )
        return dict(
            label=label,
            note=f"{counted(sum(bool(r.get('playoff')) for r in rows), 'recorded playoff appearance')} in {counted(len(rows), 'season')}.",
            value=-mean(positions),
            key=tuple(
                (r["season"], r["league_size"], r["wins"] + r["losses"]) for r in rows
            )
            if score.owner_id
            and score.evidence_revalidated
            and all(
                None not in (r.get("wins"), r.get("losses"))
                and r["wins"] + r["losses"] > 0
                for r in rows
            )
            else None,
        )
    rows = [r["counts"] for r in trades(score, area) if r["year"] in years]
    if not rows:
        return None
    counts = sum((Counter(r) for r in rows), Counter())
    scope = f"Records in {len(rows)} of {counted(len(years), 'season')}."
    if area == "drafting_talent_evaluation":
        return dict(
            label=counted(counts["moves"], "draft selection"),
            note=scope
            + (
                f" Of {counts['compared']} with a value comparison by slot, {counts['above']} were above and {counts['below']} below."
                if counts["compared"]
                else " No matching draft-time slot prices."
            ),
        )
    if area == "waivers_transactions":
        return dict(
            label=counted(counts["moves"], "roster move"),
            note=scope
            + (
                f" Recorded waiver spending · {counts['spent']:g} across {counted(counts['known'], 'bid')}. Budget rules can differ."
                if counts["known"]
                else " No bids recorded."
            ),
        )
    return dict(
        label=f"{counts['trades']} recorded · {counts['rated']} rated at the time",
        note=scope
        + (
            f" Later outcomes · {counts['favorable']} favorable, {counts['mixed']} mixed and {counts['unfavorable']} unfavorable."
            if any(counts[k] for k in ("favorable", "mixed", "unfavorable"))
            else " No mature outcome comparisons."
        ),
    )


def current_result(data, team, area, activity, snapshot, standings):
    rid = team["roster_id"]
    if area == "roster_construction":
        roster = (snapshot or {}).get("teams", {}).get(str(rid))
        if (
            not roster
            or not team.get("owner_id")
            or roster.get("owner") != signature(team["owner_id"])
        ):
            return None
        amount = measure(snapshot, rid)
        row = standings.get(str(rid))
        if amount is None:
            value, n, total, _ = roster["groups"]["Total"]
            return dict(
                label=f"{value:,.0f} priced subtotal",
                note=f"{n} of {total} prices. No complete rank.",
            )
        return dict(
            label=f"{amount:,.0f} Neutral Market points",
            note="Franchise holdings only.",
            rank=row["rank"] if row else None,
            size=len(standings),
        )
    if area in ("results", "lineup"):
        report = season_performance(data, rid)
        if not report["weeks"]:
            return None
        note = f"{len(report['weeks'])} of {len(report['expected_weeks'])} regular-season scores."
        if report["retained"]:
            note += " Includes saved scores."
        if area == "results":
            return dict(
                label=f"{report['average']:.2f} points per week",
                note=note,
                value=report["average"],
                key=tuple(r["week"] for r in report["weeks"])
                if not report["missing"] and not report["retained"]
                else None,
            )
        totals = official_comparison(team, report["weeks"], not report["missing"])
        if totals.get("checked") and totals["percent"] is not None:
            return dict(
                label=f"{totals['percent']:.2f}% of Sleeper Max PF",
                note=note + " Depth and injuries affect this comparison.",
            )
        return dict(
            label=f"{sum(r['points'] for r in report['weeks']):.2f} recorded points",
            note=note + " No matching Max PF comparison.",
        )
    if activity is None:
        return None
    sample = season_sample(data, rid, activity=activity)
    if not sample:
        additions = acquisitions(data, rid, {"rostered": {}}, prepared=activity)
        sample = dict(groups=outcomes(data, rid, additions))
    groups = {
        "waivers_transactions": ["waiver", "free_agent"],
        "drafting_talent_evaluation": ["rookie"],
        "trading_asset_management": ["trade"],
    }[area]
    moves = [g for key, g in sample.get("groups", {}).items() if key in groups]
    if not moves:
        return None
    n = sum(m["covered"] for m in moves)
    if n:
        return dict(
            label=f"{sum(m['appearances'] for m in moves)} scoring appearances · {sum(m['points'] or 0 for m in moves):.2f} points",
            note=f"{n} of {sum(m['periods'] for m in moves)} player periods measured. Samples vary.",
        )
    return dict(
        label=f"Recorded moves · {sum(m['deals'] for m in moves)}",
        note="No complete scoring period confirmed.",
    )


def board(data, scores, retained, area, period):
    if area not in AREAS:
        area = "overall"
    league = data.get("league") or {}
    activity = (
        events(data)
        if (
            area
            in (
                "trading_asset_management",
                "waivers_transactions",
                "drafting_talent_evaluation",
            )
            and scores
            and league.get("league_id")
            and str(league["league_id"]) == scores[0].league_id
            and league.get("season")
            and 0 < len(data.get("teams") or ()) <= 32
        )
        else None
    )
    choices = periods(scores, data, area, activity)
    if period not in choices:
        period = "history"
    key = None if area == "overall" else area
    peers = comparisons(scores, retained) if period == "history" else {}
    years = (
        [int(k) for k in choices if k.isdecimal()][:3]
        if period == "recent"
        else [int(period)]
        if period.isdecimal()
        else []
    )
    pair = (
        market_pair(data)
        if period == "current" and area == "roster_construction"
        else ()
    )
    snapshot = pair[-1] if pair else None
    standings = cohort(snapshot)
    rows = []
    groups = defaultdict(list)
    for score in scores:
        result = None
        team = current_team(data, score)
        if period == "current":
            if team and type(team.get("roster_id")) is int:
                result = current_result(data, team, area, activity, snapshot, standings)
        elif period == "history":
            cat = next(
                (c for c in score.category_scores if c.category_key == area), None
            )
            grade = (
                cat.normalized_score
                if cat
                else score.overall_score
                if not key
                else None
            )
            if grade is not None:
                stats = cat or score
                result = dict(
                    label=f"{stats.letter_grade if cat else score.overall_letter_grade} · {grade:g}",
                    note=f"{counted(score.seasons_evaluated, 'completed season')} · {stats.completeness:g}% evidence coverage.",
                    **peers[score.gm_id].get(key, {}),
                )
            elif area == "lineup":
                result = dict(
                    label="No career coaching grade",
                    note="Select franchise results for recorded team outcomes.",
                )
            elif cat and (cat.details or {}).get("activity"):
                result = dict(
                    label=f"Recorded decisions · {cat.details['activity']}",
                    note="Activity alone cannot establish performance.",
                )
        elif years:
            result = history_result(score, area, period, years)
        if not result:
            result = dict(
                label="No matching record",
                note="Review the individual report for other measurements.",
            )
        if retained(score) and period != "current":
            result["note"] = "RETAINED / NOT REVALIDATED · " + result["note"]
        elif result.get("key"):
            groups[result["key"]].append(result)
        rows.append((score, result))
    for cohort_rows in groups.values():
        if len(cohort_rows) > 1:
            for r in cohort_rows:
                r.update(
                    rank=1 + sum(other["value"] > r["value"] for other in cohort_rows),
                    size=len(cohort_rows),
                )
    return (
        area,
        period,
        choices,
        sorted(
            rows,
            key=lambda pair: ((pair[0].gm_name or "").casefold(), pair[0].gm_id or ""),
        ),
    )
