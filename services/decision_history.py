"""Decision views over the existing franchise ledger and measured acquisitions."""

from collections import Counter, defaultdict

from services.franchise_timeline import franchise_timeline
from services.manager_seasons import predecessor_data, season_sample
from services.trade_hindsight import _points, current_prices
from src.core.history_context.assets import future_pick_id
from src.core.history_context.timestamps import canonical_utc_timestamp
from services.franchise_value import instant

KINDS = {"trade": "Trades", "draft selection": "Draft selections", "waiver": "Waivers",
         "free_agent": "Free-agent additions", "drop": "Drops", "lineup": "Lineup decisions"}


def nearby_rookies(selection, picks, draft):
    """Identify alternatives only in a verified standard, restricted-to-rookies draft."""
    settings = draft.get("settings") or {}
    if (draft.get("status") != "complete" or draft.get("type") not in {"linear", "snake"}
            or settings.get("player_type") != 1
            or any(settings.get(key) for key in ("keeper", "keepers", "keeper_count", "max_keepers"))
            or not 1 <= len(picks) <= 1024
            or any(p.get("is_keeper") not in (None, False, 0) for p in picks)):
        return None
    order = [p.get("pick_no") for p in picks]
    players = [str(p.get("player_id") or "") for p in picks]
    if (any(type(n) is not int or n < 1 for n in order)
            or len(set(order)) != len(picks) or len(set(players)) != len(picks) or "" in players):
        return None
    slot = selection.get("pick_no")
    if (type(slot) is not int or set(range(1, slot + 1)) - set(order)
            or not any(p["pick_no"] == slot and str(p["player_id"]) == str(selection["player_id"]) for p in picks)):
        return None
    next_picks = sorted((p for p in picks if p["pick_no"] > slot), key=lambda p: p["pick_no"])
    # A later actual selection proves the player was unselected. A gap in the
    # selection order could conceal an eligibility exception or duplicate.
    result = []
    for pick in next_picks[:4]:
        if pick["pick_no"] != slot + len(result) + 1:
            break
        result.append(pick)
    return result


def _rows(data, rid, historical):
    from services.trade_hindsight import _trade_rows

    league = data.get("league") or {}
    if historical:
        from src.core.history_context.coverage import readable_buckets

        settings = league.get("settings") or {}
        start, end = settings.get("start_week", 1), settings.get("playoff_week_start")
        if (league.get("status") != "complete" or not league.get("scoring_settings")
                or type(start) is not int or type(end) is not int or not 1 <= start < end <= 19):
            return {}
        buckets = readable_buckets(data, "matchups")
        return {w: buckets.get(str(w), []) for w in range(start, end)}
    _, rows, _ = _trade_rows(data, str(league.get("league_id")), int(league["season"]), rid)
    return rows


def _week_scores(rows, ids, week):
    values = {}
    group = rows.get(week) or []
    if not 1 <= len(group) <= 32:
        return values
    for row in group:
        members = Counter(map(str, row.get("players") or []))
        for pid in members.keys() & ids:
            points = _points(row, pid) if members[pid] == 1 and pid not in values else None
            values[pid] = (points, row.get("roster_id"))
    return values


def _draft_review(event, data, graph, rows, sampled, prices):
    from services.season_review import label

    pid = event.get("selection_player_id")
    draft_id = event.get("draft_id")
    drafts = [d for d in data.get("drafts") or [] if str(d.get("draft_id")) == draft_id]
    picks = [p for p in data.get("draft_picks") or [] if str(p.get("draft_id")) == draft_id]
    originals = [p for p in picks[:1024]
                 if str(p.get("player_id")) == pid and p.get("pick_no") == event.get("selection_number")]
    exact = (event.get("assets") or [{}])[0].get("id")
    current = graph.current_asset_observation("DTOS-P-" + pid) if pid else {}
    holder = current.get("current_observed_owner_name")
    if len(originals) != 1 or len(drafts) != 1:
        return dict(holder=holder, price=prices.get("DTOS-P-" + pid), alternatives=None,
                    limitation="The original draft settings or full selection sequence could not be verified.")
    original = originals[0]
    converted = future_pick_id(original, event["season"], selection=True)
    if exact and converted and converted != exact:
        return dict(holder=holder, price=prices.get("DTOS-P-" + pid), alternatives=None,
                    limitation="The exact draft-pick identity has conflicting records.")
    later = nearby_rookies(original, picks, drafts[0])
    alternatives = None
    if later is not None:
        alternatives = []
        for option in later:
            other = str(option["player_id"])
            weeks = []
            # The measured acquisition provides the already admitted post-draft boundary.
            for week in (sampled or {}).get("observed_weeks", ()):
                found = _week_scores(rows, {pid, other}, week)
                a, b = found.get(pid, (None,))[0], found.get(other, (None,))[0]
                if a is not None and b is not None:
                    weeks.append((week, a, b))
            alternatives.append({"name": label(data, other), "id": other, "slot": option["pick_no"],
                                 "weeks": [w for w, _, _ in weeks],
                                 "selected_points": round(sum(a for _, a, _ in weeks), 2) if weeks else None,
                                 "points": round(sum(b for _, _, b in weeks), 2) if weeks else None})
    return dict(holder=holder, price=prices.get("DTOS-P-" + pid), alternatives=alternatives,
                limitation="Later picks use the same verified scoring weeks where available. Draft-day forecasts and preferences remain unknown."
                if alternatives else "The format or recorded sequence does not establish which later players were eligible choices.")


