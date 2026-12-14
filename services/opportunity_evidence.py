"""Read-only, league-scoped football evidence for player investigations."""

from collections import defaultdict
from statistics import median, mean
from src.core.player_value_projection.sleeper_actuals import (
    METHOD,
    SOURCE,
    score_number,
    scoring_identity,
)
from src.core.projection_intelligence.service import player_availability
from services.franchise_value import instant


def production(data, ids):
    """Keep all explicit results. Only compare matched, completed three-week blocks."""
    league = data["league"]
    period = (league.get("settings") or {}).get("last_scored_leg")
    scoring = data.get("scoring_settings") or league.get("scoring_settings")
    pub = data.get("canonical_player_production") or {}
    actual = pub.get("sleeper_actuals") or {}
    archive = data.get("season_matchups") or {}
    if (
        not scoring
        or type(period) is not int
        or not 1 <= period <= 18
        or actual.get("method_version") != METHOD
        or actual.get("source") != SOURCE
        or not actual.get("source_generation")
        or actual.get("source_generation") != archive.get("semantic_generation")
        or actual.get("scoring_fingerprint") != scoring_identity(scoring)
        or str(actual.get("league_id")) != str(league.get("league_id"))
        or str(actual.get("season")) != str(league.get("season"))
    ):
        return {}
    compatible_usage = (
        pub.get("league_id") == actual["league_id"]
        and str(pub.get("season")) == str(actual["season"])
        and pub.get("scoring_fingerprint") == actual["scoring_fingerprint"]
    )
    result = {}
    for pid in ids:
        rows = (actual.get("players") or {}).get(pid) or []
        observed = {}
        conflicts = set()
        for row in rows[:36]:
            w = row.get("week")
            if (
                row.get("state") != "completed"
                or type(w) is not int
                or not 1 <= w <= period
                or str(row.get("season")) != str(league["season"])
            ):
                continue
            score = score_number(row.get("points"))
            if w in observed and observed[w] != score:
                conflicts.add(w)
            observed[w] = score
        scores = {
            w: v
            for w, v in sorted(observed.items())
            if w not in conflicts and v is not None
        }
        if not scores:
            continue
        usage = (
            (((pub.get("players") or {}).get(pid) or {}).get("opportunity_usage") or {})
            if compatible_usage
            else {}
        )
        matched = usage.get("through") == period and len(usage.get("weeks", [])) == 6
        weeks = usage["weeks"] if matched else list(range(period - 5, period + 1))
        values = [scores.get(w) for w in weeks]
        profile = dict(
            count=len(scores),
            average=round(mean(scores.values()), 2),
            week=max(scores),
            last=scores[max(scores)],
            through=period,
            usage=usage if matched else {},
            weeks=weeks,
        )
        # A retained zero without participation is a score, not proof of a played game.
        if None not in values and (matched or 0 not in values):
            profile.update(
                prior=median(values[:3]), recent=median(values[3:]), values=values
            )
        result[pid] = profile
    return result


