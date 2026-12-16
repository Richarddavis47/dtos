"""Read-only outcomes for one completed trade over the existing Sleeper graph."""

from collections import Counter, defaultdict

from services.manager_seasons import current_quotes, predecessor_data, trade_periods
from services.matchup_season import source_player_actual, starter_ids
from services.season_review import _score, label
from services.franchise_value import instant
from src.core.gm_behavioral_intelligence.diagnostics import _movement_evidence
from src.core.history_context.timestamps import canonical_utc_timestamp
from src.core.intelligence.lineup_review import manual_substitutions_supported
from src.core.trade_intelligence.lineup import optimal_legal_lineup

REVIEW_ASSETS = 32
REVIEW_PACKAGES = 6
REVIEW_WEEKS = 4
COMPLETED = {"complete", "completed"}


def _asset_id(kind, asset):
    return "DTOS-P-" + asset if kind == "player" else asset


def current_prices(data, league_id, ids):
    """Canonical current prices only. Exercised picks cannot use a round quote."""
    from datetime import datetime, timezone
    from src.core.data_platform.pick_quotes import canonical_pick_market
    from src.core.intelligence.pick_context import assess_pick_range
    from services.franchise_value import market_times, point
    from services.pick_watchlist import pick_key

    prices = current_quotes(data, league_id, ids)
    league = data.get("league") or {}
    if str(league.get("league_id")) != league_id or not str(league.get("season")).isdigit():
        return prices
    ledger = data.get("pick_ledger") or []
    if len(ledger) > 2048:
        return prices
    picks = defaultdict(list)
    for row in ledger:
        key = pick_key(row) if isinstance(row, dict) else None
        if key and row.get("league_id") in (None, league_id):
            picks[f"PICK-{key[0]}-R{key[1]}-ORIG{key[2]}"].append(row)
    for asset in ids:
        rows = picks.get(asset, [])
        if len(rows) == 1:
            row = rows[0]
            year = pick_key(row)[0]
            if year > int(league["season"]) and not row.get("exercised"):
                quote = canonical_pick_market(assess_pick_range(row, league_id=league_id),
                                              data.get("market_data") or {})
                raw = quote.get("quote") or {}
                prices[asset] = point(quote["normalized_market_price"], raw.get("provider"),
                                      [market_times(raw)] if raw else [], datetime.now(timezone.utc))
    return prices


