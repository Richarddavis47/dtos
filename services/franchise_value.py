"""Neutral dynasty portfolios over published Sleeper ownership and canonical quotes."""

from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from statistics import mean, median
from hashlib import sha256
import json

from services.pick_watchlist import pick_key
from src.core.data_platform.pick_quotes import canonical_pick_market, pick_price_text
from src.core.intelligence.pick_context import assess_pick_range
from src.core.valuation.calibration import cached_market_facts
from src.core.valuation.config import NORMALIZATION_VERSION
from src.core.valuation.consensus import MARKET_SELECTION_VERSION
from src.core.valuation.source_time import market_times


def signature(value):
    return sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()[:24]


def instant(value):
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc) if dt.tzinfo else None
    except (ValueError, OverflowError):
        return None


def percentage(new, old):
    if old is not None and old > 0 and new is not None:
        return 100 * (new - old) / old


def pick_id(key):
    return "pick:" + ":".join(map(str, key))


def point(value, source, clocks, end):
    if value is None:
        return None
    if not source or not clocks:
        return None
    for clock in clocks:
        retrieved = instant(clock.get("retrieved_at"))
        effective = (
            instant(clock.get("source_updated_at"))
            if clock.get("source_updated_at")
            else retrieved
        )
        # DynastyProcess supplies a UTC calendar day. Test the oldest possible
        # instant for freshness, never promote the day to a timed observation.
        day = clock.get("source_updated_at")
        if (
            effective is None
            and clock.get("provider") == "DynastyProcess"
            and isinstance(day, str)
            and len(day) == 10
        ):
            earliest = instant(day + "T00:00:00+00:00")
            if (
                earliest
                and earliest.date().isoformat() == day
                and retrieved
                and earliest <= retrieved
            ):
                effective = earliest
        if (
            not retrieved
            or not effective
            or effective > retrieved
            or not end - timedelta(days=30)
            <= min(retrieved, effective)
            <= max(retrieved, effective)
            <= end
        ):
            return None
    return value


def asset(key, name, group, slot, value, source, clocks, end, **extra):
    return dict(
        id=key,
        name=name,
        group=group,
        role=slot,
        value=point(value, source, clocks, end),
        source=source,
        clocks=[[c.get("retrieved_at"), c.get("source_updated_at")] for c in clocks],
        **extra,
    )


