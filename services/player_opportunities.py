"""Bounded investigations using the published Market, completed results and lineup.
No trade generation, new prices, remote requests or account writes.
"""

from datetime import datetime, timezone, timedelta
from src.core.intelligence.league_clock import saved_week
from src.core.intelligence.lineup_review import lineup_format
from src.core.market_trends.compatibility import comparison_identity
from services.franchise_value import instant, point, signature
from services.opportunity_evidence import (
    production,
    peer_medians,
    football_context,
    dated_shift,
)
from src.core.player_ownership import PlayerOwnershipIndex
from src.core.projection_intelligence.service import player_availability
from src.core.valuation.calibration import cached_market_facts
from src.core.market_trends import MarketTrendService
from src.core.market_trends.current import current_comparison
from src.core.intelligence_memory import intelligence_checkpoint_store

METHOD = "player-investigations-1"
ACTIONS = (
    "Buy Low",
    "Sell High",
    "Core Asset",
    "Hold",
    "Trade Candidate",
    "Monitor",
    "Insufficient evidence",
)
TREND = MarketTrendService(intelligence_checkpoint_store)


def assess(row, goal, *, best_ball=False):
    """Single primary action. Significance comes from the existing Market trend reader."""
    p = row["production"]
    change = row["shift"]
    fit = row["fit"]
    price = row["price"]
    owned = row["ownership"]["state"] == "OWNED_BY_ME"
    eligible = (
        row["availability"] == "active"
        and not row.get("bye")
        and not row.get("restricted")
    )
    recent, prior = p.get("recent"), p.get("prior")
    metrics = (p.get("usage") or {}).get("metrics", {})
    falling = any(after < before for before, after in metrics.values())
    changed_team = (p.get("usage") or {}).get("changed_team")
    sustained = recent is not None and prior is not None and min(recent, prior) > 0
    peer = row.get("peer")
    established = sustained and peer is not None and recent >= peer
    movement = change.get("direction") if row.get("current") else None
    buy = (
        eligible
        and established
        and recent >= prior
        and movement == "falling"
        and not falling
        and not changed_team
    )
    sell = (
        eligible
        and sustained
        and recent <= prior
        and movement == "rising"
        and not changed_team
        and (falling or recent < prior or (peer is not None and recent < peer))
    )
    row["signal"] = "Buy Low" if buy else "Sell High" if sell else ""

    def choose(action, why, risk, recheck):
        row.update(action=action, why=why, risk=risk, recheck=recheck)
        return row

    if price is None:
        return choose(
            "Insufficient evidence",
            row.get("gap") or "A compatible current Market quote is missing.",
            "There is no verified price to compare.",
            "Check again after a compatible Market update.",
        )
    if not eligible:
        reason = (
            "On bye"
            if row.get("bye")
            else "Reserve or taxi restriction"
            if row.get("restricted")
            else "Active status unconfirmed"
            if row["availability"] in ("unknown", "unavailable")
            else row["availability"].replace("_", " ").title()
        )
        return choose(
            "Monitor",
            reason + ". A price move alone cannot establish a rebound.",
            "Playing time may change.",
            "Confirm availability and a return to regular work.",
        )
    if not row.get("current"):
        return choose(
            "Monitor",
            "The last quote needs a fresh check.",
            "A cached price may no longer be obtainable.",
            "Review the next dated Market update.",
        )
    if owned and fit.get("loss", 0) > 0:
        cost = f"Without this player your best Week {fit['week']} lineup loses {fit['loss']:g} projected points."
        if (
            established
            and not falling
            and not sell
            and not changed_team
            and not fit.get("depth")
            and price > 0
            and goal != "REBUILD"
        ):
            return choose(
                "Core Asset",
                cost + " No further same-position backup remains.",
                "Concentration increases injury risk.",
                "Revisit if another starter emerges or a strong package covers the loss.",
            )
        return choose(
            "Hold",
            cost,
            "Price strength may fade." if sell else "Future production can change.",
            "For a rebuild, compare future capital with this loss."
            if goal == "REBUILD"
            else "Revisit once you can replace these points.",
        )
    if (
        owned
        and fit.get("loss") == 0
        and fit.get("depth", 0) > 0
        and sustained
        and not best_ball
        and price > 0
        and not changed_team
    ):
        risk = "You lose a backup who may be needed for injuries or byes."
        desired = (
            "future picks"
            if goal == "REBUILD"
            else "a starter upgrade"
            if goal == "WIN NOW"
            else "depth at a thinner position"
        )
        if sell or (
            movement == "rising"
            and recent == prior
            and not any(b > a for a, b in metrics.values())
        ):
            return choose(
                "Sell High",
                "Price rose without a higher scoring median. The projected starters lose no points.",
                risk,
                f"Compare offers for {desired}. Keep him if backup options thin out.",
            )
        if buy or established and recent > prior:
            return choose(
                "Hold",
                "Production is holding up against same-position peers.",
                "There is competition for starts.",
                "Revisit after a role change or a return that covers the lost depth.",
            )
        return choose(
            "Trade Candidate",
            f"Your Week {fit['week']} starters can keep the same projected total.",
            risk,
            f"Explore {desired}. Recheck depth before moving him.",
        )
    if (
        buy
        and row["ownership"]["state"] == "OWNED_BY_OTHER"
        and fit.get("gain", 0) > 0
        and goal != "REBUILD"
    ):
        return choose(
            "Buy Low",
            "Price fell while scoring held up against positional peers. Your projected lineup improves.",
            "Sending a starter could erase that gain. The owner may decline.",
            "Confirm usage and evaluate both sides with the full outgoing package.",
        )
    if buy:
        return choose(
            "Monitor",
            "Market price fell while scoring held up.",
            "A cheaper price does not establish a fit.",
            "Check longer-term role and capital cost for a rebuild."
            if goal == "REBUILD"
            else "Verify an upgrade and a reasonable cost before pursuing.",
        )
    if owned and best_ball and fit.get("loss") == 0 and sustained:
        return choose(
            "Hold",
            "This reserve provides scoring options in best ball.",
            "Weekly peaks may still count even with no projected lineup loss.",
            "Review depth across multiple weeks before shopping.",
        )
    if not sustained and not fit and not change:
        return choose(
            "Insufficient evidence",
            "The current price is known. Recent scoring or lineup evidence is incomplete.",
            "A single game cannot establish a trend.",
            "Check for six comparable results and fresh projections.",
        )
    why = (
        "Targets or carries declined. Check whether the role holds up."
        if falling
        else "An NFL team change makes the prior role less certain."
        if changed_team
        else "Scoring improved alongside the price."
        if sustained and recent > prior and movement == "rising"
        else "The price rose, but replacement depth is not verified."
        if owned and sell
        else "There is a projected upgrade to investigate."
        if fit.get("gain")
        else "The available prices and results do not establish a reason to trade."
    )
    return choose(
        "Monitor",
        why,
        "Replacement costs and future usage can change.",
        "Review the next completed games and a comparable price update.",
    )