def _endpoints(graph, model, owner, branches, budget):
    """Carry an entire admitted receipt set through a later exclusive exchange.

    A return outside the starting set remains shared even when its other
    consideration cannot be priced. No later package is allocated by player.
    """
    endpoints, gaps, hops = {}, [], []
    visited = set()
    # Keep source-qualified package IDs. Sibling receipts can share one package.
    from collections import deque

    queue = deque([(model, branches)])
    while queue:
        view, assets = queue.popleft()
        packages = {p["trade_id"]: p for p in view.get("next_exchanges") or ()}
        groups = defaultdict(list)
        for branch in assets:
            follow = (branch.get("next_exchange") or {}).get("trade_id")
            if follow in packages:
                groups[follow].append(branch)
                continue
            end = branch.get("converted_asset") or branch.get("current_owner_observation") or {}
            asset = end.get("player_id") or branch["asset_id"]
            # A current observation alone cannot turn a release and return into
            # uninterrupted holding credit. Contradictory or unclear trails stop.
            moved_on = any(owner in e.get("from", ())
                           for e in branch.get("events") or ()
                           if e.get("type") != "pick_exercise")
            if moved_on or branch.get("limitations"):
                gaps.append(f"{branch['label']}: later ownership needs more evidence.")
                continue
            if end.get("current_observed_owner") == owner and end.get("as_of"):
                if asset in endpoints:
                    gaps.append("Two paths reached the same retained asset. It is counted once.")
                endpoints[asset] = {
                    "id": asset, "label": end.get("name") or branch["label"],
                    "as_of": end["as_of"], "url": end.get("url") or branch["url"],
                }
            else:
                gaps.append(f"{branch['label']}: current holding could not be verified.")
        for key, followed in groups.items():
            if key in visited:
                gaps.append("A downstream package was already reached. Its return is counted once.")
                continue
            visited.add(key)
            package = packages[key]
            tracked_outgoing = {r["outgoing_asset_id"] for r in package["followed_branches"]
                                if r["recipient_id"] == owner
                                and any(b["asset_id"] == r["asset_id"] for b in followed)}
            out = {m["asset_id"] for m in package["movements"] if m["sender"]["id"] == owner}
            incoming = {m["asset_id"] for m in package["movements"]
                        if m["receiver"]["id"] == owner and m["kind"] != "faab"}
            exclusive = (package["complete"] and out and out == tracked_outgoing and incoming
                         and all(m["kind"] != "faab" for m in package["movements"]
                                 if owner in (m["sender"]["id"], m["receiver"]["id"])))
            hops.append({"url": package["url"], "date": package["occurred_at"],
                         "sent": [m["label"] for m in package["movements"] if m["sender"]["id"] == owner],
                         "received": [m["label"] for m in package["movements"] if m["receiver"]["id"] == owner],
                         "exclusive": bool(exclusive)})
            if not exclusive:
                gaps.append("A later return belongs to a shared or incomplete package.")
                continue
            if len(budget) >= REVIEW_PACKAGES:
                gaps.append("The review reached its limit. Open the later trade to continue.")
                continue
            budget.add(key)
            later = graph.trade_timeline(key)
            related = [b for b in (later or {}).get("branches", ()) if b["asset_id"] in incoming
                       and [p["id"] for p in b["received_by"]] == [owner]]
            if len(related) != len(incoming) or len(related) > REVIEW_ASSETS or later.get("generation") != model.get("generation"):
                gaps.append("The later package could not be joined to the same source evidence.")
                continue
            queue.append((later, related))
    return list(endpoints.values()), list(dict.fromkeys(gaps)), hops


def _trade_rows(data, source, year, roster):
    """One selected scoring context, using the usual season-result admission."""
    from services.season_performance import season_performance
    from src.core.history_context.coverage import readable_buckets

    league = data.get("league") or {}
    if str(league.get("season")) == str(year) and str(league.get("league_id")) == source:
        view = season_performance(data, roster)
        prepared = data.get("season_matchups") or {}
        rows = {line["week"]: prepared["weeks"][str(line["week"])].get(
            "retained_rows" if line["retained"] else "rows") or [] for line in view["weeks"]}
        return data, rows, view["expected_weeks"]
    prior = predecessor_data(data, year)
    historical = prior.get("league") or {}
    settings = historical.get("settings") or {}
    start, end = settings.get("start_week", 1), settings.get("playoff_week_start")
    if (str(historical.get("league_id")) != source or historical.get("status") != "complete"
            or not historical.get("scoring_settings") or type(start) is not int
            or type(end) is not int or not 1 <= start < end <= 19):
        return {}, {}, []
    weeks = list(range(start, end))
    buckets = readable_buckets(prior, "matchups")
    return prior, {w: buckets.get(str(w), []) for w in weeks}, weeks


def _points(row, pid):
    starters = starter_ids(row)
    if starters.count(pid) > 1:
        return None
    return source_player_actual(row, pid, starters.index(pid) if pid in starters else None)


def _matched_production(rows, after_week, sent, received, expected_weeks=None):
    if type(after_week) is not int or not sent or not received:
        return None
    population = set(sent) | set(received)
    sample = []
    expected = [week for week in sorted(expected_weeks or rows) if week > after_week][:REVIEW_WEEKS]
    for week in expected:
        group = rows.get(week) or []
        if not 1 <= len(group) <= 32:
            continue
        points = {}
        for row in group:
            ids = Counter(map(str, row.get("players") or []))
            for pid in ids.keys() & population:
                points[pid] = None if ids[pid] != 1 or pid in points else _points(row, pid)
        if any(points.get(pid) is None for pid in population):
            continue
        sample.append({"week": week, "sent": round(sum(points[p] for p in sent), 2),
                       "received": round(sum(points[p] for p in received), 2)})
    if not sample:
        return None
    return {"weeks": sample, "expected": expected,
            "sent": round(sum(row["sent"] for row in sample), 2),
            "received": round(sum(row["received"] for row in sample), 2)}


