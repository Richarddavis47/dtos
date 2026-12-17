"""Join published football evidence into an editable, advisory offseason plan."""

from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from urllib.parse import urlencode

from services import value_archive
from services.franchise_value import comparable, compatible, instant, measure
from services.outlook_structure import future_pick_inventory, roster_facts, structural_outlook
from services.playoff_readiness import playoff_week
from services.trade_capital_inventory import inventory_baseline
from services.value_movement import reconcile, recorded_moves
from src.core.intelligence.league_clock import saved_week
from src.core.intelligence.lineup_review import lineup_format
from src.core.intelligence.scenario_impact import reserve_check, space
from src.core.intelligence.trade_window import planning_window
from src.core.player_ownership import PlayerOwnershipIndex
from src.ui.player_actions import player_action

PLAN = "/front-offices/planning?view=plan"
SCENARIO = "/front-offices/scenarios"
PLAN_DRAFT = "/front-offices/planning?view=draft"
POSITION_LABELS = {"SUPER_FLEX": "Superflex", "REC_FLEX": "Receiver FLEX", "IDP_FLEX": "IDP FLEX"}


def pos_name(pos):
    return POSITION_LABELS.get(pos, pos)


def player_key(pid):
    return "player:" + str(pid)


def pick_key(key):
    return "pick:" + ":".join(map(str, key))


def trade_key(key):
    return key.removeprefix("player:") if key.startswith("player:") else "{}-R{}-{}".format(*key.split(":")[1:])


def control_assets(data, rid, picks):
    """Use conflict-checked ownership, not submitted lineup or Market membership."""
    index = PlayerOwnershipIndex(data)
    team = next(t for t in data["teams"] if t["roster_id"] == rid)
    assets = {}
    for row in team.get("players") or ():
        pid = str(row["id"])
        evidence = index.resolve(pid, rid)
        if (evidence.get("owner") or {}).get("roster_id") == rid:
            assets[player_key(pid)] = row.get("name") or "Player name pending"
    assets.update({pick_key(p["key"]): f'{p["key"][0]} Round {p["key"][1]} · {p["original"]}'
                   for p in picks if p["owned"]})
    return assets


def phase(data, ctx, draft):
    league = ctx["league"]
    if stale := saved_week(data):
        return "saved", f"Plan based on saved Week {stale.viewed}", None
    key = league.get("status")
    state = playoff_week(data, ctx["rid"])
    pending = (key == "post_season" or ctx["playoffs"]["kind"] == "bracket")
    if state and (pending or state["state"] == "confirmed"):
        if state["state"] == "confirmed":
            return "playoffs", f'Playoffs · Week {state["week"]}', state.get("checklist_href") or state["href"]
        if state["state"] == "bye":
            return "playoff_bye", "Playoff bye", state["href"]
        if state["state"] == "eliminated":
            return "eliminated", "Outside the championship bracket", None
    if key == "post_season":
        from services.matchup_season import _prepared_schedule
        from src.core.history_context.playoffs import playoff_facts

        if type(ctx["week"]) is int:
            calendar, published = _prepared_schedule(data, ctx["week"])
            facts = playoff_facts((published.get("brackets") or {}).get("winners_bracket") or [])
            rounds = calendar.get("playoff_rounds") or []
            if (rounds and facts["champion_roster_id"] and facts["runner_up_roster_id"]
                    and not any("conflict" in reason or "malformed" in reason for reason in facts["reason_codes"])
                    and (calendar.get("source_fields") or {}).get("last_scored_leg", 0) >= max(rounds[-1])):
                return "championship", "Championship completed", None
        return "postseason", "Playoff status needs confirmation", None
    if key == "in_season":
        if ctx["rid"] in ctx["playoffs"]["qualifiers"]:
            return "contention", "Regular season · In playoff position", None
        return "regular", "Regular season", None
    status = draft["status"]
    if status in {"drafting", "paused"}:
        return "draft", "Rookie draft underway" if status == "drafting" else "Rookie draft paused", PLAN_DRAFT
    if status == "pre_draft":
        return "pre_draft", "Before the rookie draft", None
    nfl = data.get("nfl_state") or {}
    if (nfl.get("season_type") == "pre" and str(nfl.get("season")) == str(league["season"])):
        return "preseason", "Preseason preparation", None
    if status == "complete":
        return "post_draft", "After the rookie draft", None
    if key == "complete":
        return "offseason", "Early offseason", None
    return "planning", "Offseason planning", None


