"""One franchise, one prepared season. No current roster is used as a past lineup."""

from collections import Counter, defaultdict
from statistics import mean, pstdev

from services.matchup_projections import starting_slots, historical_lineup_projection
from services.matchup_season import number, source_player_actual
from services.season_performance import season_performance
from src.core.intelligence import (
    lineup_eligible_positions,
    SearchLineupMemo,
    lineup_slot_eligible,
)


def eligible_snapshot(data, row, snapshot, schedule, clock):
    """Freeze actual roster designations while the team can still set this lineup."""
    from src.core.intelligence.lineup_review import (
        manual_substitutions_supported,
        player_kickoff,
    )
    from services.player_week_evidence import (
        known_byes,
        participation,
        player_projection,
    )

    teams = [t for t in data.get("teams", []) if t.get("roster_id") == row["roster_id"]]
    ids = list(map(str, row.get("players") or []))
    if (
        len(teams) != 1
        or not 1 <= len(ids) <= 64
        or len(set(ids)) != len(ids)
        or not manual_substitutions_supported(data["league"])
    ):
        return None
    players = teams[0].get("players") or []
    roster = {str(p.get("id")): p for p in players}
    starters = set(map(str, row["starters"])) - {"0"}
    active = {
        pid for pid, p in roster.items() if p.get("roster_slot") in ("Starter", "Bench")
    }
    if (
        len(roster) != len(players)
        or set(ids) not in (active, set(roster))
        or starters
        != {pid for pid, p in roster.items() if p.get("roster_slot") == "Starter"}
        or any(
            p.get("roster_slot") not in ("Starter", "Bench", "IR", "Taxi")
            for p in players
        )
    ):
        return None
    week = data["week"]
    byes = set(known_byes(data.get("team_strength") or {}, week))
    pool = {}
    omitted = {}
    for pid in ids:
        p = roster[pid]
        if pid not in active:
            omitted[pid] = p["roster_slot"]
            continue
        source = (data.get("players") or {}).get(pid) or {}
        positions = lineup_eligible_positions(source)
        forecast, evidence, gap = player_projection(snapshot, pid)
        if (
            not positions
            or not source.get("position")
            or gap == "conflict"
            or str(source.get("player_id", pid)) != pid
            or p.get("position") != source.get("position")
        ):
            return None
        state, label, _ = participation(
            evidence, week, on_bye=pid in byes, current=True
        )
        if state in ("bye", "absent") and pid not in starters:
            omitted[pid] = label
            continue
        kickoff = player_kickoff(data, schedule, week, pid, evidence or source, p)
        if kickoff is None or clock >= kickoff:
            return None
        pool[pid] = [list(positions), forecast, source["position"]]
    return {"players": pool, "excluded": omitted}


def label(data, pid):
    player = (data.get("players") or {}).get(str(pid)) or {}
    return (
        player.get("full_name")
        or " ".join(filter(None, (player.get("first_name"), player.get("last_name"))))
        or "Unnamed player"
    )


def _score(row):
    return number(
        row.get("custom_points")
        if row.get("custom_points") is not None
        else row.get("points")
    )


def _pool(data, rows, row, week):
    prepared = data["season_matchups"]
    slots = starting_slots(data["league"], data)
    saved, reason = historical_lineup_projection(data, prepared, rows, row, week, slots)
    if not saved:
        return None, reason
    record = prepared["pregame"][str(week)]["matchups"][str(row["matchup_id"])][
        "teams"
    ][str(row["roster_id"])]
    frozen = record.get("eligible_pool") or {}
    players = frozen.get("players") or {}
    ids = list(map(str, row.get("players") or ()))
    if (
        not players
        or len(ids) > 64
        or len(ids) != len(set(ids))
        or set(ids) != set(players) | set(frozen.get("excluded", {}))
        or len(slots) > 14
        or any(
            pid not in players
            or not any(lineup_slot_eligible(pos, slot) for pos in players[pid][0])
            for slot, pid in zip(slots, record["starters"])
        )
    ):
        return (
            None,
            "Week-specific bench eligibility or the full starting lineup was not verified.",
        )
    return frozen, None