def _trade_window_isolated(data, dossier, roster_ids, through, last_lock):
    """Require observed source buckets and rule out other effects through lock."""
    from src.core.history_context.transaction_periods import admitted_metadata

    league = data["league"]
    week = dossier["week"]
    clock = _completed_at(dossier)
    if not clock or type(week) is not int or not 0 <= week < through <= 18 or not last_lock:
        return False
    evidence = admitted_metadata(data, league["league_id"], league["season"]).get("periods") or {}
    buckets = data.get("season_transactions") or {}
    matched_root = False
    for w in range(week, through + 1):
        rows = buckets.get(str(w))
        observation = evidence.get(str(w)) or {}
        if (not isinstance(rows, list) or len(rows) > 512
                or observation.get("state") not in {"observed", "observed_empty"}
                or not observation.get("retrieved_at") or instant(observation["retrieved_at"]) < last_lock):
            return False
        for row in rows:
            if not isinstance(row, dict) or str(row.get("league_id") or league["league_id"]) != str(league["league_id"]):
                return False
            status = str(row.get("status") or "").casefold()
            if status in {"pending", "failed", "failure", "rejected", "cancelled", "canceled"}:
                continue
            sides = {str(r) for r in row.get("roster_ids") or ()}
            for field in ("adds", "drops"):
                changes = row.get(field) or {}
                if not isinstance(changes, dict):
                    return False
                sides.update(map(str, changes.values()))
            if not sides & roster_ids:
                continue
            when = instant(canonical_utc_timestamp(row.get("status_updated")))
            if str(row.get("transaction_id")) == str(dossier.get("transaction_id")):
                root = dossier["raw_transaction"]
                if (status not in COMPLETED or when != clock or matched_root
                        or any(row.get(field) != root.get(field) for field in ("type", "adds", "drops", "draft_picks", "waiver_budget"))):
                    return False
                matched_root = True
            elif when is None or clock <= when <= last_lock:
                return False
    return matched_root


def _completed_at(dossier):
    raw = dossier.get("raw_transaction") or {}
    return instant(canonical_utc_timestamp(raw.get("status_updated")))