def capacity(data, ctx, draft, assets):
    team, league = ctx["team"], ctx["league"]
    roster = team.get("players")
    if (not isinstance(roster, list) or len(roster) > 96 or team.get("value_membership_verified") is False
            or sum(key.startswith("player:") for key in assets) != len(roster)):
        return dict(room=None, active=None, bench=None, reserves={}, draft_pending=None)
    by_id = {player_key(row["id"]): dict(id=player_key(row["id"]), role=row.get("roster_slot"))
             for row in roster}
    settings = league.get("settings") or {}
    result = space(by_id, league)
    result["active"] = sum(a["role"] in {"Starter", "Bench"} for a in by_id.values()) if result["room"] is not None else None
    result["bench"] = sum(isinstance(s, str) and s.upper() in {"BN", "BENCH"} for s in league.get("roster_positions") or ())
    result["reserves"] = {
        label: (result[label.lower()], settings.get(setting))
        for label, setting in (("IR", "reserve_slots"), ("Taxi", "taxi_slots"))
    }
    result["draft_pending"] = pending_draft_arrival(data, ctx['rid'], draft, by_id)
    return result


def pending_draft_arrival(data, roster_id, draft, held):
    """Count only the positively timed selection newer than the roster read."""
    picked, roster_read = draft.get('latest_pick_ms'), data.get('roster_observed_ms')
    if (not draft.get('progress') or not draft.get('picks') or type(picked) is not int
            or type(roster_read) is not int or picked <= roster_read):
        return None
    latest = draft['picks'][-1]
    pid = str(latest.get('player_id') or '')
    if not pid or latest.get('roster_id') is None:
        return None
    if str(latest['roster_id']) != str(roster_id) or player_key(pid) in held:
        return 0
    # A verified placement on a different roster, or any later transaction
    # touching this player, supersedes a proposed arrival. Missing records
    # never convert the other absent historical draftees into obligations.
    ownership = PlayerOwnershipIndex(data).resolve(pid, roster_id)['state']
    if ownership != 'FREE_AGENT':
        return None if ownership == 'UNKNOWN' else 0
    from itertools import islice

    # An ambiguous or conflicting movement after the selection also prevents
    # us from calling it an arrival. This read is only needed during the narrow
    # interval in which the latest selection is newer than the roster.
    buckets = (data.get('season_transactions') or {}).values()
    for rows in (*buckets, data.get('transactions')):
        if not isinstance(rows, list):
            continue
        for index, row in enumerate(islice(rows, 2001)):
            if index == 2000:
                return None
            if not isinstance(row, dict) or row.get('status') not in (None, 'complete'):
                continue
            movements = (row.get('adds'), row.get('drops'))
            if any(value is not None and not isinstance(value, dict) for value in movements):
                return None
            if any(pid in (value or {}) for value in movements):
                clock = row.get('status_updated') or row.get('created')
                if type(clock) is not int or clock >= picked:
                    return None
    return 1


def direction(own, structure):
    label = own["window"].classification.value
    if label in {"Contender", "Elite Contender", "Playoff Team"}:
        if structure and structure["one"] and structure["one"]["open"]:
            return "Compete while preparing a replacement", "WIN NOW"
        if label == "Elite Contender":
            return "Consider a championship push", "WIN NOW"
        return "Sustain contention", "WIN NOW"
    if label in {"Rebuilding", "Full Rebuild"}:
        return "Build for future seasons", "REBUILD"
    if label in {"Re-tooling", "Reload candidate"}:
        return "Consider a short retool", "RETOOL"
    return "Keep your options open", None


