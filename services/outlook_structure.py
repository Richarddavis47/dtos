"""Advisory projections of roster *structure* from a single admitted publication.

No scoring, storage, provider calls or changes to the canonical Competitive Window.
"""

from collections import Counter, defaultdict
from datetime import date
from statistics import median

from src.core.intelligence import lineup_bench_slots, lineup_eligible_positions, lineup_slot_eligible
from src.core.intelligence.upcoming_byes import roster_slot_coverage


def _year(league):
    value = str(league.get("season") or "")
    return int(value) if len(value) == 4 and value.isdecimal() else None


def _age(row, year):
    try:
        born = date.fromisoformat(str(row.get("birth_date") or ""))
    except ValueError:
        return None
    age = year - born.year - ((8, 31) < (born.month, born.day))
    return age if 16 <= age <= 65 else None


def roster_facts(league, players, catalog, *, verified=True, starter_ids=None):
    """Use exact identities and published eligibility. Missing roles stay partial."""
    year = _year(league)
    slots = [slot.upper() for slot in league.get("roster_positions") or []
             if isinstance(slot, str) and slot.upper() not in lineup_bench_slots]
    if not year or not isinstance(players, list) or len(players) > 96:
        return dict(year=year, slots=[], players={}, complete=False)
    facts = {}
    complete = bool(verified and slots)
    for row in players:
        pid = str(row.get("id") or "")
        native = catalog.get(pid) or {}
        if not pid or pid in facts or any(
            native.get(field) is not None and str(native[field]) != pid
            for field in ("id", "player_id")
        ):
            complete = False
            continue
        role = row.get("roster_slot")
        if role in {"IR", "Taxi", "Reserve"}:
            continue
        raw = {**native, **row}
        eligible = lineup_eligible_positions(raw)
        if role not in {"Starter", "Bench"} or not eligible:
            complete = False
            continue
        pos = str(raw.get("position") or "").upper()
        facts[pid] = dict(
            name=row.get("name") or native.get("full_name") or "Player name pending",
            eligible=eligible,
            pos=pos if pos in eligible else None,
            age=_age(raw, year),
            submitted=role == "Starter",
        )
    starters = set(map(str, starter_ids)) if starter_ids is not None else {
        pid for pid, row in facts.items() if row["submitted"]
    }
    selected = {pid: facts[pid]["eligible"] for pid in sorted(starters & facts.keys())}
    verified_starters = (len(starters) == len(selected) == len(slots)
                         and len(roster_slot_coverage(slots, selected) or {}) == len(slots))
    return dict(year=year, slots=slots, players=facts, complete=complete,
                starters=tuple(sorted(starters)) if verified_starters else ())


def starter_age_reference(facts):
    """A descriptive, within-position comparison of the same prepared league."""
    ages = defaultdict(list)
    for team in facts:
        if not team["complete"]:
            continue
        for pid in team["starters"]:
            row = team["players"][pid]
            if row["pos"] and row["age"] is not None:
                ages[row["pos"]].append(row["age"])
    return {pos: (median(values), len(values)) for pos, values in ages.items()
            if len(values) >= 4}


def draft_flexibility(year, picks, verified_seasons):
    """Keep canonical exact ownership independent of grade, price and pick tier."""
    dates = set(verified_seasons)
    grouped = defaultdict(list)
    for identity in picks:
        if len(identity) == 3:
            grouped[identity[0]].append(tuple(identity))
    return {
        str(season): dict(picks=len(grouped[season]), firsts=sum(p[1] == 1 for p in grouped[season]),
                          complete=season in dates)
        for season in (year + 1, year + 2)
    }


def _stress(slots, pool, removed, people):
    if not removed:
        return None
    held = {pid: positions for pid, positions in pool.items() if pid not in removed}
    fit = roster_slot_coverage(slots, held)
    if fit is None:
        return None
    return dict(names=[people[pid]["name"] for pid in removed],
                removed=len(removed), open=[slot for i, slot in enumerate(slots) if i not in fit])