def historical_lineups(data, dossier, group, week, roster_ids, movements):
    """Replay one complete week using the recorded legal pool and Sleeper results."""
    from services.matchup_projections import starting_slots
    from services.weekly_lineups import read_week

    league = data.get("league") or {}
    if not manual_substitutions_supported(league):
        return {}, "This format does not establish manual lineup decisions."
    if not data.get("season_matchups") or not 1 <= len(group) <= 32:
        return {}, "Both pre-kickoff rosters and official scores are needed."
    slots = starting_slots(league, data)
    if not 1 <= len(slots) <= 14 or len(roster_ids) != 2:
        return {}, "This lineup or multi-team package cannot be replayed."
    rosters = defaultdict(list)
    memberships = Counter()
    for row in group:
        rosters[str(row.get("roster_id"))].append(row)
        memberships.update(map(str, row.get("players") or []))
    pools, official, clocks = {}, {}, []
    traded = {asset for kind, asset, *_ in movements if kind == "player"}
    if not traded or any(kind != "player" for kind, *_ in movements):
        return {}, "The lineup replay needs a complete player-only trade."
    for roster in sorted(roster_ids):
        if len(rosters[roster]) != 1:
            return {}, "The recorded rosters could not be matched."
        row = rosters[roster][0]
        members = list(map(str, row.get("players") or ()))
        if len(members) > 64 or any(memberships[pid] != 1 for pid in members):
            return {}, "The weekly rosters have ambiguous player membership."
        receipt, pool = read_week(data, row, week)
        if not receipt or not pool or set(members) != set(pool["players"]) | set(pool["excluded"]):
            return {}, "Complete compatible pre-kickoff eligibility was not saved for both teams."
        decision_at = _completed_at(dossier)
        observed_at = instant(receipt.get("observed"))
        if not decision_at or not observed_at or observed_at <= decision_at:
            return {}, "The saved lineup observation does not follow the trade."
        starters = starter_ids(row)
        subtotal = [_points(row, pid) for pid in starters]
        score = _score(row)
        if (len(starters) != len(slots) or len(set(starters)) != len(slots)
                or not set(starters) <= pool["players"].keys() or row.get("custom_points") is not None
                or score is None or any(v is None for v in subtotal) or abs(sum(subtotal)-score) > .011):
            return {}, "The official starter totals cannot be reconciled without a scoring adjustment."
        result = {}
        for pid, (positions, _, position) in pool["players"].items():
            value = _points(row, pid)
            kickoff = instant(receipt["people"][pid][3])
            if value is None or not kickoff:
                return {}, "An eligible player is missing an actual score or verified lock time."
            clocks.append(kickoff)
            result[pid] = {"id": pid, "position": position, "fantasy_positions": positions,
                           "name": label(data, pid), "projected_points": value}
        pools[roster], official[roster] = result, score
    if not clocks or not _trade_window_isolated(data, dossier, roster_ids, week, max(clocks)):
        return {}, "The records do not isolate this trade from other moves through kickoff."
    if any(asset not in pools[receiver] or asset in pools[sender]
           for _, asset, sender, receiver, _ in movements):
        return {}, "A traded player’s roster or eligibility does not support reversing this move."
    outcome = {}
    for roster, pool in pools.items():
        removed = {asset for _, asset, _, receiver, _ in movements if receiver == roster}
        restored = {asset: pools[receiver][asset] for _, asset, sender, receiver, _ in movements if sender == roster}
        if len(restored) != len(removed):
            return {}, "Reversing the trade could change roster capacity."
        original = {**{pid: player for pid, player in pool.items() if pid not in removed}, **restored}
        actual = optimal_legal_lineup(pool.values(), slots)
        kept = optimal_legal_lineup(original.values(), slots)
        if not actual.available or not kept.available:
            return {}, "A legal starting lineup could not be filled on both sides."
        outcome[roster] = {"week": week, "official": official[roster], "actual_optimal": actual.projected_points,
                           "kept_optimal": kept.projected_points,
                           "change": round(kept.projected_points - actual.projected_points, 2),
                           "actual_slots": actual.entries, "kept_slots": kept.entries}
    for roster, item in outcome.items():
        row = rosters[roster][0]
        matchup = row.get("matchup_id")
        opponents = [r for r in group if matchup not in (None, "") and r.get("matchup_id") == matchup
                     and str(r.get("roster_id")) != roster]
        other = opponents[0] if len(opponents) == 1 else {}
        opponent_score = _score(other)
        opponent = str(other.get("roster_id") or "")
        if opponent_score is not None:
            alternative = outcome[opponent]["kept_optimal"] if opponent in outcome else opponent_score
            recorded = round(item["official"] - opponent_score, 2)
            possible = round(item["kept_optimal"] - alternative, 2)
            item["matchup"] = {"margin": recorded, "possible_margin": possible,
                               "changed": (recorded > 0, recorded < 0) != (possible > 0, possible < 0)}
    return outcome, None


def _with_archived_lineup(data, week):
    from services.matchup_projections import _scoring
    from services.value_archive import restore_lineups

    league = data["league"]
    prior = {**data, "season_matchups": {"league_id": str(league["league_id"]), "season": str(league["season"]),
                                       "scoring_fingerprint": _scoring(data)}}
    restore_lineups(prior, week=week)
    return prior