def priorities(ctx, own, structure, cap, timing):
    """Rank confirmed deadlines and consequences first, then roster and draft flexibility."""
    candidates = []
    resolved = set()

    def add(kind, pos, title, why, action, href, *, condition=""):
        code = f"task:{kind}" + (f":{pos}" if pos else "")
        fingerprint = sha256(f"{code}:{condition}".encode()).hexdigest()[:16]
        candidates.append(dict(key=code, title=title, why=why, action=action, href=href, condition=fingerprint))

    if timing[0] == "playoffs":
        format_ = lineup_format(ctx['league'])
        if format_ == 'automatic':
            add("playoff", None, "Review your playoff matchup first",
                "Your championship-bracket matchup is confirmed. Your league fills the lineup automatically.",
                "View the matchup", f"/matchups?week={ctx['week']}", condition=str(ctx["week"]))
        elif format_ == 'manual':
            add("playoff", None, "Check your playoff starters first",
                "Your championship-bracket matchup is confirmed. Check kickoff times and find a backup for any uncertain starter.",
                "Review playoff lineup", timing[2], condition=str(ctx["week"]))
    if cap["room"] is not None and cap["room"] < 0:
        count = -cap["room"]
        add("capacity", None, "Resolve active roster space",
            f"Your roster is {count} above the configured active limit. Check league exceptions before making a cut.",
            "Review roster space", "#offseason-space", condition=str(count))
    elif cap["room"] is not None:
        resolved.add("task:capacity")
    for p in own["needs"]:
        add("starter", p, f"Compare {pos_name(p)} starter upgrades",
            "The supported lineup comparison found room to improve here. Check the improvement against what you would give up.",
            "See acquisition targets", "#offseason-targets")
    for p in own["depth"]:
        if p not in own["needs"]:
            add("depth", p, f"Find more {pos_name(p)} coverage",
                "An absence at this position can leave weaker coverage. Check replacements before moving a player.",
                "See acquisition targets", "#offseason-targets")
    for p, row in own["positions"].items():
        supported = row.get("comparisons_supported", (row.get("evidence") or {}).get("calculation_supported"))
        if (own["state"] == "current" and row.get("conclusion_state") == "current"
                and supported and p not in own["needs"] + own["depth"]):
            resolved.update({f"task:depth:{p}", f"task:starter:{p}"})
    if structure and not candidates and structure["one"] and structure["one"]["open"]:
        slots = ", ".join(map(pos_name, structure["one"]["open"]))
        add("replace", None, "Prepare for starter turnover",
            f"The roster coverage exercise leaves {slots} open if a tested starter is removed. This measures depth under today's rules.",
            "Review replacement options", "#offseason-roster", condition=slots)
    future = structure["capital"] if structure else {}
    if future and all(item["complete"] for item in future.values()):
        count = sum(item["firsts"] for item in future.values())
        if not count and (own["needs"] or own["depth"] or (structure["one"] and structure["one"]["open"])):
            add("first", None, "Preserve room to acquire a future first",
                "You have no first-round pick in the next two recorded drafts. Compare preserving later picks with a veteran trade.",
                "Review exact picks", "#offseason-draft")
        elif count:
            resolved.add("task:first")
    if timing[0] == "draft":
        add("draft", None, "Review the live rookie board",
            "Your league has a confirmed rookie draft in progress. Compare the remaining players with each selection's trade value.",
            "Open Draft War Room", PLAN_DRAFT)
        candidates.insert(int(timing[0] == "playoffs" or (cap["room"] is not None and cap["room"] < 0)), candidates.pop())
    elif timing[0] == "post_draft":
        resolved.add("task:draft")
    return candidates, resolved


def choices_for_tasks(tasks, resolved, choices):
    visible = []
    current = {t["key"] for t in tasks}
    for task in tasks:
        previous = choices.get(task["key"], {})
        state = previous.get("state")
        condition_matches = previous.get("condition") == task["condition"]
        if state == "done" and not condition_matches:
            state = "reopened"
        elif state in {"dismissed", "deferred"} and not condition_matches:
            state = "recommended"
        visible.append({**task, "state": state or "recommended"})
    for key, choice in sorted(choices.items()):
        if key.startswith("task:") and key not in current:
            visible.append(dict(key=key, condition=choice["condition"],
                                state="resolved" if key in resolved else "not_current",
                                title=task_title(key), previous=choice["state"]))
    return visible


def task_title(key):
    _, scope, *position = key.split(":")
    pos = pos_name(position[0]) if position else ""
    return {
        "capacity": "Active roster space", "playoff": "Playoff lineup",
        "starter": f"{pos} starter upgrade", "depth": f"{pos} depth",
        "replace": "Starter turnover", "first": "Future first-round flexibility",
        "draft": "Rookie draft preparation",
    }.get(scope, "Previous priority")