def snapshot(data, at):
    """An observation is made at publication, never at a backdated week or quote date."""
    league = data["league"]
    lid = str(league["league_id"])
    year = int(league["season"])
    settings = league.get("settings") or {}
    rows = data.get("teams") or []
    end = instant(at)
    if not end or not 1 <= len(rows) <= 32 or len(data.get("pick_ledger") or []) > 2048:
        raise ValueError("Unsupported snapshot")
    teams = {}
    ids = Counter()
    for t in rows:
        rid = str(t["roster_id"])
        if not rid.isdecimal() or rid in teams or len(t.get("players") or []) > 96:
            raise ValueError("Ambiguous roster")
        teams[rid] = dict(
            name=t.get("team_name") or "Unnamed franchise",
            owner=signature(t["owner_id"]) if t.get("owner_id") else None,
            roster=isinstance(t.get("players"), list)
            and t.get("value_membership_verified", True),
            assets={},
        )
        ids.update(str(p.get("id") or "") for p in t.get("players") or [])
    market = data.get("market_data") or {}
    facts = cached_market_facts(market, ids)
    for t in rows:
        team = teams[str(t["roster_id"])]
        for p in t.get("players") or []:
            pid = str(p.get("id") or "")
            if not pid or ids[pid] != 1:
                team["roster"] = False
                continue
            f = facts.get(pid)
            key = "player:" + pid
            name = p.get("name") or (data.get("players", {}).get(pid) or {}).get(
                "full_name"
            )
            team["assets"][key] = asset(
                key,
                name if name and name != pid else "Player name unconfirmed",
                p.get("position") or "Position pending",
                p.get("roster_slot") or "Role pending",
                f.value if f else None,
                " + ".join(sorted(f.evidence_coverage)) if f else "",
                f.source_times if f else [],
                end,
            )
    ledger = data.get("pick_ledger")
    rounds = settings.get("draft_rounds")
    expected = settings.get("num_teams") or league.get("total_rosters")
    full = expected == len(teams) and len(teams) > 1
    valid = (
        full and isinstance(ledger, list) and type(rounds) is int and 0 <= rounds <= 32
    )
    seen = Counter(pick_key(p) for p in ledger or [])
    for p in ledger or []:
        key = pick_key(p)
        rid = str(p.get("current_owner_id"))
        if (
            not key
            or seen[key] != 1
            or key[0] < year
            or rid not in teams
            or str(key[2]) not in teams
            or p.get("league_id") not in (None, lid)
        ):
            valid = False
            continue
        assessed = assess_pick_range(p, league_id=lid)
        quote = canonical_pick_market(assessed, market, now=end)
        raw = quote.get("quote") or {}
        name = f"{key[0]} round {key[1]} · {teams[str(key[2])]['name']} (#{key[2]})"
        label = assessed.get("pick_tier_label") or "Estimate pending"

        teams[rid]["assets"][pick_id(key)] = asset(
            pick_id(key),
            name,
            "Picks",
            "Draft capital",
            quote.get("normalized_market_price"),
            raw.get("provider"),
            [market_times(raw)] if raw else [],
            end,
            tier=label,
            band=assessed.get("exact_slot")
            if assessed.get("exact_slot_established")
            else assessed.get("projected_range"),
            basis=pick_price_text(quote),
            reference=raw.get("market_format"),
        )
    if valid:
        valid = all(
            (season, r, int(rid)) in seen
            for season in range(year + 1, year + 4)
            for r in range(1, rounds + 1)
            for rid in teams
        )
    for team in teams.values():
        team["picks"] = valid
        team["groups"] = totals(team)
    week = settings.get("last_scored_leg")
    phase = league.get("status")
    basis = signature(
        [
            NORMALIZATION_VERSION,
            MARKET_SELECTION_VERSION,
            "0-1000",
            league.get("scoring_settings"),
            league.get("roster_positions"),
            settings.get("best_ball"),
        ]
    )
    # Separate provider/method changes from investment movement. New prices
    # can fill a gap but cannot establish a trend across a change of scale.
    methods = sorted(
        {
            (a["source"], a.get("reference") or "canonical players")
            for t in teams.values()
            for a in t["assets"].values()
            if a["value"] is not None
        }
    )
    return dict(
        clock_revision=2,
        league=lid,
        season=year,
        at=end.isoformat(),
        week=week,
        phase=phase,
        teams=teams,
        full=full,
        basis=signature([basis, methods]),
        checkpoint=signature(
            [
                [d.get("draft_id"), d.get("status"), d.get("last_picked")]
                for d in data.get("drafts") or []
            ]
        ),
        previous=str(league.get("previous_league_id") or ""),
        generation=market.get("generation"),
    )


def groups(a):
    yield "Total"
    yield a["group"]
    if a["id"].startswith("pick:"):
        _, year, r, _ = a["id"].split(":")
        yield year + " picks"
        yield "Round " + r
    else:
        yield "Players"
        yield "Role · " + a["role"]


def totals(team):
    buckets = defaultdict(list)
    for key in ("Total", "Players", "Picks"):
        buckets[key] = []
    for a in team["assets"].values():
        for key in groups(a):
            buckets[key].append(a["value"])
    out = {}
    for key, values in buckets.items():
        supported = [v for v in values if v is not None]
        verified = (
            team["picks"] and team["roster"]
            if key == "Total"
            else team["picks"]
            if key == "Picks" or key.endswith(" picks") or key.startswith("Round ")
            else team["roster"]
        )
        if (
            key not in ("Total", "Players", "Picks")
            and any(
                a["group"] in ("—", "Position pending") for a in team["assets"].values()
            )
            and not key.startswith(("Role ·", "Round "))
            and not key.endswith(" picks")
        ):
            verified = False
        out[key] = [
            sum(supported),
            len(supported),
            len(values),
            bool(verified and len(supported) == len(values)),
        ]
    return out