def review_trade(graph, data, dossier, timeline, *, include_lineup=False):
    """Bounded read on the existing detail path, with independent evidence levels."""
    raw = dossier.get("raw_transaction") or {}
    party_ids, movements, complete, categories = _movement_evidence(raw)
    participants = timeline.get("participants") or []
    if (not participants or len(participants) > 8
            or len(timeline.get("branches") or ()) > REVIEW_ASSETS or len(movements) > REVIEW_ASSETS):
        return {"reason": "Open individual assets for this large trade. Whole-package hindsight is withheld."}
    source = str(dossier["source"]["source_league_id"])
    scope, rows, weeks = _trade_rows(data, source, dossier["season"], int(party_ids[0])) if party_ids else ({}, {}, [])
    completed = str(raw.get("status") or "").casefold() in COMPLETED and not raw.get("history_transaction_conflict")
    safe_package = complete and completed
    safe_players = completed and categories.get("player") is True
    periods = trade_periods(data, timeline, dossier["transaction_id"], prepared=scope) if safe_players else {}
    next_week = next((w for w in weeks if type(dossier["week"]) is int and w > dossier["week"]), None)
    lineups, reason = {}, None
    if include_lineup:
        if not safe_package or source != str((scope.get("league") or {}).get("league_id")) or next_week not in rows:
            reason = "The original trade or its next completed regular-season week could not be verified."
        else:
            evidence = scope if scope is data else _with_archived_lineup(scope, next_week)
            lineups, reason = historical_lineups(evidence, dossier, rows[next_week], next_week, set(party_ids), movements)
    output, budget = [], set()
    for party in participants:
        owner = party["id"]
        rid = owner.rsplit(":", 1)[-1]
        sent = [_asset_id(k, a) for k, a, out, _, _ in movements if k != "faab" and out == rid]
        received = [_asset_id(k, a) for k, a, _, into, _ in movements if k != "faab" and into == rid]
        branches = [b for b in timeline["branches"] if [v["id"] for v in b["received_by"]] == [owner]]
        held, gaps, hops = _endpoints(graph, timeline, owner, branches, budget) if safe_package else (
            [], ["The exact original consideration has a gap or conflict."], [])
        if set(received) != {b["asset_id"] for b in branches}:
            gaps.append("Some receipts could not be followed.")
        if any(k == "faab" and rid in (out, into) for k, _, out, into, _ in movements):
            gaps.append("This side also exchanged FAAB. The asset totals exclude waiver budget.")
        prices = current_prices(data, graph.league_id, set(sent) | {p["id"] for p in held})
        for endpoint in held:
            endpoint["price"] = prices.get(endpoint["id"])
        for asset in sent:
            if asset.startswith("PICK-") and (graph.pick_dossier(asset) or {}).get("exercised"):
                prices.pop(asset, None)
        given = [{"id": asset, "name": graph.asset_label(asset, dossier["season"]), "price": prices.get(asset)}
                 for asset in sent]
        retained = sum(p["price"] for p in held) if held and all(p["price"] is not None for p in held) else None
        kept = sum(p["price"] for p in given) if given and all(p["price"] is not None for p in given) else None
        output.append({
            "party": party, "held": held, "sent": given, "gaps": gaps, "hops": hops,
            "retained_subtotal": retained, "kept_subtotal": kept,
            "net": round(retained-kept, 2) if not gaps and retained is not None and kept is not None else None,
            "production": _matched_production(rows, dossier["week"],
                                              [a[7:] for a in sent if a.startswith("DTOS-P-")],
                                              [a[7:] for a in received if a.startswith("DTOS-P-")],
                                              expected_weeks=weeks) if safe_players else None,
            "direct": [{"name": graph.asset_label(a, dossier["season"]), **periods[a, owner]}
                       for a in received if (a, owner) in periods],
            "lineup": lineups.get(rid),
        })
    return {"sides": output, "season": dossier["season"], "week": dossier["week"],
            "lineup_requested": include_lineup, "lineup_reason": reason}
