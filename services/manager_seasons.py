"""One verified season at a time. Read-only reductions over admitted Sleeper facts."""

from statistics import mean

from services.season_review import weekly_members, _score


def owner_scope(teams, rid, owner):
    """An owner observation establishes an association, never exact tenure."""
    matches = [row for row in teams if str(row.get("roster_id")) == str(rid)]
    if len(matches) != 1 or not owner or not matches[0].get("owner_id"):
        return "unknown"
    if str(matches[0]["owner_id"]) != str(owner):
        return "different"
    if matches[0].get("co_owners"):
        return "shared"
    return "matching"


def outcomes(data, rid, moves):
    """Each measured period belongs to one acquisition and one franchise only."""
    if moves is None:
        return {}
    result = {}
    for group in ("trade", "rookie", "waiver", "free_agent"):
        group_moves = [m for m in moves if m["kind"] == group]
        if not group_moves:
            continue
        players = [p for m in group_moves for p in m["players"]]
        scored = [p for p in players if p["weeks"] and p["tracked"] == p["weeks"]]
        result[group] = dict(
            deals=len(group_moves),
            periods=len(players),
            covered=len(scored),
            appearances=sum(p["starts"] for p in scored),
            entered=sum(p["starts"] > 0 for p in scored),
            points=sum(p["starter_points"] for p in scored) if scored else None,
            leader=max(
                (p for p in scored if p["starts"]),
                key=lambda p: p["starter_points"],
                default=None,
            ),
        )
    return result


def season_sample(data, rid, *, historical=False, activity=None):
    """Report observed results without running a projection or lineup search."""
    from services.season_performance import season_performance
    from services.planning_activity import acquisitions
    from src.core.history_context.coverage import readable_buckets

    league = data.get("league") or {}
    if not league.get("league_id") or not league.get("season"):
        return {}
    teams = data.get("teams") or []
    ids = [t.get("roster_id") for t in teams]
    if not 1 <= len(ids) <= 32 or ids.count(rid) != 1:
        return {}
    if historical:
        settings = league.get("settings") or {}
        end = settings.get("playoff_week_start")
        start = settings.get("start_week", 1)
        if not (
            league.get("status") == "complete"
            and league.get("scoring_settings")
            and type(start) is type(end) is int
            and 1 <= start < end <= 19
        ):
            return {}
        buckets = readable_buckets(data, "matchups")
        rows = [(week, buckets.get(str(week), [])) for week in range(start, end)]
    else:
        report = season_performance(data, rid)
        rows = []
        for line in report["weeks"]:
            entry = data["season_matchups"]["weeks"][str(line["week"])]
            rows.append(
                (
                    line["week"],
                    entry.get("retained_rows" if line["retained"] else "rows") or [],
                )
            )
    pool = {}
    weekly = []
    for week, group in rows:
        if not 1 <= len(group) <= 32:
            continue
        matches = [r for r in group if r.get("roster_id") == rid]
        if len(matches) != 1:
            continue
        row = matches[0]
        if _score(row) is not None:
            weekly.append((week, _score(row)))
        listed = weekly_members(row, group)
        if listed:
            pool[week] = {
                pid: (value, started)
                for key, started in (("starters", True), ("reserves", False))
                for pid, value in listed[key]
                if pid and pid not in listed["conflicts"]
            }
    if not weekly:
        return {}
    moves = acquisitions(data, rid, {"rostered": pool}, prepared=activity)
    return dict(
        season=league["season"],
        weeks=len(weekly),
        last_week=max(w for w, _ in weekly),
        listed=len(pool),
        high=max(weekly, key=lambda p: p[1]),
        low=min(weekly, key=lambda p: p[1]),
        mean=mean(p for _, p in weekly),
        moves=moves,
        groups=outcomes(data, rid, moves),
        rookies=rookie_rounds(data, rows, moves),
        automatic=(league.get("settings") or {}).get("best_ball") == 1,
    )


def predecessor_data(data, year):
    """Read one compatible archive through the existing Sleeper lineage."""
    from services.season_review import archives
    from services.history import history_records, sleeper_season_cache
    from src.core.history_context.coverage import readable_buckets

    if not year or year not in archives(data):
        return {}
    root = str(data["league"]["league_id"])
    sources = history_records(
        root, "league_season", season=year, limit=2, allow_partial=True
    )["records"]
    if len(sources) != 1:
        return {}
    facts = (
        sleeper_season_cache.sections(
            root,
            year,
            ("league", "rosters", "matchups", "transactions", "drafts", "draft_picks", "transaction_acquisition"),
        )
        or {}
    )
    league = facts.get("league") or {}
    saved = sources[0]["payload"]
    if (
        not league.get("league_id")
        or str(league["league_id"]) != str(saved.get("sleeper_season_league_id"))
        or str(league.get("season")) != str(year)
        or league.get("roster_positions") != saved.get("roster_positions")
        or league.get("scoring_settings") != saved.get("scoring_settings")
    ):
        return {}
    return dict(
        facts,
        teams=facts.get("rosters") or [],
        players=data.get("players") or {},
        season_transactions=readable_buckets(facts, "transactions"),
        transactions=[],
    )


