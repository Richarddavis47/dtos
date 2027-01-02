"""Small, request-scoped joins over prepared league evidence. No fetch or trade generation."""

from collections import Counter
from datetime import datetime, timezone
from statistics import mean

from services.pick_watchlist import watchlist
from services.season_performance import season_performance
from services.standings import standings_order, playoff_position
from services.team_assessment_presentation import positional_display_rows
from src.core.data_platform.pick_quotes import canonical_pick_market, pick_price_text
from src.core.historical_memory.graph import canonical_pick_id
from src.core.intelligence.pick_context import assess_pick_range
from src.core.intelligence.trade_window import discovery_restriction, trade_window_reason
from src.core.valuation.calibration import cached_market_facts
from src.ui.badges import official_ranks


def capital(data, rid):
    result = []
    league_id = str(data["league"]["league_id"])
    for key, pick in sorted(watchlist(data, rid).items()):
        assessed = assess_pick_range(pick, league_id=league_id)
        market = canonical_pick_market(assessed, data.get("market_data") or {})
        result.append(
            dict(
                key=key,
                owned=pick["current_owner_id"] == rid,
                original=pick["original_team"],
                holder=pick["current_owner"],
                movement=pick["watch_change"],
                tier=assessed.get("pick_tier_label") or "Tier not verified",
                slot=assessed.get("exact_slot"),
                value=market.get("normalized_market_price"),
                basis=pick_price_text(market),
                path="/picks/" + canonical_pick_id(*key),
            )
        )
    return result


def rookie_index(players, season, nfl_state):
    """Run once during normal preparation. A class is never rolled forward."""
    if not str(season).isdigit():
        return {}
    year = int(season)
    result = {}
    for pid, row in players.items():
        if (
            not isinstance(row, dict)
            or str(row.get("player_id")) != str(pid)
            or row.get("position") in ("DEF", None)
        ):
            continue
        declared = row.get("rookie_year") or (
            row.get("metadata") if isinstance(row.get("metadata"), dict) else {}
        ).get("rookie_year")
        if (
            not declared
            and str(nfl_state.get("season")) == str(year)
            and row.get("years_exp") == 0
        ):
            declared = year
        if str(declared) == str(year + 1) and row.get("years_exp") not in (None, 0):
            continue
        if str(declared) not in (str(year), str(year + 1)):
            continue
        cohort = result.setdefault(str(declared), [])
        if len(cohort) < 768:
            cohort.append(str(pid))
    return result


def selections(rows):
    """Retain just enough for a draft board. Active picks are not completed history."""
    if not isinstance(rows, list) or len(rows) > 1024:
        return None
    return [
        {
            key: row.get(key)
            for key in (
                "draft_id",
                "round",
                "pick_no",
                "roster_id",
                "player_id",
                "draft_slot",
            )
        }
        for row in rows
        if isinstance(row, dict)
    ]