def quote_details(f, now, comparison=None):
    if f is None or f.value is None:
        why = f.unavailability_reason if f else None
        return dict(
            price=None,
            gap=why or "No compatible Market quote is published.",
            current=False,
            source="",
            date=None,
            basis=None,
        )
    source = " + ".join(sorted(f.evidence_coverage))
    value = point(f.value, source, f.source_times, now)
    times = [instant(t.get("retrieved_at")) for t in f.source_times]
    stamp = max(times).isoformat() if times and all(times) else None
    unknown = any(not c.get("source_updated_at") for c in f.source_times)
    # A recent retrieval is an observed price. It cannot date the provider's last update.
    ready = all(
        p.freshness in ("fresh", "aging")
        or (
            p.freshness == "unknown"
            and c.get("provider") == "FantasyCalc"
            and not c.get("source_updated_at")
            and t
            and now - timedelta(hours=24) <= t <= now
        )
        for p, c, t in zip(f.providers_used, f.source_times, times)
    )
    comparison = comparison or {}
    identity = comparison_identity(comparison)
    return dict(
        price=value,
        gap=None
        if value is not None
        else "The quote date could not be verified within 30 days.",
        current=value is not None and not f.fallback and ready,
        unknown_update=unknown,
        source=source,
        date=stamp,
        basis=signature(
            [
                identity,
                comparison.get("market_context_id"),
                comparison.get("normalization_version"),
            ]
        )
        if identity and set(comparison["providers"]) == set(f.evidence_coverage)
        else None,
        observation=comparison.get("observed_at"),
    )