def scenario_priority_effect(before, after):
    """Explain objective checklist changes without touching saved plan choices."""
    notes = []
    a, b = before.get("room"), after.get("room")
    if a is not None and b is not None and a < 0 <= b:
        notes.append("This preview resolves the configured active-roster shortage.")
    elif a is not None and b is not None and b < 0 <= a:
        notes.append("Add a roster-space decision before making these moves.")
    left, right = ((state.get("structure") or {}).get("capital", {}) for state in (before, after))
    if left and left.keys() == right.keys() and all(
            left[year]["complete"] and right[year]["complete"] for year in left):
        start, end = (sum(group["firsts"] for group in view.values()) for view in (left, right))
        if start == 0 < end:
            notes.append("This preview restores a first-round option in the next two drafts.")
        elif end == 0 < start:
            notes.append("Plan for replacements without a first in either of the next two drafts.")
    return notes


def asset_choices(choices, personal, owned):
    return {key for key in owned if choices.get(key, {}).get("state") == "protect"
            or (personal or {}).get("preferences", {}).get(key, {}).get("protect")}


def player_plan(data, ctx, own, cap, portfolio, owned, choices, personal, structure, window):
    mine = ctx["rid"]
    market = {row["pid"]: row for row in portfolio["assets"]}
    personal_protected = asset_choices({}, personal, owned)
    protected = asset_choices(choices, personal, owned)
    index = PlayerOwnershipIndex(data)
    pairs = [(p, capability) for p, row in own["positions"].items()
             for capability in row.get("surplus_assets", ()) if p in own["surplus"]]
    eligible_to_shop = {str(r["player_id"]): p for p, r in pairs}
    storage = data.get("players") or {}
    depth_alert = (structure or {}).get("one") or {}
    threatened = set(depth_alert.get("names") or ()) if depth_alert.get("open") else set()
    rows = []
    starters = set(map(str, own["starters"]))

    for p in ctx["team"].get("players") or ():
        pid, role = str(p["id"]), p.get("roster_slot")
        key = player_key(pid)
        name = p.get("name") or "Player name pending"
        quote = market.get(pid, {})
        value, position = quote.get("value"), p.get("position")
        if not position:
            position = (storage.get(pid) or {}).get("position")
        risk = ""
        change = "Recheck after the next roster or role change."
        label, reason = "Review", "There isn't enough current evidence for a stronger recommendation."
        status = choices.get(key, {}).get("state")
        if key in protected:
            label, reason = "Protect", "Your saved protection keeps this player out of offseason shopping suggestions."
            change = "Change your planning choice if you want to include this player."
        elif pid in starters and role in {"Starter", "Bench"}:
            label = "Core" if own["positions"].get(position, {}).get("strength") or name in threatened else "Hold"
            reason = "This player is in the supported best lineup."
            risk = "Removing this tested starter leaves a lineup vacancy." if name in threatened else ""
            change = "Compare the lineup before and after any proposed replacement."
        elif role == "IR":
            reason = "Sleeper lists this player on injured reserve."
            risk = reserve_check(ctx["league"], key, storage.get(pid) or {}, data.get("players_fetched_at")) or ""
            change = "Check the official designation before planning an activation."
        elif role == "Taxi":
            label, reason = "Developmental", "Sleeper lists this player on taxi. Review their role before using an active spot."
            change = "Confirm taxi rules, eligibility and available space before moving them."
        elif (pid in eligible_to_shop and role == "Bench" and value is not None and value > 0
              and key in owned and status != "review" and (ctx["league"].get("settings") or {}).get("best_ball") != 1):
            label = "Roster bubble" if cap["room"] is not None and cap["room"] < 0 else "Shop"
            reason = "The supported roster assessment found spare depth here. Check the return before moving this player."
            risk = "Recheck backup coverage. A good return matters more than freeing space."
            change = "Rerun the roster check if another eligible player leaves."
        elif role in {"Bench", "Starter"} and quote.get("production"):
            label, reason = "Hold", "Sleeper recorded this player's scoring while on your roster."
            risk = "Recorded points include bench scoring and do not establish a future starting role."
        peers = []
        if label in {"Shop", "Roster bubble"}:
            gains = {str(e["roster_id"]): e["lineup_gain"] for e in quote.get("recipient_opportunities", ())}
            for other, assessment in ctx["assessment"].items():
                if other != mine and position in assessment["needs"] + assessment["depth"]:
                    peers.append((other, ctx["teams"][other].get("team_name") or "Franchise name pending",
                                  "starter upgrade" if position in assessment["needs"] else "coverage", gains.get(str(other))))
            peers.sort(key=lambda row: (row[3] is None, -(row[3] or 0), row[1]))
        editable_market = label in {"Shop", "Roster bubble"} or (status == "open" and key not in protected)
        action = player_action(index.resolve(pid, mine), pid, mine) if editable_market else None
        if action and window[0] == "future":
            action = ("Preview in Scenario Planner", scenario_path(ctx, pid, peers[0][0], give=True)) if peers else None
        rows.append(dict(key=key, pid=pid, name=name, position=position, role=role, value=value,
                         label=label, reason=reason, risk=risk, change=change, action=action, peers=peers[:3],
                         evidence=quote, preference=status, editable=key in owned, personal=key in personal_protected))
    return rows