def structural_outlook(facts, *, reference=None, picks=(), verified_seasons=()):
    year = facts.get("year")
    if year is None:
        return None
    slots, people, starters = facts["slots"], facts["players"], facts.get("starters", ())
    pool = {pid: row["eligible"] for pid, row in people.items()}
    fit = roster_slot_coverage(slots, pool)
    rooms = defaultdict(lambda: dict(eligible=0, starts=0, backups=0, ages=[], compared=None))
    for pid, row in people.items():
        for pos in row["eligible"]:
            if not any(lineup_slot_eligible(pos, slot) for slot in slots):
                continue
            room = rooms[pos]
            room["eligible"] += 1
            if starters and pid not in starters:
                room["backups"] += 1
        if pid in starters and row["pos"]:
            room = rooms[row["pos"]]
            room["starts"] += 1
            if row["age"] is not None:
                room["ages"].append(row["age"])
    for pos, row in rooms.items():
        row["compared"] = (reference or {}).get(pos)
    complete = facts["complete"] and fit is not None
    covered = len(fit) if fit is not None else None
    dated = [pid for pid in starters if people[pid]["age"] is not None]

    def priority(pid):
        row = people[pid]
        peer = (reference or {}).get(row["pos"])
        # Prefer an older player relative to their own position group. This
        # chooses a test case only and estimates no player's decline or exit.
        excess = row["age"] - peer[0] if peer else 0
        return -excess, -row["age"], pid

    review = sorted(dated, key=priority)
    one = _stress(slots, pool, review[:1], people) if complete else None
    two = _stress(slots, pool, review[:2], people) if complete and len(review) >= 2 else None
    capital = draft_flexibility(year, picks, verified_seasons)
    if complete and covered < len(slots):
        action = "Find eligible depth for the open starting slots."
        status = "Starting slots need coverage"
    elif one and one["open"]:
        action = "Check replacement options before moving a starter or a first-round pick."
        status = "Plan for a replacement"
    elif two and two["open"]:
        action = "Protect depth where the roster needs the same backups for several slots."
        status = "Two departures could stretch depth"
    elif complete and two:
        action = "Compare the production and price of any replacement before spending a first."
        status = "Current depth covers the tested changes"
    else:
        action = "Confirm the available roster and starter roles before planning a move."
        status = "Future coverage needs more evidence"
    return dict(year=year, slots=len(slots), covered=covered, complete=complete,
                positions=dict(sorted(rooms.items())), starter_count=len(starters), ages_covered=len(dated),
                current_open=[slot for i, slot in enumerate(slots) if i not in fit] if complete else [],
                one=one, two=two, capital=capital, action=action, status=status)


def window_guidance(classification, outlook):
    """Explain how verified roster options may support the canonical label."""
    if not outlook or not outlook["complete"]:
        return "Future depth needs a complete roster and eligible roles."
    if classification in {"Contender", "Elite Contender", "Playoff Team"}:
        if outlook["one"] and outlook["one"]["open"]:
            return "The current window has a replacement concern. Compare the cost of covering those slots before spending a first."
        if outlook["two"] and not outlook["two"]["open"]:
            return "The tested depth supports the current window. Compare replacement quality before trading a productive starter."
    if classification in {"Rebuilding", "Full Rebuild", "Re-tooling"}:
        if any(year["complete"] and year["firsts"] for year in outlook["capital"].values()):
            return "You have first-round flexibility for the next roster changes. Keep those options visible when discussing a veteran."
    return outlook["action"]


def future_pick_inventory(data, rid):
    """Reconcile the future grid independently of a partly exercised current draft."""
    from services.trade_capital_inventory import inventory_baseline

    year = _year(data["league"])
    ledger = data.get("pick_ledger")

    def future(row):
        season = str(row.get("season", row.get("year")) or "") if isinstance(row, dict) else ""
        return not season.isdecimal() or int(season) > year

    if year and isinstance(ledger, list) and any(not future(row) for row in ledger):
        data = {**data, "pick_ledger": [row for row in ledger if future(row)], "teams": [
            {**team, "picks_owned": [row for row in team["picks_owned"] if future(row)]}
            if isinstance(team.get("picks_owned"), list) else team for team in data.get("teams") or []
        ]}
    return inventory_baseline(data, rid)


def league_structures(data, assessments):
    """One roster and pick pass for the selected league and publication."""
    league = data["league"]
    teams = data.get("teams") or []
    if not 1 <= len(teams) <= 32:
        return {}
    counts = Counter(str(p.get("id") or "") for team in teams
                     for p in (team.get("players") or [])[:96])
    catalog = data.get("players") or {}
    facts = {}
    for team in teams:
        rid = team["roster_id"]
        players = team.get("players")
        current = assessments.get(rid) or {}
        verified = (team.get("value_membership_verified", True)
                    and all(counts[str(p.get("id") or "")] == 1 for p in (players or [])[:96]))
        facts[rid] = roster_facts(league, players, catalog, verified=verified,
                                  starter_ids=current.get("starters") or None)
    if len(facts) != len(teams):
        return {}
    reference = starter_age_reference(facts.values())
    inventory = future_pick_inventory(data, next(iter(facts)))
    owners = defaultdict(list)
    for key, rid in inventory.get("_owners", {}).items():
        year, round_number, original = key.replace("-R", "-").split("-")
        owners[rid].append((int(year), int(round_number), int(original)))
    verified_seasons = inventory["seasons"] if inventory["complete"] else ()
    return {rid: structural_outlook(row, reference=reference, picks=owners[rid],
                                     verified_seasons=verified_seasons)
            for rid, row in facts.items()}