def board(
    data,
    rid,
    goal,
    service,
    *,
    watch=(),
    player="",
    query="",
    reader=None,
    watched_only=False,
):
    league = data["league"]
    lid = str(league["league_id"])
    players = data.get("players") or {}
    market = data.get("market_data") or {}
    index = PlayerOwnershipIndex(data)
    requested = {player} if player else set(watch) if watched_only else None
    context = football_context(data, rid, service, requested)
    now = datetime.now(timezone.utc)
    members = {
        str(p["id"]): p
        for team in data["teams"]
        for p in team.get("players") or []
        if p.get("id")
    }
    mine = next(t for t in data["teams"] if t["roster_id"] == rid)
    # A bounded independent peer population, unaffected by search or account interests.
    base = sorted(members)[:512]
    ids = dict.fromkeys(base)
    if not watched_only and not player:
        ids.update(
            dict.fromkeys(
                str(p["id"]) for p in (mine.get("players") or [])[:96] if p.get("id")
            )
        )
    for pid in list(watch)[:80] + ([player] if player else []):
        ids[pid] = None
    query = query.casefold().strip()
    free = {}
    if not watched_only and not player:
        providers = market.get("providers") or {}
        tables = (
            (players,)
            if query
            else (providers.get(k) or {} for k in ("FantasyCalc", "DynastyProcess"))
        )
        for table in tables:
            for pid in table:
                meta = players.get(pid)
                if (
                    pid not in ids
                    and isinstance(meta, dict)
                    and (
                        not query
                        or query in str(meta.get("full_name") or "").casefold()
                    )
                ):
                    free[pid] = None
                    if len(free) > 96:
                        break
            if len(free) > 96:
                break
        ids.update(dict.fromkeys(list(free)[:96]))
    quoted = [player] if player else list(watch)[:80] if watched_only else ids
    facts = cached_market_facts(market, quoted) if quoted else {}
    comparisons = {
        "player:" + pid: current_comparison(data, "player:" + pid, fact.value)
        for pid, fact in facts.items()
        if pid in ids and fact.value is not None
    }
    samples = production(data, ids)
    by_id = {}
    for pid in ids:
        meta = players.get(pid) or {}
        p = members.get(pid) or {}
        owner = index.resolve(pid, rid)
        fact = facts.get(pid)
        details = quote_details(fact, now, comparisons.get("player:" + pid))
        pos = p.get("position") or meta.get("position")
        by_id[pid] = dict(
            pid=pid,
            name=meta.get("full_name") or p.get("name") or "Player identity pending",
            position=pos,
            team=meta.get("team") or p.get("team"),
            age=meta.get("age") or p.get("age"),
            ownership=owner,
            restricted=str(p.get("roster_slot")).upper() in ("IR", "TAXI", "RESERVE")
            or p.get("lineup_eligible") is False,
            bye=pid in context["byes"],
            availability=player_availability({**meta, **p}, None),
            production=samples.get(pid, {}),
            fit=context["fit"].get(pid, {}),
            projection=context["projections"].get(pid),
            shift={},
            **details,
        )
    peer_medians(list(by_id.values()), set(base))
    rows = list(by_id.values())
    wanted = [
        r
        for r in rows
        if (not watched_only or r["pid"] in watch)
        and (not player or player == r["pid"])
        and (not query or query in r["name"].casefold())
    ]
    priced = [r for r in wanted if r["price"] is not None or player]
    for i in range(0, len(priced), 200):
        batch = priced[i : i + 200]
        assets = [
            dict(asset_id="player:" + r["pid"], values=dict(market_value=r["price"]))
            for r in batch
        ]
        selected = {a["asset_id"]: comparisons.get(a["asset_id"], {}) for a in assets}
        summaries = (reader or TREND).summaries(
            assets,
            league_id=lid,
            as_of=None,
            generation=str(market.get("generation") or ""),
            current_comparisons=selected,
            include_comparison_values=bool(player),
        )
        for r in batch:
            aid = "player:" + r["pid"]
            trend = summaries.get(aid) or {}
            if player:
                r["market_comparison"] = trend
            r["shift"] = dated_shift(r["price"], trend, r["pid"], comparisons.get(aid, {}))
            if r["shift"]:
                r["shift"]["direction"] = trend.get("direction")
    stale = saved_week(data)
    automatic = lineup_format(league) == "automatic"
    for row in wanted:
        assess(row, goal, best_ball=automatic)
        if stale:
            row.update(action="Monitor", why=f"Roster fit is based on saved Week {stale.viewed}.",
                       recheck="Update your league to review current roster fit.")
    return wanted, dict(
        context,
        saved_week=stale.viewed if stale else None,
        slots=league.get("roster_positions") or [],
        season=str(league.get("season")),
        scoring=signature(
            data.get("scoring_settings") or league.get("scoring_settings")
        ),
        name=mine.get("team_name") or "My team",
        league=lid,
        goal=goal,
        rid=rid,
        limited=len(members) > len(base) or len(free) > 96,
    )
