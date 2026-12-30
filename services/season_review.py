"""One franchise, one prepared season. No current roster is used as a past lineup."""

from collections import Counter, defaultdict
from statistics import mean, pstdev

from services.matchup_projections import starting_slots, historical_lineup_projection
from services.matchup_season import number, source_player_actual
from services.season_performance import season_performance
from services.weekly_lineups import read_week
from src.core.player_value_projection.sleeper_actuals import score_number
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
        # An unavailable submitted starter can have an actual score. Their
        # conditional estimate cannot establish a full pregame alternative.
        pool[pid] = [list(positions), None if state else forecast, source["position"]]
    return {"players": pool, "excluded": omitted}


def label(data, pid):
    player = (data.get("players") or {}).get(str(pid)) or {}
    if any(str(player.get(k, pid)) != str(pid) for k in ("player_id", "id")):
        return "Player identity not confirmed"
    saved = (data.get("sleeper_ranking_names") or {}).get(str(pid))
    return (
        player.get("full_name")
        or " ".join(filter(None, (player.get("first_name"), player.get("last_name"))))
        or (
            saved[0]
            if isinstance(saved, (list, tuple)) and len(saved) == 2
            else "Unnamed player"
        )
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
    record, frozen = read_week(data, row, week)
    receipts = (prepared.get("lineup_evidence") or {}).get(str(week)) or {}
    if receipts and not record and str(row["roster_id"]) in receipts.get("records", {}):
        return (
            None,
            "The roster, rules or submitted lineup changed after the saved observation.",
        )
    saved, _ = historical_lineup_projection(data, prepared, rows, row, week, slots)
    if saved:
        legacy = prepared["pregame"][str(week)]["matchups"][str(row["matchup_id"])][
            "teams"
        ][str(row["roster_id"])]
        if not record:
            frozen = legacy.get("eligible_pool")
        elif (frozen and legacy.get("eligible_pool") and not record.get("projection")
              and not any(record["people"][pid][5] for pid in frozen["players"])):
            # Pregame expectations attach only to the very same set of alternatives.
            older = legacy["eligible_pool"]
            if {k: (v[0], v[2]) for k, v in older["players"].items()} == {
                k: (v[0], v[2]) for k, v in frozen["players"].items()
            } and older["excluded"] == frozen["excluded"]:
                frozen = older
    if frozen:
        from src.core.intelligence.lineup_review import manual_substitutions_supported

        if not manual_substitutions_supported(data["league"]):
            return None, "The saved lineup rules do not establish manual substitutions."
    if not frozen:
        return None, (
            "The saved roster does not verify every player’s eligibility before kickoff."
            if record
            else "No matching pre-kickoff bench, reserve and eligibility record was saved."
        )
    players = frozen.get("players") or {}
    ids = list(map(str, row.get("players") or ()))
    if (
        not players
        or len(ids) > 64
        or len(ids) != len(set(ids))
        or set(ids) != set(players) | set(frozen.get("excluded", {}))
        or len(slots) > 14
        or len(slots) != len(row.get("starters") or [])
        or len(set(map(str, row["starters"]))) != len(slots)
        or set(players).intersection(frozen.get("excluded", {}))
        or any(
            pid not in players
            or not any(lineup_slot_eligible(pos, slot) for pos in players[pid][0])
            for slot, pid in zip(slots, map(str, row["starters"]))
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
    projected_changes = []
    replay = None
    if all(score_number(p["forecast"]) is not None for p in actual):
        projected = solver.solve(
            [dict(p, projected_points=p["forecast"]) for p in actual], slots
        )
        if projected.available:
            prior = round(
                projected.projected_points
                - sum(p["forecast"] for p in actual if p["id"] in starters),
                2,
            )
    if prior is not None and prior > 0:
        # Select with pregame points alone, then score those exact identities.
        # A FLEX reshuffle is one lineup comparison, never a series of wins.
        chosen = {entry.asset_id for entry in projected.entries}
        realized = sum(p["projected_points"] for p in actual if p["id"] in chosen)
        replay = dict(
            projected=round(projected.projected_points, 2),
            submitted_projection=round(sum(p["forecast"] for p in actual if p["id"] in starters), 2),
            scored=round(realized, 2),
            difference=round(realized - submitted, 2),
            changes=len(chosen.difference(starters)),
        )
        projected_changes = [
            (e.slot, label(data, e.asset_id))
            for e in projected.entries
            if e.asset_id not in starters
        ]
    moves = []
    for slot in dict.fromkeys(slots):
        before = [pid for pid, s in zip(starters, slots) if s == slot]
        after = [entry.asset_id for entry in best.entries if entry.slot == slot]
        retained = set(before) & set(after)
        for old, new in zip(
            [p for p in before if p not in retained],
            [p for p in after if p not in retained],
        ):
            moves.append((slot, label(data, old), label(data, new)))
    return dict(
        moves=moves if gain else [],
        forecast_additions=projected_changes,
        forecast_replay=replay,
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


def official_comparison(team, weeks, complete):
    """Both numbers must be from the same Sleeper standings row."""
    actual, maximum = number(team.get("points_for")), number(team.get("max_points"))
    if actual is None or maximum is None:
        return {
            "gap": "Sleeper needs to report both points for and Max PF for this season."
        }
    if complete and abs(sum(w["points"] for w in weeks) - actual) > 0.011:
        return {
            "gap": "The recorded regular-season scores and standings total disagree. Check scoring adjustments and the period covered."
        }
    return dict(
        actual=actual,
        maximum=maximum,
        difference=round(maximum - actual, 2),
        percent=round(100 * actual / maximum, 2) if maximum > 0 else None,
        checked=complete,
    )


def season_totals(ctx, rid):
    def read(i):
        report = ctx["results"][i]
        if not report["expected_weeks"]:
            return {
                "gap": "No completed regular-season period is verified for this comparison."
            }
        team = ctx["teams"][i]
        if any(
            str(team.get(k, ctx["league"][k])) != str(ctx["league"][k])
            for k in ("league_id", "season")
        ):
            return {"gap": "The totals could not be matched to this league and season."}
        return official_comparison(team, report["weeks"], not report["missing"])

    result = read(rid)
    if result.get("percent") is not None and result["checked"]:
        peers = [read(i) for i in ctx["teams"] if i != rid]
        values = [
            p["percent"]
            for p in peers
            if p.get("checked") and p.get("percent") is not None
        ]
        if values:
            result.update(peer=mean(values), sample=len(values))
    return result


def _starters(data, rows, row, week, slots):
    ids = list(map(str, row.get("starters") or []))
    if (
        not ids
        or len(ids) > 32
        or len(set(ids) - {"0"}) != len(ids) - ids.count("0")
        or any(pid in ("", "None") for pid in ids)
    ):
        return {}, {}, None
    scores = [source_player_actual(row, pid, i) for i, pid in enumerate(ids)]
    total = sum(scores) if None not in scores else None
    record, _ = read_week(data, row, week)
    positions = {}
    if record:
        positions = {pid: v[1] for pid, v in record["people"].items()}
    else:
        saved, _ = historical_lineup_projection(
            data, data["season_matchups"], rows, row, week, slots
        )
        if saved:
            side = data["season_matchups"]["pregame"][str(week)]["matchups"][
                str(row["matchup_id"])
            ]["teams"][str(row["roster_id"])]
            positions = {
                pid: v[2]
                for pid, v in (side.get("eligible_pool") or {})
                .get("players", {})
                .items()
            }
    # A seasonal slot breakdown is separate from football positions. Never
    # look up a past player's position on the present roster.
    observed = (data["season_matchups"].get("lineup_evidence") or {}).get(
        str(week)
    ) or {}
    legacy = (data["season_matchups"].get("pregame") or {}).get(str(week)) or {}
    if (
        len(slots) != len(ids)
        or (observed and observed.get("context", {}).get("slots") != slots)
        or legacy
        and legacy.get("slots") != slots
        or starting_slots(data["league"]) != slots
    ):
        return {}, {}, total
    slots_total = defaultdict(dict)
    pos_total = defaultdict(dict)
    for slot, pid, value in zip(slots, ids, scores):
        slots_total[slot][pid] = value
        if positions.get(pid):
            pos_total[positions[pid]][pid] = value
    verified = {k: v for k, v in slots_total.items() if None not in v.values()}
    return (
        verified,
        pos_total
        if total is not None and all(positions.get(pid) for pid in ids)
        else {},
        total,
    )


def production(data, rid, result):
    """Bounded starter reductions only. Does not invoke the optimizer."""
    result.update(positions={}, slots={}, rostered={}, weekly=[], observations={})
    stats = defaultdict(list)
    contributors = Counter()
    starting_totals = Counter()
    starting_weeks = 0
    slots = starting_slots(data["league"], data)
    cohort = {t.get("roster_id") for t in data["teams"]}
    for line in result["weeks"]:
        w = line["week"]
        evidence = data["season_matchups"]["weeks"][str(w)]
        rows = evidence.get("retained_rows" if line["retained"] else "rows") or []
        selected = [r for r in rows if r["roster_id"] == rid]
        if len(selected) != 1 or len(rows) > 32:
            continue
        row = selected[0]
        starters = set(map(str, row.get("starters") or []))
        contested = {str(pid) for other in rows if other is not row for pid in (other.get("players") or [])[:64]}
        result["rostered"][w] = {
            pid: (source_player_actual(row, pid), pid in starters if starters else None)
            for pid in map(str, (row.get("players") or [])[:64]) if pid not in contested
        }
        opponents = [
            x
            for x in rows
            if row.get("matchup_id")
            and x is not row
            and x.get("matchup_id") == row["matchup_id"]
        ]
        other = opponents[0] if len(opponents) == 1 else {}
        role, football, submitted = _starters(data, rows, row, w, slots)
        if role and submitted is not None and sum(map(len, role.values())) == len(slots):
            started = {pid: points for group in role.values() for pid, points in group.items() if pid != "0"}
            if not contested.intersection(started):
                starting_totals.update(started)
                starting_weeks += 1
        result["weekly"].append(
            dict(
                **line,
                submitted=submitted,
                opponent=other.get("roster_id"),
                against=_score(other),
                adjusted=row.get("custom_points") is not None,
                by_slot={},
                league_average=(mean(_score(x) for x in rows)
                    if w in result["peer_record"]["weeks"] and len(rows) == len(cohort)
                    and len({x["roster_id"] for x in rows}) == len(rows) else None),
            )
        )
        result["observations"][w] = (rows, row)
        counts = Counter(x.get("roster_id") for x in rows)
        peers = [
            _starters(data, rows, x, w, slots)
            for x in rows
            if x is not row
            and x.get("roster_id") in cohort
            and counts[x["roster_id"]] == 1
        ]
        for index, (kind, values) in enumerate(
            [("slots", role), ("positions", football)]
        ):
            for pos, players in values.items():
                comparable = [
                    sum(p[index][pos].values()) for p in peers if pos in p[index]
                ]
                if kind == "slots":
                    result["weekly"][-1]["by_slot"][pos] = (
                        sum(players.values()), mean(comparable) if comparable else None, len(comparable)
                    )
                stats[kind, pos].append(
                    (
                        sum(players.values()),
                        mean(comparable) if comparable else None,
                        len(comparable),
                    )
                )
                contributors.update({(kind, pos, pid): v for pid, v in players.items()})
    for (kind, pos), values in stats.items():
        leaders = [
            (v, pid) for (k, p, pid), v in contributors.items() if (k, p) == (kind, pos)
        ]
        own = [a for a, _, _ in values]
        paired = [(a, b, c) for a, b, c in values if b is not None]
        result[kind][pos] = dict(
            weeks=len(values),
            points=sum(own),
            average=mean(own),
            deviation=pstdev(own) if len(own) > 1 else None,
            leader=max(leaders),
            compared=len(paired),
            above=sum(a > b for a, b, _ in paired),
            below=sum(a < b for a, b, _ in paired),
            matched=sum(a for a, _, _ in paired),
            peer=sum(b for _, b, _ in paired) if paired else None,
            sizes=sorted({c for _, _, c in paired}),
            share=100 * max(leaders)[0] / sum(own)
            if sum(own) > 0 and min(leaders)[0] >= 0
            else None,
        )
    starting_points = sum(starting_totals.values())
    result["starting_concentration"] = dict(
        weeks=starting_weeks,
        share=100 * sum(sorted(starting_totals.values(), reverse=True)[:3]) / starting_points
        if starting_points > 0 and min(starting_totals.values(), default=0) >= 0 else None,
    )
    return result


def summarize(weeks):
    if not weeks:
        return {}
    return dict(
        low=min(weeks, key=lambda x: x["points"]),
        high=max(weeks, key=lambda x: x["points"]),
        deviation=pstdev([r["points"] for r in weeks]),
        average=mean(r["points"] for r in weeks),
    )


def weekly_members(row, rows):
    """Membership is distinct from permission to start. Never consult today's reserves."""
    members, starters = row.get("players"), row.get("starters")
    if not isinstance(members, list) or not isinstance(starters, list) or not 0 < len(members) <= 64 or not 0 < len(starters) <= 32:
        return None
    people = list(map(str, members))
    active = [str(pid) for pid in starters if str(pid) != "0"]
    if (len(set(people)) != len(people) or len(set(active)) != len(active)
            or set(people) & {"", "0", "None"} or not set(active) <= set(people)):
        return None
    others = {str(pid) for other in rows if other is not row for pid in (other.get("players") or [])[:64]}
    return dict(starters=[(str(pid), source_player_actual(row, str(pid), i)) if str(pid) != "0"
                          else (None, None) for i, pid in enumerate(starters)],
                reserves=[(pid, source_player_actual(row, pid)) for pid in people if pid not in active],
                conflicts=set(people) & others)


def partial_change(data, row, week, listed):
    """Single open same-slot swap. Every other submitted starter stays fixed."""
    from services.weekly_lineups import timestamp, manual_substitutions_supported
    if not listed or not manual_substitutions_supported(data["league"]):
        return
    record, _ = read_week(data, row, week)
    if not record or record["members"] != sorted(map(str, row["players"])):
        return
    slots = starting_slots(data["league"], data)
    if len(slots) != len(listed["starters"]) or any(not pid for pid, _ in listed["starters"]):
        return
    people = record["people"]
    observed = timestamp(record["observed"])
    def possible(pid, role, slot):
        if pid not in people or pid in listed["conflicts"]:
            return False
        assigned, _, positions, kickoff, ref, absence, _ = people[pid]
        return (role == assigned and not absence and ref and observed and timestamp(kickoff)
                and observed < timestamp(kickoff)
                and any(lineup_slot_eligible(pos, slot) for pos in positions))
    changes = [(round(new-old, 2), slot, before, after)
               for slot, (before, old) in zip(slots, listed["starters"])
               if old is not None and possible(before, "Starter", slot)
               for after, new in listed["reserves"]
               if new is not None and new > old and possible(after, "Bench", slot)]
    if changes:
        return max(changes)


def review(data, rid, *, only_week=None):
    result = season_performance(data, rid)
    postseason = dict(result.get("postseason", []))
    if only_week in postseason:
        # A completed playoff leg is not necessarily a complete playoff round.
        entry = data["season_matchups"]["weeks"].get(str(only_week)) or {}
        retained = entry.get("availability") != "available"
        sides = entry.get("retained_rows" if retained else "rows") or []
        result["weeks"] = [dict(week=only_week, points=_score(row), retained=retained)
                           for row in sides if row.get("roster_id") == rid and _score(row) is not None]
        result["peer_record"]["weeks"] = []
        result["playoff_week"] = True
    weeks = result["weeks"]
    result.update(summarize(weeks))
    from src.core.intelligence.lineup_review import lineup_format

    format_ = lineup_format(data["league"])
    best_ball = format_ == "automatic"
    result.update(
        opportunities=[],
        gaps_by_reason=defaultdict(list),
        positions={},
        rostered={},
        automatic=best_ball,
        lineup_format=format_,
    )
    production(data, rid, result)
    for line in weeks:
        w = line["week"]
        if only_week is not None and w != only_week:
            continue
        if w not in result["observations"]:
            result["gaps_by_reason"]["The weekly roster is ambiguous."].append(w)
            continue
        rows, row = result["observations"][w]
        detail = next(x for x in result["weekly"] if x["week"] == w)
        if w in postseason and detail["opponent"] != postseason[w]:
            detail.update(opponent=None, against=None)
        listed = detail["listed"] = weekly_members(row, rows)
        if best_ball:
            continue
        frozen, reason = _pool(data, rows, row, w)
        if listed and listed["conflicts"]:
            frozen, reason = None, "A player appears on two weekly rosters. Only independent results are shown."
        if frozen:
            opportunity, reason = _opportunity(
                data, rows, row, w, frozen, line["points"]
            )
            if opportunity:
                if detail["against"] is None:
                    opportunity.update(flip=False, score=None)
                result["opportunities"].append(opportunity)
        if reason:
            detail["partial"] = partial_change(data, row, w, listed)
            result["gaps_by_reason"][reason].append(w)
    del result["observations"]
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
    alternatives = []
    return dict(
        season=season,
        team=team,
        alternatives=alternatives,
        weeks=weeks,
        official=official_comparison(team, weeks, False),
        slots=archived_slots(data, rid, season, weeks, alternatives),
        **summarize(weeks),
    )


def archived_slots(data, rid, season, weeks, alternatives=None):
    """Use one ordered, verified season section. Compact checkpoints can lose order."""
    from services.history import sleeper_season_cache, history_records
    from src.core.history_context.coverage import readable_buckets

    root = str(data["league"]["league_id"])
    facts = sleeper_season_cache.sections(root, season, ("league", "matchups"))
    league = facts.get("league") or {}
    slots = starting_slots(league)
    if (
        not slots
        or not league.get("scoring_settings")
        or str(league.get("season")) != str(season)
    ):
        return {}
    sources = history_records(
        root, "league_season", season=season, limit=2, allow_partial=True
    )["records"]
    if len(sources) != 1:
        return {}
    source = sources[0]["payload"]
    if (
        not league.get("league_id")
        or str(source.get("sleeper_season_league_id")) != str(league["league_id"])
        or source.get("roster_positions") != league.get("roster_positions")
        or source.get("scoring_settings") != league["scoring_settings"]
    ):
        return {}
    from services.value_archive import restore_lineups
    from services.matchup_projections import _scoring
    back = dict(league=league)
    back["season_matchups"] = dict(league_id=str(league["league_id"]), season=str(season), scoring_fingerprint=_scoring(back))
    if alternatives is not None:
        restore_lineups(back)
    results = defaultdict(list)
    official = {r["week"]: r["points"] for r in weeks}
    for key, rows in readable_buckets(facts, "matchups").items():
        week = int(key)
        if week not in official or len(rows) > 32:
            continue
        selected = [r for r in rows if r.get("roster_id") == rid]
        if len(selected) != 1 or _score(selected[0]) != official[week]:
            continue
        values, _, _ = _starters(
            dict(league=league, season_matchups={}), rows, selected[0], week, slots
        )
        if alternatives is not None and (back["season_matchups"].get("lineup_evidence") or {}).get(str(week)):
            frozen, _ = _pool(back, rows, selected[0], week)
            if frozen:
                alternative, _ = _opportunity(back, rows, selected[0], week, frozen, official[week])
                if alternative:
                    alternatives.append(alternative)
        for slot, scores in values.items():
            results[slot].append(sum(scores.values()))
    return {slot: (mean(values), len(values)) for slot, values in results.items()}