def _opportunity(data, rows, row, week, frozen, points):
    slots = starting_slots(data["league"], data)
    starters = list(map(str, row["starters"]))
    actual = []
    for pid, (positions, projection, position) in frozen["players"].items():
        value = source_player_actual(
            row, pid, starters.index(pid) if pid in starters else None
        )
        if value is None:
            return None, "Some eligible players have no verified Sleeper result."
        actual.append(
            dict(
                id=pid,
                position=position,
                fantasy_positions=positions,
                projected_points=value,
                forecast=projection,
            )
        )
    submitted = sum(p["projected_points"] for p in actual if p["id"] in starters)
    if row.get("custom_points") is not None or abs(submitted - points) > 0.011:
        return (
            None,
            "The official score has an adjustment or does not match the starter total.",
        )
    # Use the same bounded, exact-input memo as Trade, with a separate
    # historical namespace. No current projection is substituted here.
    from src.platform.account_context import current_account

    account = current_account()
    league = data["league"]
    archive = data.get("season_matchups") or {}
    solver = SearchLineupMemo(
        (
            "season-review",
            account.account_id if account else None,
            account.session_id if account else None,
            league.get("league_id"),
            league.get("season"),
            row["roster_id"],
            week,
            archive.get("semantic_generation"),
            archive.get("scoring_fingerprint"),
        )
    )
    best = solver.solve(actual, slots)
    if not best.available:
        return None, "The saved positions could not fill every starting slot."
    incoming = [entry for entry in best.entries if entry.asset_id not in starters]
    outgoing = [
        p
        for p in actual
        if p["id"] in starters and p["id"] not in {e.asset_id for e in best.entries}
    ]
    opponents = [
        r
        for r in rows
        if r.get("matchup_id") == row.get("matchup_id")
        and r["roster_id"] != row["roster_id"]
    ]
    other = opponents[0] if len(opponents) == 1 else {}
    score = _score(other)
    maximum = round(best.projected_points, 2)
    gain = round(maximum - submitted, 2)
    if gain < 0:
        return (
            None,
            "The submitted total could not be reconciled with eligible starters.",
        )
    prior = None
    if all(p["forecast"] is not None for p in actual):
        projected = solver.solve(
            [dict(p, projected_points=p["forecast"]) for p in actual], slots
        )
        if projected.available:
            prior = round(
                projected.projected_points
                - sum(p["forecast"] for p in actual if p["id"] in starters),
                2,
            )
    return dict(
        week=week,
        actual=round(submitted, 2),
        maximum=maximum,
        gain=gain,
        forecast_gain=prior,
        opponent=other.get("roster_id"),
        score=score,
        flip=score is not None and points <= score < maximum,
        additions=[
            (label(data, e.asset_id), e.position, e.slot, e.projected_points)
            for e in incoming
        ]
        if gain
        else [],
        removals=[label(data, p["id"]) for p in outgoing] if gain else [],
        excluded=Counter(frozen["excluded"].values()),
    ), None


def _positions(row, frozen):
    scores = Counter()
    leaders = Counter()
    for i, pid in enumerate(map(str, row.get("starters") or ())):
        score = source_player_actual(row, pid, i)
        if score is None or pid not in frozen["players"]:
            return None
        pos = frozen["players"][pid][2]
        scores[pos] += score
        leaders[pos, pid] += score
    return scores, leaders


def summarize(weeks):
    if not weeks:
        return {}
    return dict(
        low=min(weeks, key=lambda x: x["points"]),
        high=max(weeks, key=lambda x: x["points"]),
        deviation=pstdev([r["points"] for r in weeks]),
        average=mean(r["points"] for r in weeks),
    )