def draft_room(data, personal, *, include_rookies=True):
    league = data["league"]
    year = int(league["season"])
    drafts = [
        d
        for d in data.get("drafts") or []
        if str(d.get("league_id")) == str(league["league_id"])
        and str(d.get("season")) in {str(year), str(year + 1)}
        and d.get("draft_id")
        and (d.get("settings") or {}).get("player_type") == 1
        and d.get("status") in {"pre_draft", "drafting", "paused", "complete"}
    ]
    pending = [d for d in drafts if d["status"] != "complete"]
    ongoing = [d for d in pending if d["status"] in ("drafting", "paused")]
    candidates = ongoing or pending or drafts
    draft = candidates[0] if len(candidates) == 1 else {}
    status = draft.get("status")
    season = str(draft.get("season") or year)
    did = str(draft.get("draft_id"))
    selected = (data.get("active_draft_selections") or {}).get(did)
    if status == "complete":
        selected = [
            r for r in data.get("draft_picks") or [] if str(r.get("draft_id")) == did
        ]
    chosen = {}
    taken = set()
    conflicts = set()
    for r in (selected or [])[:1024]:
        n = r.get("pick_no")
        pid = str(r.get("player_id") or "")
        if (
            str(r.get("draft_id")) != did
            or not pid
            or type(n) is not int
            or not 1 <= n <= 1024
        ):
            continue
        if n in chosen or pid in taken:
            conflicts.add(n)
            conflicts.update(k for k, v in chosen.items() if v["player_id"] == pid)
        chosen[n] = dict(r, player_id=pid)
        taken.add(pid)
    for n in conflicts:
        chosen.pop(n, None)
    progress = bool(
        status in ("drafting", "paused", "complete")
        and selected is not None
        and len(chosen) == len(selected)
        and set(chosen) == set(range(1, len(chosen) + 1))
    )
    info = dict(
        status=status,
        season=season,
        picks=[chosen[k] for k in sorted(chosen)],
        progress=progress,
        rookies=[],
        reason=None,
        observed=data.get("players_fetched_at"),
        latest_pick_ms=(data.get('draft_last_pick_evidence') or {}).get(did) if progress else None,
    )
    # A league draft confirms selections. It is not a player identity source.
    # Without an upcoming draft, require an explicit class after the season
    # starts. A zero years-of-experience row never rolls into next year.
    if not status or status == "complete":
        season = str(
            int(season) + 1
            if status == "complete"
            or league.get("status") in ("in_season", "post_season", "complete")
            else year
        )
        taken = set()
    info["class_year"] = season
    if not include_rookies:
        return info
    catalog = data.get("players") or {}
    ids = (data.get("rookie_index") or {}).get(season, [])[:768]
    try:
        clock = datetime.fromisoformat(info["observed"].replace("Z", "+00:00"))
        fresh = 0 <= (datetime.now(timezone.utc) - clock).total_seconds() <= 24 * 3600
    except (AttributeError, ValueError, TypeError):
        fresh = False
    if not fresh or not ids:
        info["reason"] = (
            "The next regular update needs to confirm this rookie class in the Sleeper player list."
        )
        return info
    ranks = {asset: i for i, asset in enumerate((personal or {}).get("order", []), 1)}
    facts = cached_market_facts(data.get("market_data") or {}, ids)
    for pid in ids:
        row = catalog.get(pid) or {}
        name = (data.get("sleeper_ranking_names") or {}).get(pid)
        if not row and isinstance(name, (list, tuple)) and len(name) == 2:
            row = dict(player_id=pid, full_name=name[0], position=name[1])
        declared = row.get("rookie_year") or (
            row.get("metadata") if isinstance(row.get("metadata"), dict) else {}
        ).get("rookie_year")
        if season == str(year + 1) and row.get("years_exp") not in (None, 0):
            continue
        if declared and str(declared) != season:
            continue
        if (
            str(row.get("player_id")) != pid
            or pid in taken
            or not row.get("full_name")
            or not row.get("position")
        ):
            continue
        rank = ranks.get("player:" + pid)
        fact = facts.get(pid)
        value = fact.value if fact else None
        info["rookies"].append(
            dict(
                pid=pid,
                detail=pid in catalog,
                name=row["full_name"],
                pos=row["position"],
                team=row.get("team"),
                value=value,
                personal=rank,
                neutral=None,
                pos_rank=None,
            )
        )
    counts = Counter()
    info["rookies"].sort(
        key=lambda r: (r["value"] is None, -(r["value"] or 0), r["name"], r["pid"])
    )
    for index, row in enumerate(info["rookies"], 1):
        if row["value"] is not None:
            counts[row["pos"]] += 1
            row.update(neutral=index, pos_rank=counts[row["pos"]])
    if not info["rookies"]:
        info["reason"] = "No further players have a verified identity for this class."
    return info


