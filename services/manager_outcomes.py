"""Franchise outcomes over the active league's prepared Sleeper records only."""

from collections import Counter, defaultdict
from statistics import pstdev

from services import franchise_value as value, value_archive, value_movement
from services.season_review import weekly_members, label
from services.planning_activity import patterns, _consideration
from src.core.history_context.assets import draft_pick


def market_pair(data, store=None):
    """Admit at most the last two real checkpoints. No synthetic historical baseline."""
    import sqlite3

    league = data.get("league") or {}
    clock = data.get("value_observed_at")
    if not clock or not league.get("season") or not league.get("league_id"):
        return ()
    try:
        heads = value_archive.history(
            league["league_id"], league["season"], store, limit=2
        )
        if (
            not heads
            or not all(h and h.get("teams") for h in heads)
            or heads[-1].get("at") != clock
            or heads[-1].get("generation")
            != (data.get("market_data") or {}).get("generation")
        ):
            return ()
        rows = [value_archive.detail(head, store) for head in heads]
        if not all(
            r
            and r.get("clock_revision") == 2
            and str(r.get("league")) == str(league["league_id"])
            and str(r.get("season")) == str(league["season"])
            and r.get("at") == head.get("at")
            for r, head in zip(rows, heads)
        ):
            return ()
        return tuple(rows)
    except (ValueError, KeyError, TypeError, OSError, sqlite3.Error):
        return ()


def wealth(data, team, pair):
    rid = str(team["roster_id"])
    players = team.get("players") or []
    ages = [
        p["age"]
        for p in players
        if isinstance(p, dict)
        and type(p.get("age")) in (int, float)
        and 16 <= p["age"] <= 55
    ]
    result = dict(ages=sorted(ages), size=len(players))
    if not pair or not team.get("owner_id"):
        return result
    last = pair[-1]
    roster = last["teams"].get(rid)
    if not roster or roster["owner"] != value.signature(team["owner_id"]):
        return result
    result.update(
        at=last["at"],
        total=value.measure(last, rid),
        picks=value.measure(last, rid, "Picks"),
        standing=value.cohort(last).get(rid),
        assets=roster["assets"],
        coverage=roster["groups"]["Total"],
    )
    prices = sorted(
        (
            r["value"]
            for k, r in roster["assets"].items()
            if k.startswith("player:") and r["value"] is not None
        ),
        reverse=True,
    )
    if result["total"] and prices:
        result["top"] = 100 * sum(prices[:3]) / result["total"]
    if (
        len(pair) == 2
        and pair[0]["teams"].get(rid, {}).get("owner") == roster["owner"]
        and value.comparable(*pair, rid)
    ):
        first = pair[0]
        start, end = map(value.instant, (first["at"], last["at"]))
        ledger, uncertain = value_movement.recorded_moves(data, rid, start, end)
        result.update(
            prior=first["at"],
            movement=value_movement.reconcile(first, last, rid, ledger, uncertain),
        )
        if (
            result["standing"]
            and value.cohort(first)
            and all(value.comparable(*pair, r) for r in last["teams"])
            and first["teams"].keys() == last["teams"].keys()
        ):
            result["previous_standing"] = value.cohort(first)[rid]
        if value.comparable(*pair, rid, "Picks"):
            result["draft_delta"] = result["picks"] - value.measure(first, rid, "Picks")
    return result


def weekly_pools(data, report):
    """Index each observed player once per team/week. Ignore conflicting memberships."""
    pools = defaultdict(dict)
    playoffs = set(dict(report.get("postseason", ())))
    for week in {line["week"] for line in report["weeks"]} | playoffs:
        bucket = data["season_matchups"]["weeks"].get(str(week)) or {}
        rows = (
            bucket.get(
                "rows" if bucket.get("availability") == "available" else "retained_rows"
            )
            or []
        )
        if not 0 < len(rows) <= 32:
            continue
        counts = Counter(r.get("roster_id") for r in rows)
        for row in rows:
            owner = row.get("roster_id")
            if counts[owner] != 1 or type(owner) is not int:
                continue
            listing = weekly_members(row, rows)
            if listing:
                pools[str(owner)][week] = {
                    pid: (points, started)
                    for role, started in (("starters", True), ("reserves", False))
                    for pid, points in listing[role]
                    if pid and pid not in listing["conflicts"]
                }
    return pools, playoffs


def coaching_summary(report, pool):
    rows = [r for r in report["weekly"] if r["submitted"] is not None]
    submitted = [r["submitted"] for r in rows]
    zeros = sum(
        points == 0 and starter
        for roster in pool.values()
        for points, starter in roster.values()
    )
    return dict(
        covered=len(rows),
        expected=len(report["expected_weeks"]),
        points=sum(submitted) if rows else None,
        deviation=pstdev(submitted) if len(rows) > 1 else None,
        slots=report["slots"],
        zeros=zeros,
        high=max(rows, key=lambda r: r["submitted"], default=None),
        low=min(rows, key=lambda r: r["submitted"], default=None),
    )