def football_context(data, rid, service):
    """Reuse verified Win Now targets and check a bounded set of starter removals.
    A removal is a depth scenario, never a claim about trade processing or locks.
    """
    from src.core.intelligence.team_strength import compatible_profile
    from src.core.intelligence.win_now_targets import targets
    from src.core.intelligence.roster_diagnostics import _bounded
    from src.core.trade_intelligence.lineup import optimal_legal_lineup
    from services.player_week_evidence import player_projection, known_byes
    from src.core.projection_intelligence.sleeper_provider import freshness_state
    from src.core.intelligence.trade_window import trade_window_reason

    league = data["league"]
    week = data.get("week")
    closed = trade_window_reason(league, week)
    notes = dict(
        closed=closed,
        week=week,
        reason="No matching fresh lineup projections for this league.",
        fit={},
        projections={},
        byes=set(),
    )
    snap = service.snapshot() if service and data.get("team_strength") else None
    profile = compatible_profile(data, snap) if snap else None
    if not profile or type(week) is not int:
        return notes
    slots = league.get("roster_positions") or []
    pools = {str(t["roster_id"]): t.get("players") or [] for t in data["teams"]}
    if not _bounded(slots, pools) or str(rid) not in pools:
        return notes
    # Restored JSON maps can use string week keys. Do not silently pick
    # between conflicting week records or mutate the published profile.
    from src.core.intelligence.team_strength import restore_cached_week_keys

    teams = {k: dict(v) for k, v in profile["teams"].items()}
    profile = {**profile, "teams": teams}
    try:
        restore_cached_week_keys({"team_strength": profile})
    except ValueError:
        return notes
    team = teams.get(str(rid)) or {}
    weeks = team.get("weekly") or {}
    baseline = weeks.get(week) or weeks.get(str(week)) or {}
    reserve = (baseline.get("reserve_capacity") or {}).get("qualification") or {}
    if not closed and all(
        week in (t.get("weekly") or {}) for t in profile["teams"].values()
    ):
        found, why = targets(data, rid, profile, service)
        notes["reason"] = (
            why or "No verified gain in the bounded target review for this player."
        )
        for row in found:
            notes["fit"][row["pid"]] = dict(
                gain=row["gain"], week=row["week"], slot=row["slot"]
            )
    notes["byes"] = set(known_byes(profile, week))
    current = service.week_snapshot(week, generation_snapshot=snap)
    if (
        not current
        or current.get("week") != week
        or any(
            current.get(k) != snap.get(k)
            for k in ("league_id", "season", "horizon_generation", "scoring_profile_id")
        )
    ):
        return notes
    pool = []
    for player in pools[str(rid)]:
        pid = str(player["id"])
        if (
            pid in notes["byes"]
            or player.get("roster_slot") in ("IR", "Taxi", "Reserve")
            or player.get("lineup_eligible") is False
        ):
            continue
        score, row, reason = player_projection(current, pid)
        if (
            reason
            or player_availability(player, row) != "active"
            or row.get("availability") != "active"
            or freshness_state(row.get("source_timestamp")) != "Fresh"
        ):
            return notes
        notes["projections"][pid] = score
        pool.append(
            dict(
                id=pid,
                position=row.get("position"),
                fantasy_positions=row.get("fantasy_positions"),
                projected_points=score,
            )
        )
    if (
        not baseline.get("available")
        or reserve.get("conclusion_state") != "current"
        or not reserve.get("calculation_supported")
    ):
        return notes
    best = optimal_legal_lineup(pool, slots, week=week)
    if not best.available or best.projected_points != (
        baseline.get("optimal") or {}
    ).get("projected_points"):
        return notes
    starters = {e.asset_id: e for e in best.entries}
    if len(starters) > 24:
        return notes
    for row in pool:
        pid = row["id"]
        # An unselected player has zero marginal starter impact. Depth still matters.
        alternative = (
            optimal_legal_lineup([p for p in pool if p["id"] != pid], slots, week=week)
            if pid in starters
            else best
        )
        if not alternative.available:
            continue
        new = {e.asset_id for e in alternative.entries}
        changes = [
            p
            for p in pool
            if p["id"] not in new
            and p["id"] != pid
            and p["position"] == row["position"]
        ]
        notes["fit"][pid] = dict(
            week=week,
            starter=pid in starters,
            loss=round(best.projected_points - alternative.projected_points, 2),
            backup=next(iter(sorted(new - set(starters))), None),
            depth=len(changes),
        )
    return notes


def peer_medians(records, population=None):
    groups = defaultdict(list)
    for row in records:
        p = row["production"]
        if (
            (population is None or row["pid"] in population)
            and p.get("values")
            and row["position"]
            and row["ownership"]["owner"]
        ):
            groups[(row["position"], tuple(p["weeks"]))].append(p["recent"])
    for row in records:
        p = row["production"]
        sample = groups[(row["position"], tuple(p.get("weeks", ())))]
        if len(sample) >= 3:
            row.update(peer=median(sample), peers=len(sample))


def dated_shift(price, trend, pid, evidence):
    from src.core.market_trends.models import has_comparable_movement

    if price is None or not has_comparable_movement(trend, "player:" + pid):
        return {}
    start, end = (
        instant(trend.get("comparison_start_at")),
        instant(trend.get("comparison_end_at")),
    )
    if (
        not start
        or not end
        or start >= end
        or instant(evidence.get("observed_at")) != end
    ):
        return {}
    # Identical saved and current endpoints are permitted only if the reader
    # explicitly confirmed the duplicate, never from a coincidental date.
    if (
        trend.get("comparison_scope") != "historical_to_current"
        and trend.get("current_qualification")
        != "The current quote repeats the latest saved observation."
    ):
        return {}
    delta = trend["magnitude"]
    if not 0 <= price - delta <= 1000:
        return {}
    return dict(
        start=start.isoformat(),
        end=end.isoformat(),
        change=delta,
        prior=price - delta,
        days=((end - start).total_seconds() / 86400),
    )