def review(data, rid):
    result = season_performance(data, rid)
    weeks = result["weeks"]
    result.update(summarize(weeks))
    best_ball = (data["league"].get("settings") or {}).get("best_ball") == 1
    result.update(
        opportunities=[],
        gaps_by_reason=defaultdict(list),
        positions={},
        rostered={},
        automatic=best_ball,
    )
    positional = defaultdict(list)
    contributors = Counter()
    for line in weeks:
        w = line["week"]
        evidence = data["season_matchups"]["weeks"][str(w)]
        rows = evidence.get("retained_rows" if line["retained"] else "rows") or []
        selected = [r for r in rows if r["roster_id"] == rid]
        if len(selected) != 1 or len(rows) > 32:
            result["gaps_by_reason"]["The weekly roster is ambiguous."].append(w)
            continue
        row = selected[0]
        starters = set(map(str, row.get("starters") or []))
        result["rostered"][w] = {
            pid: (source_player_actual(row, pid), pid in starters)
            for pid in map(str, (row.get("players") or [])[:64])
        }
        if best_ball:
            continue
        frozen, reason = _pool(data, rows, row, w)
        if frozen:
            opportunity, reason = _opportunity(
                data, rows, row, w, frozen, line["points"]
            )
            if opportunity:
                result["opportunities"].append(opportunity)
            own = _positions(row, frozen)
            if (
                own
                and w in result["peer_record"]["weeks"]
                and len(rows) == result["cohort_size"]
            ):
                peers = []
                for peer in rows:
                    if peer is row:
                        continue
                    saved, _ = _pool(data, rows, peer, w)
                    values = _positions(peer, saved) if saved else None
                    if values:
                        peers.append(values[0])
                if peers and len(peers) == len(rows) - 1:
                    contributors.update(own[1])
                    for pos in set(own[0]).union(*peers):
                        positional[pos].append(
                            (own[0][pos], mean(p[pos] for p in peers))
                        )
        if reason:
            result["gaps_by_reason"][reason].append(w)
    for pos, values in positional.items():
        leaders = [(v, pid) for (p, pid), v in contributors.items() if p == pos]
        result["positions"][pos] = dict(
            weeks=len(values),
            above=sum(a > b for a, b in values),
            points=sum(a for a, b in values),
            peer=sum(b for a, b in values),
            leader=max(leaders) if leaders else None,
        )
    result["opportunities"].sort(key=lambda o: -o["gain"])
    return result


def archives(data):
    """Only traverse a continuous, unambiguous Sleeper predecessor chain."""
    from services.history import history_records

    league = data["league"]
    previous = str(league.get("previous_league_id") or "")
    season = str(league.get("season") or "")
    if not previous or previous == "0" or not season.isdecimal():
        return []
    records = history_records(
        str(league["league_id"]), "league_season", limit=40, allow_partial=True
    )["records"]
    years = []
    for year in range(int(season) - 1, int(season) - 11, -1):
        matches = [
            r["payload"]
            for r in records
            if str(r.get("season")) == str(year)
            and str(r["payload"].get("sleeper_season_league_id")) == previous
        ]
        if len(matches) != 1 or previous in ("", "0"):
            break
        years.append(year)
        previous = str(matches[0].get("previous_league_id") or "")
    return years


def archived_review(data, rid, season):
    from services.history import season_archive_section

    league_id = str(data["league"]["league_id"])
    standings = season_archive_section(league_id, season, "standings")["standings"]
    team = next((t for t in standings if str(t["roster_id"]) == str(rid)), {})
    weeks = []
    for group in season_archive_section(league_id, season, "weeks")["weeks"]:
        values = {
            number(t["score"])
            for m in group["matchups"]
            if not m["postseason"]
            for t in m["teams"]
            if t["roster_id"] == rid
        }
        if len(values) == 1 and None not in values:
            weeks.append(dict(week=group["week"], points=values.pop()))
    return dict(season=season, team=team, weeks=weeks, **summarize(weeks))