def measure(s, rid, key="Total"):
    t = s["teams"].get(str(rid)) if s else None
    if not t:
        return None
    group = t["groups"].get(key)
    if group is None:
        if key.startswith("Round ") or key.endswith(" picks"):
            return 0 if t["picks"] else None
        if key.startswith("Role ·"):
            return 0 if t["roster"] else None
        return (
            0
            if t["roster"]
            and not set(t["groups"]).intersection(("—", "Position pending"))
            else None
        )
    return group[0] if group[3] else None


def cohort(s, key="Total"):
    if not s or not s["full"]:
        return {}
    values = {rid: measure(s, rid, key) for rid in s["teams"]}
    if None in values.values():
        return {}
    ordered = sorted(values.values(), reverse=True)
    return {
        rid: dict(
            value=v,
            rank=ordered.index(v) + 1,
            share=100 * v / sum(ordered) if sum(ordered) > 0 else None,
            average=mean(ordered),
            median=median(ordered),
            leader=ordered[0],
            next=min((other - v for other in ordered if other > v), default=None),
        )
        for rid, v in values.items()
    }


def compatible(a, b):
    return bool(
        a
        and b
        and a["league"] == b["league"]
        and a["basis"] == b["basis"]
        and a["season"] == b["season"]
        and instant(a["at"]) < instant(b["at"])
    )


def comparable(a, b, rid, key="Total"):
    return (
        compatible(a, b)
        and measure(a, rid, key) is not None
        and measure(b, rid, key) is not None
        and matching_quotes(a, b, str(rid), key)
    )


def matching_quotes(a, b, rid, group="Total"):
    # Equal league-level source sets can hide a switch on a single asset.
    # Compact chart headers carry the common methodology only. Inspect
    # individual quotes when both full endpoint records have been loaded.
    if any("assets" not in s["teams"][rid] for s in (a, b)):
        return True
    left, right = [s["teams"][rid]["assets"] for s in (a, b)]
    return all(unchanged_basis(left[k], right[k]) for k in left.keys() & right.keys()
               if group == "Total" or group in groups(left[k]) or group in groups(right[k]))


def unchanged_basis(left, right):
    return (left["source"], left.get("reference")) == (
        right["source"],
        right.get("reference"),
    )


def signature_of_prices(s):
    return signature(
        [
            s["basis"],
            s["phase"],
            s["checkpoint"],
            s["week"],
            [
                (
                    rid,
                    t["owner"],
                    t["name"],
                    t["roster"],
                    t["picks"],
                    [
                        (
                            key,
                            a["value"],
                            a["source"],
                            a["group"],
                            a["role"],
                            a.get("tier"),
                            a["clocks"],
                            a.get("basis"),
                        )
                        for key, a in sorted(t["assets"].items())
                    ],
                )
                for rid, t in sorted(s["teams"].items())
            ],
        ]
    )


def comparison_bounds(s, rid, key="Total"):
    """Competition rank among complete teams and conservative whole-league bounds."""
    rid = str(rid)
    if not s.get("full") or rid not in s["teams"]:
        return {}
    ranges, exact = {}, {}
    for identity, team in s["teams"].items():
        value = measure(s, identity, key)
        if value is not None:
            ranges[identity] = (value, value)
            exact[identity] = value
            continue
        # Only count missing quotes when all applicable identities are settled.
        assets = team.get("assets")
        if assets is None or not team["roster"] or not team["picks"]:
            return {}
        if key not in {"Total", "Players", "Picks"} and any(
            a["group"] in {"—", "Position pending"} for a in assets.values()
        ):
            return {}
        if key not in team["groups"]:
            return {}
        subtotal, priced, size, _ = team["groups"][key]
        if priced >= size:
            return {}
        ranges[identity] = (subtotal, subtotal + 1000 * (size - priced))
    low, high = ranges[rid]
    others = [span for i, span in ranges.items() if i != rid]
    above = sum(a > high for a, b in others)
    below = sum(b < low for a, b in others)
    tied = sum(a == b == low == high for a, b in others)
    return dict(
        count=len(exact),
        rank=1 + sum(v > low for v in exact.values()) if rid in exact else None,
        best=1 + above,
        worst=1 + sum(b > low for a, b in others),
        above=above,
        below=below,
        tied=tied,
        uncertain=len(others) - above - below - tied,
    )