def _drop_review(event, rid, rows, data):
    from services.season_review import label

    week = event.get("week")
    dropped = {str(a["id"]) for a in event.get("assets") or ()
               if a["kind"] == "player" and a.get("sent_by") == str(rid) and not a.get("received_by")}
    if not dropped or type(week) is not int:
        return []
    teams = {str(t.get("roster_id")): t.get("team_name") for t in data.get("teams") or ()}
    seen = defaultdict(list)
    returned = set()
    for later in range(week + 1, week + 4):
        for pid, (points, owner) in _week_scores(rows, dropped, later).items():
            if str(owner) == str(rid):
                returned.add(pid)
            elif points is not None and str(owner) in teams and pid not in returned:
                seen[pid].append({"week": later, "points": points, "franchise": teams[str(owner)]})
    return [{"name": label(data, pid), "weeks": sample} for pid, sample in seen.items()]


def _later_move(graph, event, rid, pid):
    """Find one observed disposition without awarding this asset the whole return."""
    from src.core.gm_behavioral_intelligence.diagnostics import _movement_evidence

    end = (event.get("draft_bounds") or [None])[-1] if event.get("selection_player_id") else event.get("occurred_at")
    start = instant(canonical_utc_timestamp(end))
    if start is None:
        return None
    franchise = f"{graph.league_id}:franchise:{rid}"
    asset = "DTOS-P-" + pid
    rows = graph.events(asset_id=asset)
    if len(rows) > 128:
        return None
    departures = []
    for row in rows:
        if (row.get("event_status") not in {"complete", "completed"}
                or franchise != row.get("from_franchise_id")):
            continue
        when = instant(canonical_utc_timestamp(row.get("occurred_at")))
        if not when:
            return None
        if when > start:
            departures.append((when, row))
    departures.sort(key=lambda pair: pair[0])
    if not departures or len(departures) > 1 and departures[0][0] == departures[1][0]:
        return None
    _, row = departures[0]
    result = {"date": row["occurred_at"], "player": graph.asset_label(asset, event["season"]),
              "type": "released", "other_receipts": [], "url": None, "shared": False}
    parent = row.get("parent_id") or ""
    if not parent.startswith("TRADE-"):
        return result if not row.get("to_franchise_id") else None
    trade = graph.trade_dossier(parent)
    if not trade or trade["status"] not in {"complete", "completed"}:
        return None
    _, moved, complete, _ = _movement_evidence(trade["raw_transaction"])
    if not complete or ("player", pid, str(rid)) not in {(k, a, s) for k, a, s, _, _ in moved}:
        return None
    result.update(type="traded", url="/trades/history/" + trade["transaction_id"],
                  shared=sum(sender == str(rid) for _, _, sender, _, _ in moved) > 1)
    for kind, key, _, receiver, amount in moved:
        if receiver != str(rid):
            continue
        asset_id = "DTOS-P-" + key if kind == "player" else key
        result["other_receipts"].append(f"{amount:g} FAAB" if kind == "faab"
                                        else graph.asset_label(asset_id, trade["season"]))
    return result


def coaching_finding(sample):
    """One bounded, fully role-measured set of successful and empty outcomes."""
    moves = sample.get("moves") or []
    candidates = [m for m in moves if m["kind"] in {"waiver", "free_agent"}]
    measured = [(m, p) for m in candidates for p in m["players"]
                if p["weeks"] and p["tracked"] == p["weeks"]]
    if len(measured) < 3:
        return None
    contributors = sum(p["starts"] > 0 for _, p in measured)
    if not contributors:
        return None
    ordered = sorted(measured, key=lambda item: (-item[1]["starts"], -item[1]["starter_points"]))
    return {"season": sample["season"], "covered": len(measured),
            "observed": sum(len(m["players"]) for m in candidates),
            "contributors": contributors, "without_start": len(measured)-contributors,
            "starts": sum(p["starts"] for _, p in measured),
            "points": round(sum(p["starter_points"] for _, p in measured), 2),
            "evidence": [{"id": p["id"], "name": p["name"], "starts": p["starts"],
                          "week": m["week"]} for m, p in ordered[:3]],
            "action": "Review which additions became starters before using waiver budget on similar roster needs."}