def pick_comparison(data, rid):
    """Only compare rounds with one verified owner for each original pick."""
    from services.pick_watchlist import pick_key

    teams = {t["roster_id"] for t in data["teams"]}
    league = data["league"]
    if len(teams) < 2 or len(teams) != (league.get("settings") or {}).get("num_teams"):
        return []
    rounds = {}
    for pick in data.get("pick_ledger") or []:
        key = pick_key(pick)
        if (
            not key
            or key[0] < int(league["season"])
            or pick.get("league_id") not in (None, str(league["league_id"]))
        ):
            continue
        rounds.setdefault(key[:2], {}).setdefault(key[2], set()).add(
            pick.get("current_owner_id")
        )
    result = []
    for (year, rnd), picks in sorted(rounds.items()):
        if set(picks) == teams and all(
            len(ids) == 1 and ids <= teams for ids in picks.values()
        ):
            result.append((year, rnd, sum(rid in ids for ids in picks.values())))
    return result


def present_strength(report):
    peer = report["peer_record"]
    if peer["weeks"]:
        if peer["wins"] > peer["losses"]:
            return "More wins than losses against the field"
        if peer["wins"] < peer["losses"]:
            return "More losses than wins against the field"
        return "Even against the field"
    if report["average"] is not None:
        return f"{report['average']:.2f} points per recorded week"
    return None


def league_context(data, rid):
    league = data["league"]
    teams = {t["roster_id"]: t for t in data["teams"]}
    order = standings_order(data)
    ranks = official_ranks(data) or order["ranks"]
    playoffs = playoff_position(data, order)
    results = {i: season_performance(data, i) for i in teams}
    production = [
        r["average"]
        for r in results.values()
        if not r["missing"] and r["average"] is not None
    ]
    scoring = {}
    if len(production) == len(results) and len(teams) > 1:
        scoring = {
            i: 1 + sum(a > r["average"] for a in production) for i, r in results.items()
        }
    return dict(
        league=league,
        teams=teams,
        team=teams[rid],
        rid=rid,
        ranks=ranks,
        playoffs=playoffs,
        results=results,
        scoring=scoring,
        closed=trade_window_reason(league, data.get("week")),
        discovery_restriction=discovery_restriction(league),
        week=data.get("week"),
    )


def current_strength(data, ctx):
    """Use the canonical assessment without interpreting a saved goal as team strength."""
    from src.core.intelligence import intelligence_orchestrator

    model = intelligence_orchestrator.analyze(
        data, ctx["rid"], include_trade_opportunities=False
    ).front_office_model
    reports = model.reports
    assessment = {}
    for i, report in reports.items():
        diag = report.decision.diagnostics or {}
        verified = (diag.get("evidence") or {}).get("calculation_supported")
        positions = {
            p: row
            for p, row in positional_display_rows(diag).items()
            if row.get("conclusion_state") in ("current", "provisional")
            and (row.get("evidence") or {}).get("calculation_supported", True)
        }
        needs = [p for p, r in positions.items() if r.get("starter_need")]
        depth = [
            p
            for p, r in positions.items()
            if r.get("quality_depth_need") or r.get("resilience_need")
        ]
        surplus = [
            p
            for p, r in positions.items()
            if r.get("surplus_assets") and p not in depth + needs
        ]
        starters = set(diag.get("optimal_ids") or ()) if verified else set()
        team = ctx["teams"][i]
        ages = [
            p["age"]
            for p in team.get("players", [])
            if p["id"] in starters
            and type(p.get("age")) in (int, float)
            and 16 <= p["age"] <= 55
        ]
        assessment[i] = dict(
            window=report.competitive_window,
            present=present_strength(ctx["results"][i]),
            needs=needs,
            depth=depth,
            surplus=surplus,
            positions=positions,
            starters=starters,
            ages=ages,
            points=diag.get("optimal_points") if verified else None,
            state=diag.get("conclusion_state"),
            week=diag.get("week") or ctx["week"],
        )
    from services.season_review import production

    observed = production(data, ctx["rid"], dict(ctx["results"][ctx["rid"]]))
    ctx["slots"] = observed["slots"]
    ctx["starting_concentration"] = observed["starting_concentration"]
    ctx["rounds"] = pick_comparison(data, ctx["rid"])
    ctx["assessment"] = assessment
    return assessment[ctx["rid"]]