def scenario_path(ctx, pid, other, *, give=False):
    return SCENARIO + "?" + urlencode(dict(
        offseason_player=pid, offseason_side="send" if give else "receive",
        offseason_partner=other, league=ctx["league"]["league_id"],
    ))


def scenario_focus(data, rid, fields):
    """Read-only handoff. Revalidate the exact asset against current ownership."""
    from services.franchise_planning import capital

    if pick := fields.get("offseason_pick"):
        if len(pick) <= 60:
            for row in capital(data, rid):
                if row["owned"] and pick == pick_key(row["key"]):
                    year, round_no, _ = row["key"]
                    return dict(kind="reserve", asset=pick, side="give", name=f"{year} Round {round_no} · {row['original']}",
                                query={"offseason_pick": pick})
        return None
    pid, side, other = (fields.get(k, "") for k in ("offseason_player", "offseason_side", "offseason_partner"))
    if not pid or len(pid) > 48 or side not in {"send", "receive"} or len(other) > 3 or not other.isascii() or not other.isdigit():
        return None
    partner = int(other)
    teams = {t["roster_id"] for t in data.get("teams") or ()}
    if partner == rid or partner not in teams:
        return None
    index = PlayerOwnershipIndex(data)
    known = index.resolve(pid, rid)
    expected = rid if side == "send" else partner
    if (known.get("owner") or {}).get("roster_id") != expected:
        return None
    native = index.players[pid]
    name = native.get("full_name") or " ".join(x for x in (native.get("first_name"), native.get("last_name")) if x)
    return dict(kind="trade", side="give" if side == "send" else "get", asset=player_key(pid),
                other=str(partner), name=name or "Player name pending",
                query=dict(offseason_player=pid, offseason_side=side, offseason_partner=partner))


def targets(data, ctx, own, portfolio, players, window):
    """Candidate fit is separate from price, compensation and Trade qualification."""
    index = PlayerOwnershipIndex(data)
    offers = []
    seen = defaultdict(int)
    need_order = list(dict.fromkeys(own["needs"] + own["depth"]))
    bargaining = {row["position"] for row in players if row["label"] in {"Shop", "Roster bubble"}}
    core = [row for row in players if row["label"] in {"Core", "Protect"}]
    all_optional = [row["value"] for row in players if row["label"] in {"Shop", "Roster bubble"} and row["value"] is not None]
    def gain(row):
        comparable = [op["lineup_gain"] for op in row.get("recipient_opportunities", ())
                      if str(op["roster_id"]) == str(ctx["rid"])]
        return comparable[0] if len(comparable) == 1 else None

    for row in sorted(portfolio["assets"], key=lambda a: (
            a["pos"] not in own["needs"], gain(a) is None, -(gain(a) or 0),
            a["value"] is None, a["value"] or 0, a["pid"])):
        pos, pid, value = row["pos"], row["pid"], row["value"]
        if row["role"] != "Monitor" or pos not in need_order or seen[pos] == 2:
            continue
        ownership = index.resolve(pid, ctx["rid"])
        if ownership["state"] != "OWNED_BY_OTHER":
            continue
        partner = ownership["owner"]["roster_id"]
        if ownership["owner"]["roster_slot"] not in {"Starter", "Bench"}:
            continue
        opposing = ctx["assessment"].get(partner) or {}
        candidate_needs = list(dict.fromkeys(opposing.get("needs", []) + opposing.get("depth", [])))
        fit = [pos_name(p) for p in candidate_needs if p in bargaining]
        price_risk = "Compare the package cost with the improvement. This player may provide depth instead of starting."
        if value is None:
            price_risk = "A compatible Market price is missing. Check the cost before building an offer."
        elif core and value > 0 and value > max(all_optional, default=0):
            price_risk = "Their Market price exceeds each priced player marked to shop. Compare adding assets or keeping your core."
        falls = "Potential starter upgrade to test" if pos in own["needs"] else "Potential backup coverage"
        offers.append(dict(**row, partner=partner, fit=falls, risk=price_risk, counterpart=fit,
                           gain=gain(row), week=own.get("week"), provisional=own["state"] != "current"
                           or opposing.get("state") != "current",
                           trade=player_action(ownership, pid, ctx["rid"]) if window[0] != "future" else None,
                           scenario=scenario_path(ctx, pid, partner)))
        seen[pos] += 1
        if len(offers) == 8:
            break
    return offers