def predecessor_sample(data, rid, year):
    prior = predecessor_data(data, year)
    if not prior:
        return {}
    result = season_sample(prior, rid, historical=True)
    if not result:
        return {}
    owners = [t.get("owner_id") for t in data["teams"] if t.get("roster_id") == rid]
    result["owner"] = owner_scope(
        prior["teams"], rid, owners[0] if len(owners) == 1 else None
    )
    return result


def trade_periods(data, timeline, transaction, *, prepared=None):
    """Bounded explicit trade review. No forwarding package credit to later assets."""
    from src.core.historical_memory.graph import canonical_trade_id

    league = data.get("league") or {}
    lid = str(league.get("league_id") or "")
    if not lid or str(timeline.get("league_id")) != lid:
        return {}
    year = timeline.get("season")
    historical = type(year) is int and str(year) != str(league.get("season"))
    sample_data = (prepared if prepared is not None else predecessor_data(data, year)) if historical else data
    source = str((sample_data.get("league") or {}).get("league_id") or "")
    raw_transaction = str(transaction).removeprefix(f"TRADE-{source}-")
    if (not source or str(transaction) not in {raw_transaction, canonical_trade_id(source, raw_transaction)}
            or timeline.get("trade_id") != canonical_trade_id(source, raw_transaction)):
        return {}
    recipients = {
        side["id"]
        for branch in timeline["branches"]
        for side in branch["received_by"]
        if branch["asset_id"].startswith("DTOS-P-")
    }
    periods = {}
    if len(recipients) > 4:
        return periods
    for recipient in recipients:
        rid = recipient.removeprefix(lid + ":franchise:")
        if not rid.isdecimal() or rid == recipient:
            continue
        sample = season_sample(sample_data, int(rid), historical=historical)
        for move in sample.get("moves") or []:
            if move["tid"] != raw_transaction:
                continue
            for player in move["players"]:
                if player["weeks"]:
                    periods[("DTOS-P-" + player["id"], recipient)] = player
    return periods


def current_quotes(data, league_id, players):
    """As of now, independently from any historical package or ownership period."""
    from datetime import datetime, timezone
    from services.franchise_value import point
    from src.core.valuation.calibration import cached_market_facts

    market = data.get("market_data") or {}
    if not market or str((data.get("league") or {}).get("league_id")) != str(league_id):
        return {}
    now = datetime.now(timezone.utc)
    ids = {
        player.removeprefix("DTOS-P-")
        for player in players
        if player.startswith("DTOS-P-")
    }
    if not ids or len(ids) > 64:
        return {}
    facts = cached_market_facts(market, ids)
    return {
        "DTOS-P-" + pid: point(f.value, f.evidence_coverage, f.source_times, now)
        for pid, f in facts.items()
        if pid in ids and f
    }


def rookie_rounds(data, rows, moves):
    """Compare observed fantasy scoring for the same draft and weeks, independent of owner."""
    from statistics import median
    from collections import Counter, defaultdict
    from services.matchup_season import source_player_actual

    selections = data.get("draft_picks") or []
    if not selections or len(selections) > 1024:
        return []
    classes = defaultdict(set)
    ids = Counter(str(p.get("player_id")) for p in selections)
    slots = Counter((str(p.get("draft_id")), p.get("pick_no")) for p in selections)
    for pick in selections:
        pid = str(pick.get("player_id") or "")
        key = str(pick.get("draft_id") or "")
        if (
            pid
            and key
            and ids[pid] == 1
            and type(pick.get("round")) is int
            and pick["round"] > 0
            and type(pick.get("pick_no")) is int
            and pick["pick_no"] > 0
            and slots[key, pick["pick_no"]] == 1
        ):
            classes[key, pick["round"]].add(pid)
    rookies = [
        m for m in moves or () if m["kind"] == "rookie" and m["week"] is not None
    ]
    if not rookies:
        return []
    points = {}
    for week, group in rows:
        if not 1 <= len(group) <= 32:
            continue
        seen = {}
        for side in group:
            for pid in map(str, (side.get("players") or [])[:64]):
                if pid in ids:
                    seen[pid] = None if pid in seen else source_player_actual(side, pid)
        points[week] = seen
    positions = {str(p["player_id"]): str((p.get("metadata") or {}).get("position") or "").upper()
                 for p in selections if p.get("player_id")}
    result = []
    for move in rookies:
        player = move["players"][0]
        peer_ids = classes[move["draft"], move["round"]]
        if player["id"] not in peer_ids:
            continue
        weeks = [
            w
            for w, values in points.items()
            if w > move["week"] and values.get(player["id"]) is not None
        ]
        if not weeks:
            continue
        peers = [
            sum(points[w][pid] for w in weeks)
            for pid in peer_ids - {player["id"]}
            if all(points[w].get(pid) is not None for w in weeks)
        ]
        if peers:
            position = positions.get(player["id"])
            matched = [sum(points[w][pid] for w in weeks)
                for pid in peer_ids - {player["id"]} if position and positions.get(pid)==position
                and all(points[w].get(pid) is not None for w in weeks)]
            result.append(
                dict(
                    name=player["name"],
                    cost=move["cost"],
                    weeks=len(weeks),
                    position=position, position_n=len(matched),
                    position_median=median(matched) if matched else None,
                    peers=len(peers),
                    points=sum(points[w][player["id"]] for w in weeks),
                    median=median(peers),
                )
            )
    return result
