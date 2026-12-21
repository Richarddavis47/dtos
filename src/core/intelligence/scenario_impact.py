"""Read-only hypothetical lineup and roster checks using the Trade adapters."""

from src.core.trade_intelligence.lineup import optimal_legal_lineup, eligible_positions
from src.core.trade_intelligence.roster_space import (
    roster_capacity,
    _ir_designation,
    _IR_OPTIONS,
    _IR_ALWAYS,
)
from src.core.projection_intelligence.sleeper_provider import freshness_state
from src.core.projection_intelligence.service import player_availability
from src.core.intelligence.roster_diagnostics import _bounded


def reserve_check(league, asset, row, fetched):
    if freshness_state(fetched) != "Fresh":
        return "Check the latest injury designation before using an IR slot."
    status = _ir_designation(row, asset.removeprefix("player:"), league)
    if status in _IR_ALWAYS:
        return None
    allowed = (league.get("settings") or {}).get(_IR_OPTIONS.get(status))
    if allowed == 1:
        return None
    if status in ("active", "questionable", "probable") or allowed == 0:
        return "This player does not qualify for injured reserve."
    return "Sleeper has not confirmed IR eligibility under these settings."


def space(assets, league):
    counts = roster_capacity(league, ((a["id"], a["role"]) for a in assets.values()
                                      if a["id"].startswith("player:")))
    return dict(room=counts["room"], ir=counts["reserves"]["IR"][0],
                taxi=counts["reserves"]["Taxi"][0])


def optimal(roster, slots, week, snapshot, bye, lookup, *, include_pool=False):
    """No fallback to submitted points or replacement zeroes."""
    from services.player_week_evidence import player_projection

    pool = []
    dates = []
    missing = []
    out = []
    for key, a in roster.items():
        if not key.startswith("player:") or a["role"] in ("IR", "Taxi"):
            continue
        pid = key[7:]
        raw = lookup(pid)
        if pid in bye:
            out.append(a["name"])
            continue
        pts, row, why = player_projection(snapshot, pid)
        state = player_availability(raw, row)
        if state in ("out", "ir", "injured_reserve", "suspended", "bye"):
            out.append(a["name"])
            continue
        if (
            why
            or state != "active"
            or row.get("availability") != "active"
            or raw.get("lineup_eligible") is False
            or freshness_state(row.get("source_timestamp")) != "Fresh"
            or a["role"] not in ("Starter", "Bench")
            or not eligible_positions(row)
        ):
            missing.append(a["name"])
            continue
        dates.append(row["source_timestamp"])
        pool.append(
            dict(
                id=pid,
                position=row.get("position"),
                fantasy_positions=row.get("fantasy_positions"),
                projected_points=pts,
            )
        )
    result = dict(
        week=week,
        missing=missing[:4],
        count=len(missing),
        out=out[:4],
        points=None,
        starters=[],
        observed=min(dates, default=None),
    )
    if not _bounded(slots, {"team": pool}) or not slots or len(pool) > 96:
        return result
    best = optimal_legal_lineup(pool, slots, week=week)
    if best.available:
        result["starter_ids"] = [entry.asset_id for entry in best.entries]
        result["starters"] = [
            [p.slot, roster["player:" + p.asset_id]["name"], p.projected_points]
            for p in best.entries
        ]
        if include_pool:
            from src.core.intelligence.decision_depth import cover
            entries = [vars(p) for p in best.entries]
            depth = cover(entries, pool)
            if depth:
                result['insurance'] = [
                    (roster['player:' + pid]['name'],
                     roster['player:' + effect['entrant']]['name'] if effect['entrant'] else None,
                     effect['loss'])
                    for pid, effect in depth['effects'].items()
                ]
        ages = [lookup(p.asset_id).get("age") for p in best.entries]
        if ages and all(type(n) in (float, int) and 15 <= n <= 65 for n in ages):
            result["age"] = round(sum(ages) / len(ages), 1)
        if not missing:
            result["points"] = best.projected_points
            if include_pool:
                result["eligible_ids"] = [p["id"] for p in pool]
        else:
            result["known"] = best.projected_points
    return result