def receipt(data, team, move):
    pick = move.get("selection")
    if not pick:
        return None
    league = data["league"]
    drafts = [
        d
        for d in data.get("drafts") or ()
        if str(d.get("draft_id")) == move["draft"]
        and str(d.get("season")) == str(league["season"])
        and str(d.get("league_id")) == str(league["league_id"])
    ]
    if len(drafts) != 1 or type(pick.get("pick_no")) is not int or pick["pick_no"] <= 0:
        return None
    choice = draft_pick(
        pick, drafts[0], str(league["league_id"]), int(league["season"])
    )
    original = choice.get("original_roster_id")
    names = [
        t.get("team_name")
        for t in data["teams"]
        if original and t["roster_id"] == original
    ]
    return dict(
        original=names[0] if len(names) == 1 else None,
        number=choice["pick_no"],
        credited=bool(
            team.get("owner_id")
            and move.get("actor") == str(team["owner_id"])
            and not team.get("co_owners")
        ),
    )


def movement_study(data, team, sample, activity, report, portfolio):
    rid = str(team["roster_id"])
    pools, playoffs = weekly_pools(data, report)
    regular = {w: line for w, line in pools[rid].items() if w not in playoffs}
    result = dict(coaching=coaching_summary(report, regular), decisions=[], releases=[])
    result["coaching"]["empty"] = sum(
        str(pid) == "0"
        for _, row in report.get("observations", {}).values()
        for pid in (row.get("starters") or [])[:32]
    )
    deadline = (data["league"].get("settings") or {}).get("trade_deadline")
    if type(deadline) is int and 1 <= deadline <= 18:
        result["deadline"] = deadline
        result["at_deadline"] = sum(
            e["kind"] == "trade" and rid in e["ids"] and e["week"] == deadline
            for e in activity or ()
        )
    if activity is None or sample.get("moves") is None:
        return result
    result["patterns"] = patterns(data, activity, team["roster_id"])
    index = {event["tid"]: event for event in activity}
    transitions = defaultdict(list)
    joins = defaultdict(list)
    for event in activity:
        for field in ("adds", "drops"):
            entries = event["raw"].get(field) or {}
            if isinstance(entries, dict):
                for pid, owner in entries.items():
                    transitions[str(pid), str(owner)].append(event)
                    if field == "adds":
                        joins[str(pid)].append((event, str(owner)))

    def after(pid, owner, start):
        events = transitions[pid, owner]
        if (
            start is None
            or any(e["week"] is None for e in events)
            or sum(e["week"] == start for e in events) > 1
        ):
            return {}
        end = min([e["week"] for e in events if e["week"] > start], default=19)
        return {
            w: r[pid]
            for w, r in pools[owner].items()
            if start < w < end and pid in r and r[pid][0] is not None
        }

    def observed(values):
        starts = [v for v, started in values if started]
        return (
            dict(
                points=sum(v for v, _ in values),
                starts=len(starts),
                lineup=sum(starts),
                weeks=len(values),
            )
            if values
            else None
        )

    for move in sample["moves"] or ():
        event = index.get(move.get("source"))
        details = dict(
            move=move, selection=receipt(data, team, move), sent=[], additions=[]
        )
        if event and move["kind"] == "trade" and event["complete"]:
            for kind, pid, source, dest, _ in event["legs"]:
                if kind == "player" and source == rid and dest != rid:
                    received = after(str(pid), dest, event["week"])
                    measured = observed(
                        [v for w, v in received.items() if w not in playoffs]
                    )
                    if measured:
                        details["sent"].append((label(data, pid), measured))
        for player in move["players"]:
            pid = player["id"]
            departures = [
                e
                for e in transitions[pid, rid]
                if e["week"]
                and e["week"] == player["exit"]
                and str((e["raw"].get("drops") or {}).get(pid)) == rid
            ]
            later = None
            if len(departures) == 1 and departures[0]["kind"] == "trade":
                later = _consideration(data, departures[0], rid, True)
            held = portfolio.get("assets", {}).get("player:" + pid)
            seen = after(pid, rid, move["week"])
            post = observed([v for w, v in seen.items() if w in playoffs])
            details["additions"].append(
                dict(
                    player=player,
                    later=later,
                    post=post,
                    held=held
                    if not player["exit"]
                    and move["week"] is not None
                    and not any(
                        not e["week"] or e["week"] > move["week"]
                        for e in transitions[pid, rid]
                    )
                    else None,
                )
            )
        result["decisions"].append(details)
    for event in activity:
        if event["kind"] == "trade" or not event["week"]:
            continue
        drops = event["raw"].get("drops") or {}
        if not isinstance(drops, dict):
            continue
        for pid, owner in drops.items():
            if str(owner) != rid:
                continue
            claims = [
                (e, other)
                for e, other in joins[str(pid)]
                if e["week"] and e["week"] > event["week"]
            ]
            if not claims:
                continue
            claim, dest = min(claims, key=lambda x: x[0]["week"])
            if dest == rid or sum(e["week"] == claim["week"] for e, _ in claims) != 1:
                continue
            later = observed(
                [
                    v
                    for w, v in after(pid, dest, claim["week"]).items()
                    if w not in playoffs
                ]
            )
            if later and later["starts"] and len(result["releases"]) < 3:
                result["releases"].append((label(data, pid), later))
        if len(result["releases"]) >= 3:
            break
    return result
