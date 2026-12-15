"""Read-only views of one league's existing manager grades and prepared weeks."""

from collections import defaultdict
from statistics import median

from services.manager_seasons import season_sample
from services.season_review import official_comparison, review
from src.core.fois.configuration import DEFAULT_FOIS_CONFIGURATION
from src.core.fois.identity import canonical_league_identity, identity_from_team
from src.core.fois.scoring import contributing_metrics


SECTIONS = {
    "trading_asset_management": "Trading",
    "drafting_talent_evaluation": "Drafting",
    "waivers_transactions": "Waivers and free agency",
    "lineup": "Lineup management",
    "roster_construction": "Asset management",
    "results": "Competitive results",
}


def timeline(score):
    results = next(
        (c for c in score.category_scores if c.category_key == "results"), None
    )
    return (
        sorted((results.details or {}).get("timeline") or (), key=lambda r: r["season"])
        if results
        else []
    )


def recent_finish(score):
    seasons = timeline(score)
    if len(seasons) < 2:
        return None
    old, new = seasons[-2:]
    size = new.get("league_size")
    if (
        new["season"] != old["season"] + 1
        or new["season"] != score.evaluation_end_season
        or not size
        or size != old.get("league_size")
        or not all(1 <= (r.get("finish") or 0) <= size for r in (old, new))
    ):
        return None
    return old, new


def comparison_key(score, category=None):
    """Cohort membership is conservative. Grades are never recalculated here."""
    floors = DEFAULT_FOIS_CONFIGURATION.minimum_sample_sizes
    seasons = timeline(score)
    if (
        not score.owner_id
        or not score.gm_id
        or not score.evidence_revalidated
        or score.evidence_state == "retained_not_revalidated"
        or score.evaluation_kind != "current_canonical"
        or len(seasons) < floors["results"]
        or len(seasons) != score.seasons_evaluated
        or score.evaluation_end_season - score.evaluation_start_season + 1
        != len(seasons)
    ):
        return None
    results = next(c for c in score.category_scores if c.category_key == "results")
    history = (results.details.get("rebuild_summary") or {}).get("history_completeness")
    if history != 100:
        return None
    coverage = []
    for i, r in enumerate(seasons):
        if not all(type(r.get(k)) is int and r[k] >= 0 for k in ("wins", "losses")):
            return None
        games = r["wins"] + r["losses"]
        size = r.get("league_size")
        if (
            r["season"] != score.evaluation_start_season + i
            or not size
            or not 1 <= (r.get("finish") or 0) <= size
            or not games
        ):
            return None
        coverage.append((r["season"], size, games))
    basis = []
    for c in score.category_scores:
        if c.normalized_score is None or category and category != c.category_key:
            continue
        metrics = contributing_metrics(c.metric_scores)
        if not metrics:
            return None
        if c.category_key in (
            "trading_asset_management",
            "drafting_talent_evaluation",
            "waivers_transactions",
        ):
            # No validated independent opportunity floor for a waiver-quality rank.
            floor = {
                "trading_asset_management": floors["trades"],
                "drafting_talent_evaluation": floors["drafts"],
            }.get(c.category_key)
            if not floor or any(
                m.sample_size < floor or m.completeness < 100 for m in metrics
            ):
                return None
        basis.append(
            (
                c.category_key,
                c.weight,
                tuple(
                    (
                        m.metric_key,
                        m.metric_definition_version,
                        m.metric_weight,
                        m.sample_size if c.category_key != "results" else None,
                    )
                    for m in metrics
                ),
            )
        )
    if not basis or (not category and (score.overall_score is None or len(basis) < 2)):
        return None
    return (
        score.league_id,
        score.model_version,
        score.configuration_version,
        score.category_definition_version,
        score.evidence_version,
        tuple(coverage),
        tuple(basis),
    )


def comparisons(scores, retained):
    """Rank equal numbers equally. Category comparison uses other managers only."""
    cohorts = defaultdict(dict)
    for score in scores:
        if retained(score):
            continue
        for key, value in [(None, score.overall_score)] + [
            (c.category_key, c.normalized_score) for c in score.category_scores
        ]:
            if value is None:
                continue
            basis = comparison_key(score, key)
            if basis:
                cohorts[key, basis][score.gm_id] = value
    result = defaultdict(dict)
    for (key, _), values in cohorts.items():
        if len(values) < 2:
            continue
        for gm, score in values.items():
            others = [v for k, v in values.items() if k != gm]
            result[gm][key] = dict(
                rank=1 + sum(v > score for v in others),
                size=len(values),
                median=median(others),
            )
    return result


def current_team(data, score):
    league = data.get("league") or {}
    if not score.owner_id or str(league.get("league_id") or "") != score.league_id:
        return None
    root = canonical_league_identity(league)
    matches = [
        t
        for t in data.get("teams") or ()
        if f"{root}:franchise:{t.get('roster_id')}" == score.franchise_id
    ]
    if len(matches) != 1:
        return None
    team = matches[0]
    identity = identity_from_team(root, team)
    if (
        identity.gm_id != score.gm_id
        or identity.owner_id != str(score.owner_id)
        or any(
            str(team.get(k, league.get(k))) != str(league.get(k))
            for k in ("season", "league_id")
        )
    ):
        return None
    return team


def current_results(data, team):
    """One requested franchise, one latest-week review. Never load another season."""
    if not team or type(team.get("roster_id")) is not int:
        return {}
    rid = team["roster_id"]
    from services.planning_activity import events, acquisitions
    from services.manager_outcomes import market_pair, wealth, movement_study

    league = data.get("league") or {}
    if not league.get("season") or not 1 <= len(data.get("teams") or ()) <= 32:
        return {}
    activity = events(data)
    portfolio = wealth(data, team, market_pair(data))
    sample = season_sample(data, rid, activity=activity)
    if not sample:
        from services.manager_seasons import outcomes

        moves = acquisitions(data, rid, {"rostered": {}}, prepared=activity)
        return dict(
            portfolio=portfolio,
            activity=dict(
                season=league["season"],
                moves=moves,
                groups=outcomes(data, rid, moves),
                automatic=(league.get("settings") or {}).get("best_ball") == 1,
            ),
        )
    from services.franchise_planning import present_strength

    latest = sample["last_week"]
    report = review(data, rid, only_week=latest)
    totals = official_comparison(team, report["weeks"], not report["missing"])
    return dict(
        sample=sample,
        portfolio=portfolio,
        study=movement_study(data, team, sample, activity, report, portfolio),
        strength=present_strength(report),
        peer=report["peer_record"],
        retained=report["retained"],
        totals=totals if totals.get("checked") else {},
        opportunity=next(iter(report["opportunities"]), None),
        detail=next((r for r in report["weekly"] if r["week"] == latest), {}),
    )