def portfolio(data, ctx, personal):
    from src.core.player_ownership import PlayerOwnershipIndex
    from src.ui.player_actions import player_action

    own = ctx["assessment"][ctx["rid"]]
    index = PlayerOwnershipIndex(data)
    candidates = {}
    for i, t in ctx["teams"].items():
        team = ctx["assessment"].get(i)
        if not team:
            continue
        spare = {
            str(r["player_id"]): r.get("recipient_opportunities") or []
            for pos in team["surplus"]
            for r in team["positions"][pos]["surplus_assets"]
        }
        for p in (t.get("players") or [])[:96]:
            pid = str(p["id"])
            pos = p.get("position")
            flags = (personal or {}).get("preferences", {}).get("player:" + pid, {})
            role = None
            if i == ctx["rid"]:
                role = "Starter" if pid in own["starters"] else "Depth"
                if role == "Depth" and pid in spare and not flags.get("protect"):
                    role = "Consider moving"
            elif (
                pid in spare
                and pos in own["needs"] + own["depth"]
                and not flags.get("avoid")
            ):
                role = "Monitor"
            if role:
                candidates[pid] = dict(
                    pid=pid,
                    name=p.get("name") or "Unnamed player",
                    pos=pos,
                    role=role,
                    owner=t.get("team_name"),
                    age=p.get("age"),
                    recipient_opportunities=spare.get(pid, []),
                )
    facts = cached_market_facts(data.get("market_data") or {}, candidates.keys())
    from services.matchup_season import source_player_actual

    observed = {}
    for line in ctx["results"][ctx["rid"]]["weeks"]:
        bucket = data["season_matchups"]["weeks"][str(line["week"])]
        sides = [
            side
            for side in bucket.get("retained_rows" if line["retained"] else "rows")
            or []
            if side.get("roster_id") == ctx["rid"]
        ]
        if len(sides) != 1:
            continue
        side = sides[0]
        for pid in map(str, (side.get("players") or [])[:64]):
            score = source_player_actual(side, pid)
            if score is not None:
                observed.setdefault(pid, {})[line["week"]] = score
    for pid, row in candidates.items():
        fact = facts.get(pid)
        row["value"] = fact.value if fact else None
        row["action"] = None
        if not ctx["discovery_restriction"] and row["role"] in ("Consider moving", "Monitor"):
            action = player_action(index.resolve(pid, ctx["rid"]), pid, ctx["rid"])
            if action[0]:
                row["action"] = action
    ordered = sorted(
        candidates.values(),
        key=lambda r: (r["value"] is None, -(r["value"] or 0), r["name"]),
    )
    held = [r for r in ordered if r["role"] != "Monitor"]
    for row in held:
        scores = observed.get(row["pid"], {})
        if not scores:
            continue
        row["production"] = dict(total=sum(scores.values()), weeks=len(scores))
        if len(scores) < 3 or row["value"] is None:
            continue
        for peer in held:
            other = observed.get(peer["pid"], {})
            if (
                peer["pos"] == row["pos"]
                and peer["value"] is not None
                and peer["value"] > row["value"]
                and scores.keys() == other.keys()
                and sum(scores.values()) > sum(other.values())
            ):
                row["outproduced"] = peer["name"]
                break
    prices = [r["value"] for r in held if r["value"] is not None]
    return dict(
        assets=ordered,
        priced=len(prices),
        held=len(held),
        concentration=round(100 * sum(prices[:3]) / sum(prices))
        if len(prices) >= 4 and sum(prices) > 0
        else None,
        mean_age=mean(own["ages"]) if own["ages"] else None,
    )