def lineup_decision(data, rid, seasons, week):
    """Select only a completed week in the chosen source season."""
    from services.season_performance import season_performance
    from services.season_review import archived_review, archives, review

    if len(seasons) != 1:
        return [], None, None
    season = seasons[0]
    current = data["league"]["season"]
    prior = None
    if str(season) == str(current):
        facts = season_performance(data, rid)
        weeks = {row["week"]: False for row in facts["weeks"]}
        weeks.update({number: True for number, _ in facts.get("postseason", ())})
    elif season in archives(data):
        prior = archived_review(data, rid, season)
        weeks = {row["week"]: False for row in prior["weeks"]}
    else:
        return [], None, None
    options = sorted(weeks.items(), reverse=True)
    selected = week if week in weeks else options[0][0] if week is None and options else None
    if selected is None:
        return options, None, None
    if prior is not None:
        result = {"weekly": [row for row in prior["weeks"] if row["week"] == selected],
                  "opportunities": [row for row in prior["alternatives"] if row["week"] == selected]}
    else:
        result = review(data, rid, only_week=selected)
    return options, selected, result


def decision_history(graph, data, rid, *, seasons, kind, asset, page, week=None):
    league = data["league"]
    year = int(league["season"])
    generation = graph.store.dataset_version(graph.league_id)
    selected = seasons or (year,)
    view = franchise_timeline(graph, rid, page=page, per_page=10,
                             decision_filter={"seasons": selected, "kind": kind, "asset": asset})
    # Analyze explicit destination results, not the entire retained league.
    # Only the selected recent seasons are borrowed one at a time.
    review_years = set() if kind == "lineup" else set(selected)
    insights, samples = [], []
    current_ids = {"DTOS-P-" + event["selection_player_id"]
                   for event in view["events"] if event.get("selection_player_id")}
    prices = current_prices(data, graph.league_id, current_ids)
    for season in sorted(review_years, reverse=True)[:3]:
        historical = season != year
        scope = predecessor_data(data, season) if historical else data
        if not scope:
            continue
        sample = season_sample(scope, rid, historical=historical)
        moves = sample.get("moves") or []
        rows = None
        for event in view["events"]:
            if (event["season"] != season or str(event["source_league_id"]) != str(scope["league"]["league_id"])
                    or event["attribution"] != "source-linked roster-slot continuity"):
                continue
            pid = event.get("selection_player_id")
            matched = [m for m in moves
                       if (m.get("source") == event["id"] if not pid else
                           m["kind"] == "rookie" and m["draft"] == event.get("draft_id")
                           and any(p["id"] == pid for p in m["players"]))]
            if len(matched) == 1:
                event["production"] = [p for p in matched[0]["players"] if p["weeks"]]
            if event.get("decision_kind", event["kind"]) in {"draft selection", "waiver", "free_agent"}:
                ids = [pid] if pid else [str(a["id"]) for a in event["assets"]
                                         if a["kind"] == "player" and a.get("received_by") == str(rid)]
                event["later_moves"] = [move for p in ids[:4] if (move := _later_move(graph, event, rid, p))]
            if pid or event.get("decision_kind") == "drop":
                if rows is None:
                    rows = _rows(scope, rid, historical)
                if pid:
                    draft_sample = (event.get("production") or [None])[0]
                    event["draft_review"] = _draft_review(event, scope, graph, rows, draft_sample, prices)
                else:
                    event["after_drop"] = _drop_review(event, rid, rows, scope)
        if sample:
            samples.append({"season": season, "weeks": sample["weeks"], "groups": sample["groups"]})
        if learning := coaching_finding(sample):
            insights.append(learning)
    view.update(selected=selected, category=kind, asset=asset, roster=rid,
                current_season=year, league=league.get("name") or "Selected league",
                league_id=graph.league_id,
                asset_name=graph.asset_label(asset if asset.startswith("PICK-") else "DTOS-P-" + asset, year)
                if asset else None,
                franchises=[{"roster_id": t["roster_id"],
                             "name": t.get("team_name") or t.get("owner") or "Unnamed franchise"}
                            for t in data["teams"]],
                team=next((t.get("team_name") or t.get("owner") for t in data["teams"]
                           if t["roster_id"] == rid), None) or "Selected franchise",
                insights=insights, samples=samples, week=week)
    if kind == "lineup":
        weeks, selected_week, result = lineup_decision(data, rid, selected, week)
        view.update(events=[], total=0, page=1, pages=1, lineup=result, lineup_weeks=weeks, week=selected_week)
    view["stable_source"] &= generation == graph.store.dataset_version(graph.league_id)
    return view
