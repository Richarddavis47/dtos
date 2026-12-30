"""Compact current-season observations. A transaction is the unit of consideration."""

from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from itertools import islice
from statistics import median
from src.core.gm_behavioral_intelligence.activity import summarize_activity
from src.core.gm_behavioral_intelligence.diagnostics import _clock, _movement_evidence
from services.season_review import label

LIMIT = 2000


def events(data):
    league = data["league"]
    lid = str(league["league_id"])
    season = str(league["season"])
    buckets = dict(data.get("season_transactions") or {})
    seen = {}
    conflicts = set()
    periods = defaultdict(set)
    batch = []
    for period, rows in [
        *buckets.items(),
        (data.get("week"), data.get("transactions")),
    ]:
        if (
            not str(period).isdigit()
            or not 0 <= int(period) <= 18
            or not isinstance(rows, list)
        ):
            continue
        for row in islice(rows, LIMIT + 1):
            if len(batch) >= LIMIT:
                return None
            if (
                not isinstance(row, dict)
                or str(row.get("league_id") or lid) != lid
                or str(row.get("season", season)) != season
            ):
                continue
            tid = str(row.get("transaction_id"))
            if tid in seen and any(seen[tid].get(key) != row.get(key) for key in
                                   ("adds","drops","settings","status","draft_picks","creator","type","leg")):
                conflicts.add(tid)
            batch.append((season, lid, row))
            periods[tid].add(int(period))
            seen[tid] = row
    accepted = set()
    summarize_activity(
        batch, data["teams"], on_completed=lambda _, tid: accepted.add(tid)
    )
    now = datetime.now(timezone.utc)
    result = []
    for tid in sorted(accepted - conflicts):
        row = seen[tid]
        ids, legs, complete, _ = _movement_evidence(row)
        when = _clock(row, now)
        if row.get("leg") is not None and str(row["leg"]) not in {str(w) for w in periods[tid]}:
            periods[tid].clear()
        result.append(
            dict(
                tid=tid,
                kind=row["type"].lower(),
                week=next(iter(periods[tid])) if len(periods[tid]) == 1 else None,
                date=when,
                raw=row,
                ids=ids,
                legs=legs,
                complete=complete,
            )
        )
    return sorted(result, key=lambda event: event["date"] or "", reverse=True)


def patterns(data, activity, rid):
    selected = [
        e for e in activity or () if e["kind"] == "trade" and str(rid) in e["ids"]
    ]
    if not selected:
        return {}
    from src.ui.customer_experience import eastern_day
    dates = [eastern_day(e["date"]) for e in selected if e["date"]]
    firsts = Counter()
    dated = [event for event in selected if event["date"] and event["complete"]]
    recent_sample = dated[:5]
    partners = Counter(
        other for event in selected for other in event["ids"] if other != str(rid)
    )
    by_direction = {"in": Counter(), "out": Counter()}
    recent_firsts = sum(
        kind == "pick" and "-R1-" in asset and receiver == str(rid)
        for event in recent_sample
        for kind, asset, _, receiver, _ in event["legs"]
    )
    ages = Counter()
    sizes = []
    recent = 0
    last = (data["league"].get("settings") or {}).get("last_scored_leg")
    for event in selected:
        if type(last) is int and event["week"] and last - 3 <= event["week"] <= last:
            recent += 1
        if event["complete"]:
            sizes.append(
                sum(
                    str(rid) in (a, b) and kind != "faab"
                    for kind, _, a, b, _ in event["legs"]
                )
            )
        for kind, asset, sender, receiver, _ in event["legs"]:
            if str(rid) in (sender, receiver) and kind in ("pick", "player"):
                player = (data.get("players") or {}).get(asset) or {}
                position = (
                    "Picks"
                    if kind == "pick"
                    else player.get("position")
                    if str(player.get("player_id", asset)) == asset
                    else None
                )
                if position:
                    by_direction["in" if receiver == str(rid) else "out"][position] += 1
            if kind == "pick" and "-R1-" in asset and str(rid) in (sender, receiver):
                firsts["in" if receiver == str(rid) else "out"] += 1
            if kind == "player" and receiver == str(rid) and event["date"]:
                raw = (data.get("players") or {}).get(asset) or {}
                try:
                    birth = date.fromisoformat(raw.get("birth_date") or "")
                    when = date.fromisoformat(event["date"][:10])
                except (ValueError, TypeError):
                    continue
                age = (
                    when.year
                    - birth.year
                    - ((when.month, when.day) < (birth.month, birth.day))
                )
                if 18 <= age <= 55:
                    ages["under 25" if age < 25 else "25 or older"] += 1
    return dict(
        count=len(selected),
        partners=partners,
        directions=by_direction,
        sample=len(recent_sample),
        recent_firsts=recent_firsts,
        dates=dates,
        firsts=firsts,
        ages=ages,
        median=median(sizes) if sizes else None,
        recent=recent
        if type(last) is int and last >= 4 and all(e["week"] for e in selected)
        else None,
        complete=len(sizes),
    )


