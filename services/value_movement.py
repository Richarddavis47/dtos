"""Endpoint attribution. A trade package is a transfer, not a gain."""

from collections import defaultdict
import re
from types import SimpleNamespace
from services.franchise_value import (
    compatible,
    comparable,
    instant,
    measure,
    percentage,
    unchanged_basis,
)
from services.planning_activity import events
from src.core.history_context.assets import draft_pick, future_pick_id


def key_for(kind, asset):
    if kind == "player":
        return "player:" + str(asset)
    match = re.fullmatch(r"PICK-(\d+)-R(\d+)-ORIG(\d+)", asset or "")
    return "pick:" + ":".join(match.groups()) if match else None


def recorded_moves(data, rid, start, end):
    """Dated completed packages only. Unknown times cannot establish an ownership interval."""
    ledger = []
    uncertain = set()
    activity = events(data)
    for event in activity or ():
        raw = event["raw"]
        moves = []
        if event["kind"] == "trade":
            for kind, aid, sender, receiver, _ in event["legs"]:
                key = key_for(kind, aid)
                if key and rid in (sender, receiver):
                    moves.append((key, 1 if rid == receiver else -1))
        else:
            for field, sign in [("adds", 1), ("drops", -1)]:
                entries = raw.get(field)
                if isinstance(entries, dict):
                    moves.extend(
                        ("player:" + str(pid), sign)
                        for pid, owner in entries.items()
                        if str(owner) == rid
                    )
        if not moves:
            continue
        at = instant(event["date"])
        if at is None:
            uncertain.update(k for k, _ in moves)
        elif start < at <= end:
            ledger.append(
                dict(
                    kind=event["kind"],
                    at=at.isoformat(),
                    tid=event["tid"],
                    moves=moves,
                    complete=event["complete"]
                    and len(event["ids"]) == 2
                    and all(k != "faab" for k, *_ in event["legs"]),
                )
            )
    lid = str(data["league"]["league_id"])
    for d in (data.get("drafts") or [])[:32]:
        if (
            str(d.get("league_id")) != lid
            or (d.get("settings") or {}).get("player_type") != 1
            or not str(d.get("season")).isdigit()
        ):
            continue
        for row in (data.get("draft_picks") or [])[:1024]:
            if (
                not row.get("player_id")
                or str(row.get("roster_id")) != rid
                or not d.get("draft_id")
                or str(d["draft_id"]) != str(row.get("draft_id"))
            ):
                continue
            choice = draft_pick(row, d, lid, int(d["season"]))
            key = key_for(
                "pick", future_pick_id(choice, int(d["season"]), selection=True)
            )
            at = instant(choice.get("selected_at"))
            if key and at and start < at <= end:
                ledger.append(
                    dict(
                        kind="draft",
                        at=at.isoformat(),
                        tid=None,
                        moves=[(key, -1), ("player:" + str(row["player_id"]), 1)],
                        complete=True,
                    )
                )
    return sorted(ledger, key=lambda e: e["at"]), uncertain


def trade_quotes(event, lid, store=None):
    """Use the same admission, conflict handling and package identity as Trade Trees."""
    from src.core.historical_intelligence.market_comparison import (
        trade_observation_admission,
        observation_clocks,
        comparison_reason,
    )
    from src.core.intelligence_memory.market_memory import market_context_id

    if not store:
        from src.core.intelligence_memory import intelligence_checkpoint_store as store
    boundary = event["at"]
    quotes = {}
    package = []
    for key, direction in event["moves"][:12]:
        contexts = tuple(
            market_context_id(asset_type=k, scoring_profile_id=None)
            for k in (
                ("pick", "future_pick") if key.startswith("pick:") else ("player",)
            )
        )

        def admission(row):
            return trade_observation_admission(
                row, asset_id=key, league_ids=(lid,), boundary=boundary
            )[0]

        row = store.observation_at_or_before(
            asset_id=key,
            market_context_id=contexts[0] if len(contexts) == 1 else contexts,
            event_at=boundary,
            eligible=lambda r: bool(admission(r)),
            reject_conflicts=True,
        )
        clocks = observation_clocks(row, boundary) if row else None
        if not clocks or not admission(row) or row.canonical_value is None:
            continue
        source = " + ".join(sorted({q.provider for q in row.provider_evidence}))
        identity = admission(row)
        quotes[key] = dict(
            value=row.canonical_value,
            date=clocks["quote_observed_at"],
            source=source,
            exact=all(
                instant(clocks[k]) == instant(boundary)
                for k in ("oldest_quote_at", "source_knowledge_at")
            ),
            version=row.normalization_version,
        )
        package.append(
            SimpleNamespace(
                market_value=row.canonical_value,
                market_provider=source,
                market_context_id=str(identity),
                market_normalization_version=row.normalization_version,
                market_value_concept="canonical_market",
                market_comparison_identity=identity,
                market_observed_at=clocks["quote_observed_at"],
            )
        )
    result = dict(quotes=quotes)
    if (
        event["complete"]
        and len(quotes) == len(event["moves"])
        and not comparison_reason(package, boundary=boundary)
        and all(q["exact"] for q in quotes.values())
    ):
        for sign, label in [(1, "received"), (-1, "sent")]:
            result[label] = sum(
                quotes[k]["value"] for k, v in event["moves"] if v == sign
            )
    return result