def prepared_target_details(data, offers):
    """Read only the admitted history and prices for the bounded candidate list."""
    if not offers:
        return offers
    from services.opportunity_evidence import dated_shift, production
    from src.core.gm_behavioral_intelligence.negotiation import quarterback_format, repeated_patterns
    from src.core.intelligence.league_scope import scoped_evidence, scoped_market_trends
    from src.core.market_trends.current import current_comparison

    league = data["league"]
    profiles = scoped_evidence(data, "gm_behavioral_intelligence").rows
    slots = quarterback_format(league.get("roster_positions"))
    trends, _ = scoped_market_trends(data, tuple(player_key(row["pid"]) for row in offers),
                                     league_id=str(league["league_id"]))
    samples = production(data, [row["pid"] for row in offers])
    now = datetime.now(timezone.utc).date()
    for row in offers:
        pid = row["pid"]
        key = player_key(pid)
        row["production_sample"] = samples.get(pid)
        row["movement"] = dated_shift(row["value"], trends.get(key) or {}, pid,
                                      current_comparison(data, key, row["value"]))
        row["manager_history"] = repeated_patterns(profiles.get(str(row["partner"])),
                                                    as_of=now, quarterback_format=slots).describe()
    return offers


def draft_plan(data, rid, picks, structure, choices, personal, cap):
    inventory = inventory_baseline(data, rid)
    before = {tuple(key) for key in inventory["before"]}
    years = set(inventory["seasons"]) if inventory["complete"] else set()
    protected = asset_choices(choices, personal, {pick_key(p["key"]) for p in picks if p["owned"]})
    plans = []
    for pick in picks:
        if not pick["owned"]:
            continue
        year, round_no, _ = pick["key"]
        key = pick_key(pick["key"])
        label, cost = "Compare uses", "Compare using the selection with the cost of a veteran or moving down."
        if cap["room"] is not None and cap["room"] <= 0:
            cost = "Check active roster space before turning this pick into a player."
        if year in years and pick["key"] in before:
            same_class_firsts = sum(y == year and r == 1 for y, r, _ in before)
            if round_no == 1 and same_class_firsts == 1:
                label = "Preserve flexibility"
                cost = f"Spending this pick would leave you without a first in {year}."
                capital = (structure or {}).get("capital") or {}
                if str(year) in capital and all(g["complete"] for g in capital.values()) and sum(
                        g["firsts"] for g in capital.values()) == 1:
                    cost = "Spending this pick would leave you without a first in either of the next two drafts."
            elif round_no == 1:
                label = "Compare moving down"
                cost = f"Moving this pick would leave {same_class_firsts - 1} other first-round choices in {year}."
        else:
            cost += " Total remaining picks aren't confirmed."
        if key in protected:
            label = "Protect"
        plans.append(dict(**pick, pref_key=key, label=label, cost=cost,
                          preference=choices.get(key, {}).get("state")))
    return plans