def _consideration(data, event, rid, incoming=False):
    names = {
        str(t["roster_id"]): t.get("team_name") or "Original team unknown"
        for t in data["teams"]
    }
    items = []
    for kind, asset, sender, receiver, amount in event["legs"]:
        if (receiver if incoming else sender) != str(rid):
            continue
        if kind == "player":
            items.append(label(data, asset))
        elif kind == "pick":
            _, year, round_no, original = asset.split("-")
            items.append(
                f"{year} Round {round_no[1:]} · {names.get(original[4:], 'Original team unknown')}"
            )
        else:
            items.append(f"{amount} waiver dollars")
    if not event["complete"]:
        items.append("package incomplete")
    return ", ".join(items) or (
        "No incoming assets verified" if incoming else "No outgoing assets verified"
    )


def acquisitions(data, rid, report, *, prepared=None):
    activity = events(data) if prepared is None else list(prepared)
    if activity is None:
        return None
    rows = []
    departures = defaultdict(list)
    changes = {}
    arrivals = defaultdict(list)
    for event in activity:
        if not isinstance(event["raw"].get("adds") or {},dict):
            return None
        for pid, owner in (event["raw"].get("adds") or {}).items():
            if str(owner) == str(rid):
                arrivals[str(pid)].append(event["week"])
        dropped = event["raw"].get("drops")
        if dropped is not None and not isinstance(dropped, dict):
            return None
        for pid, owner in (dropped or {}).items():
            if str(owner) == str(rid):
                departures[str(pid)].append(event["week"])
                changes[str(pid), event["week"]] = (
                    "Traded" if event["kind"] == "trade" else "Released"
                )
    league = data["league"]
    from src.core.history_context.timestamps import canonical_draft_bounds

    drafts = {
        str(d["draft_id"]): canonical_draft_bounds(d)["draft_last_pick_at"]
        for d in data.get("drafts") or []
        if d.get("draft_id")
        and d.get("status") == "complete"
        and str(d.get("league_id")) == str(league["league_id"])
        and str(d.get("season")) == str(league["season"])
        and (d.get("settings") or {}).get("player_type") == 1
    }
    picks = (data.get("draft_picks") or [])[:1024]
    identities = Counter((str(p.get("draft_id")), p.get("pick_no")) for p in picks)
    drafted = Counter(str(p.get("player_id")) for p in picks)
    # A completed, dated transaction in a known Sleeper leg after the last
    # draft pick proves later weeks occurred after that selection. Never
    # include the boundary week or call this the time the pick was made.
    anchors = [(event["date"], event["week"]) for event in activity
               if event["date"] and event["week"] and event["raw"].get("leg") == event["week"]]
    for pick in picks:
        if (
            str(pick.get("draft_id")) in drafts
            and str(pick.get("roster_id")) == str(rid)
            and pick.get("player_id")
            and identities[str(pick.get("draft_id")), pick.get("pick_no")] == 1
            and drafted[str(pick["player_id"])] == 1
        ):
            # A draft completion time is only an upper bound. Count a week
            # if its verified pregame capture was after the draft ended.
            end_clock = drafts[str(pick["draft_id"])]
            verified = []
            if end_clock:
                end = datetime.fromisoformat(end_clock)
                nfl = data.get("nfl_state") or {}
                if str(nfl.get("season")) == str(league["season"]):
                    try:
                        start_day = date.fromisoformat(nfl.get("season_start_date") or "")
                        if str(start_day.year) == str(league["season"]) and end.date() < start_day:
                            verified.append(1)
                    except (TypeError, ValueError):
                        pass
                verified.extend(w+1 for clock, w in anchors if datetime.fromisoformat(clock) > end)
                for w in report["rostered"]:
                    if verified and min(verified) <= w or not data.get("season_matchups"):
                        continue
                    prepared = data["season_matchups"]
                    bucket = prepared["weeks"][str(w)]
                    sides = bucket.get("rows") or bucket.get("retained_rows") or []
                    for side in sides:
                        if side["roster_id"] != rid or str(pick["player_id"]) not in (
                            side.get("players") or []
                        ):
                            continue
                        from services.matchup_projections import (
                            historical_lineup_projection,
                            starting_slots,
                        )

                        saved, _ = historical_lineup_projection(
                            data, prepared, sides, side, w, starting_slots(league, data)
                        )
                        from services.weekly_lineups import read_week

                        receipt, _ = read_week(data, side, w)
                        clock = (receipt or {}).get("observed") or (saved or {}).get(
                            "lineup_observed_at"
                        )
                        if clock and datetime.fromisoformat(
                            clock
                        ) > datetime.fromisoformat(end_clock):
                            verified.append(w)
            activity.append(
                dict(
                    week=min(verified) - 1 if verified else None,
                    date=None,
                    kind="rookie",
                    raw={"adds": {str(pick["player_id"]): rid}},
                    pick=pick,
                )
            )
    for event in activity:
        row = event["raw"]
        if not isinstance(row.get("adds") or {}, dict) or str(rid) not in map(
            str, row.get("roster_ids") or [rid]
        ):
            continue
        incoming = [
            str(pid)
            for pid, owner in (row.get("adds") or {}).items()
            if str(owner) == str(rid)
        ]
        pick_in = any(
            k == "pick" and dest == str(rid)
            for k, _, _, dest, _ in event.get("legs", [])
        )
        if (not incoming and not pick_in) or len(incoming) > 64:
            continue
        kind = event["kind"]
        if kind == "trade":
            cost = _consideration(data, event, rid)
        elif kind == "rookie":
            pick = event["pick"]
            cost = f"Selection {pick.get('pick_no') or 'number not recorded'}"
            if pick.get("round"):
                cost += f" · Round {pick['round']}"
        elif kind == "waiver":
            bid = (row.get("settings") or {}).get("waiver_bid")
            cost = f"{bid} waiver dollars" if type(bid) is int else "Bid not recorded"
        else:
            cost = "Free-agent addition"
        results = []
        for pid in incoming:
            start = event["week"]
            exits = departures[pid]
            end = min(
                [
                    w
                    for w in exits
                    if w is not None and start is not None and w >= start
                ],
                default=19,
            )
            returns = [
                w
                for w in arrivals[pid]
                if start is not None and w is not None and w > start
            ]
            if (start is not None and (arrivals[pid].count(start) > 1 or
                    kind == "rookie" and any(w is not None and w <= start for w in exits + arrivals[pid]))):
                start = None
            observations = {
                w: pool[pid]
                for w, pool in report["rostered"].items()
                if start is not None
                and None not in exits
                and None not in arrivals[pid]
                and start < w < min([end, *returns])
                and pid in pool
                and pool[pid][0] is not None
            }
            scores = list(observations.values())
            starts = [points for points, started in scores if started]
            results.append(
                dict(
                    id=pid,
                    name=label(data, pid),
                    weeks=len(scores),
                    observed_weeks=tuple(observations),
                    points=sum(p for p, _ in scores),
                    starts=len(starts),
                    tracked=sum(started is not None for _, started in scores),
                    exit_reason=changes.get((pid, end)),
                    starter_points=sum(starts),
                    exit=end if end < 19 else None,
                )
            )
        rows.append(
            dict(
                source=event.get("tid"),
                bid=(bid if kind=="waiver" and type(bid) is int and bid>=0 else None),
                priority=(row.get("settings") or {}).get("waiver_priority") if kind=="waiver" else None,
                selection=event.get("pick"),
                draft=str((event.get("pick") or {}).get("draft_id") or ""),
                round=(event.get("pick") or {}).get("round"),
                actor=str((event.get("pick") or {}).get("picked_by") or row.get("creator") or ""),
                date=event["date"],
                week=event["week"],
                cost=cost,
                tid=event.get("tid") if kind == "trade" else None,
                received=_consideration(data, event, rid, True)
                if kind == "trade"
                else None,
                players=results,
                kind=kind,
            )
        )
        if len(rows) == 60:
            break
    return rows