def reconcile(a, b, rid, ledger=(), uncertain=()):
    rid = str(rid)
    if not compatible(a, b) or rid not in a["teams"] or rid not in b["teams"]:
        return None
    left, right = [r["teams"][rid]["assets"] for r in (a, b)]
    history = defaultdict(list)
    for event in ledger:
        for key, sign in event["moves"]:
            history[key].append((event, sign))
    components = defaultdict(int)
    movers = []
    excluded = []
    turnover = []
    complete = comparable(a, b, rid)
    for key in sorted(left.keys() | right.keys() | history.keys()):
        old, new = left.get(key), right.get(key)
        changes = history[key]
        if not old and not new:
            turnover.append(key)
            continue
        if old and new:
            if (
                old["value"] is None
                or new["value"] is None
                or not unchanged_basis(old, new)
            ):
                excluded.append(key)
                continue
            delta = new["value"] - old["value"]
            tier = bool(
                old.get("band") and new.get("band") and old["band"] != new["band"]
            )
            if changes or key in uncertain:
                components["Reacquired or uncertain ownership"] += delta
                turnover.append(key)
                continue
            if delta or tier:
                movers.append(
                    dict(
                        key=key,
                        delta=delta,
                        percent=percentage(new["value"], old["value"]),
                        tier=tier,
                    )
                )
            components[
                "Picks with tier or slot changes" if tier else "Held at both dates"
            ] += delta
        else:
            if not complete:
                continue
            sign = 1 if new else -1
            value = (new or old)["value"]
            if len(changes) == 1 and changes[0][1] == sign and key not in uncertain:
                kind = changes[0][0]["kind"]
                bucket = {
                    "trade": "Trades",
                    "draft": "Draft conversions",
                    "waiver": "Waivers",
                    "free_agent": "Free agents",
                }.get(kind, "Other recorded moves")
            else:
                bucket = "Unexplained ownership changes"
            components[bucket + (" · in" if new else " · out")] += sign * value
    total = measure(b, rid) - measure(a, rid) if complete else None
    # Endpoint attribution: a new holding contributes its closing value once.
    # Only comparable holdings with no recorded transfer contribute price moves.
    stars = [m for m in movers if m["key"].startswith("player:")]
    held_players = sum(m["delta"] for m in stars)
    held_picks = sum(m["delta"] for m in movers) - held_players
    activity = sum(v for k,v in components.items() if k.endswith((" · in", " · out")))
    uncertain_change = components.get("Reacquired or uncertain ownership", 0)
    return dict(
        held_players=held_players, held_picks=held_picks,
        ownership=activity if complete else None, uncertain=uncertain_change,
        total=total,
        components=dict(components),
        residual=total - sum(components.values()) if complete else None,
        turnover=turnover,
        movers=movers,
        excluded=excluded,
        common=sum(
            k in right and k not in excluded and not history[k] and k not in uncertain
            for k in left
        ),
    )


def earlier_roster(data, rid, week, store=None):
    """An explicit, read-only historical lookup. No providers or current roster joins."""
    from services.weekly_lineups import binding, digest
    from datetime import timedelta
    from src.core.valuation.config import NORMALIZATION_VERSION

    archive = (data.get("season_matchups") or {}).get("lineup_evidence") or {}
    record = archive.get(str(week)) or {}
    context = record.get("context")
    if not context or context != binding(data, week):
        return None
    entries = record.get("records", {}).get(str(rid))
    if not entries:
        return None
    check, row = entries[0]
    if (
        check != digest(context, str(rid), row)
        or not instant(row["observed"])
        or len(row["people"]) > 64
    ):
        return None
    saved = {}
    for key in row["people"]:
        aid = "player:" + key
        response = trade_quotes(
            dict(at=row["observed"], moves=[(aid, 1)], complete=False),
            context["league"],
            store,
        )
        q = response["quotes"].get(aid)
        if (
            q
            and q["version"] == NORMALIZATION_VERSION
            and instant(row["observed"]) - instant(q["date"]) <= timedelta(days=30)
        ):
            saved[aid] = q
    return dict(at=row["observed"], count=len(row["people"]), quotes=saved)