def progress(data, rid, archive=value_archive):
    """Use two published endpoints at most. Never revalue a league on navigation."""
    league = data["league"]
    cutoff = instant(data.get("value_observed_at"))
    if cutoff is None:
        return None
    recent = [head for head in archive.history(league["league_id"], league["season"])
              if head and instant(head["at"]) and instant(head["at"]) <= cutoff]
    newest = recent[-1] if recent else None
    owner = (newest or {}).get("teams", {}).get(str(rid), {}).get("owner")
    if not owner:
        return None
    matching = [s for s in recent if compatible(s, newest)
                and (s["teams"].get(str(rid)) or {}).get("owner") == owner]
    if newest.get("phase") in {"complete", "pre_draft", "drafting"}:
        matching = [s for s in matching if s.get("phase") in {"complete", "pre_draft", "drafting"}] or matching
    head = next(iter(matching), None)
    if not head:
        return None
    # Ownership may have changed between endpoints even when the same user returned.
    if any((s["teams"].get(str(rid)) or {}).get("owner") != owner for s in recent if s["at"] >= head["at"]):
        return None
    baseline, current = archive.detail(head), archive.detail(newest)
    if not baseline or not current:
        return None
    ledger, uncertain = recorded_moves(data, str(rid), instant(baseline["at"]), instant(current["at"]))
    movement = reconcile(baseline, current, str(rid), ledger, uncertain)
    left, right = (s["teams"][str(rid)]["assets"] for s in (baseline, current))
    picks = [sum(k.startswith("pick:") for k in holdings) if s["teams"][str(rid)]["picks"] else None
             for s, holdings in ((baseline, left), (current, right))]
    ready = comparable(baseline, current, rid)
    added = [right[k]["name"] for k in sorted(right.keys() - left.keys()) if k.startswith("player:")]
    gone = [left[k]["name"] for k in sorted(left.keys() - right.keys()) if k.startswith("player:")]
    return dict(start=head["at"], end=newest["at"], start_value=measure(baseline, rid) if ready else None,
                end_value=measure(current, rid) if ready else None, movement=movement,
                added=added, gone=gone, picks=picks, comparable=ready)


def structure_for_plan(data, ctx, own, assets):
    roster = ctx["team"].get("players")
    facts = roster_facts(ctx["league"], roster, data.get("players") or {},
                         verified=isinstance(roster, list) and len(roster) == sum(
                             key.startswith("player:") for key in assets) and ctx["team"].get("value_membership_verified", True),
                         starter_ids=own["starters"] or None)
    capital = future_pick_inventory(data, ctx["rid"])
    return structural_outlook(facts, picks=capital["before"], verified_seasons=capital["seasons"] if capital["complete"] else ())


def build(data, ctx, own, picks, portfolio, draft, personal, choices):
    assets = control_assets(data, ctx["rid"], picks)
    timing = phase(data, ctx, draft)
    window = planning_window(ctx["league"], ctx["week"])
    cap = capacity(data, ctx, draft, assets)
    structure = structure_for_plan(data, ctx, own, assets)
    label, goal = direction(own, structure)
    stale = timing[0] == "saved"
    tasks, resolved = ([], set()) if stale else priorities(ctx, own, structure, cap, timing)
    players = player_plan(data, ctx, own, cap, portfolio, assets, choices, personal, structure, window)
    offers = [] if stale else prepared_target_details(data, targets(data, ctx, own, portfolio, players, window))
    target_positions = {offer["pos"] for offer in offers}
    for task in tasks:
        if task["href"] == "#offseason-targets" and task["key"].rsplit(":", 1)[-1] not in target_positions:
            task.update(action="Review your lineup and depth", href=f'/teams/{ctx["rid"]}#positional-depth')
    past_assets = [(key, saved["state"]) for key, saved in sorted(choices.items())
                   if not key.startswith("task:") and key not in assets]
    return dict(direction=label, goal=goal, priorities=choices_for_tasks(tasks, resolved, choices),
                phase=timing, window=window, capacity=cap, structure=structure,
                players=players, targets=offers,
                draft=draft_plan(data, ctx["rid"], picks, structure, choices, personal, cap),
                past_assets=past_assets, progress=progress(data, ctx["rid"]),
                strength=next((pos_name(p) for p, row in own["positions"].items()
                                                                   if row.get("strength")), None))
