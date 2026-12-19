"""Request-local ownership overlay. Never publish these portfolios or hypothetical results."""

from collections import Counter
from copy import copy
from datetime import datetime, timezone
from statistics import mean
from services import franchise_value as value
from services.franchise_planning import draft_room
from services.player_week_evidence import known_byes
from services.outlook_structure import future_pick_inventory, roster_facts, starter_age_reference, structural_outlook
from src.core.intelligence import scenario_impact as impact
from src.core.intelligence.season_calendar import season_calendar
from src.core.intelligence.trade_window import planning_window, trade_window_reason
from src.core.intelligence.team_strength import compatible_profile
from src.core.accounts.scenarios import Conflict
from src.core.valuation.calibration import cached_market_facts

GOALS = {
    "WIN NOW": "Championship push",
    "BALANCED": "Balanced offseason",
    "RETOOL": "Reload",
    "REBUILD": "Rebuild",
}
LIMIT = 12


def now():
    return datetime.now(timezone.utc).isoformat()


def price(items):
    if all(a["value"] is not None for a in items):
        return sum(a["value"] for a in items)


def market_key(raw):
    import re

    match = re.fullmatch(r"(20\d\d)-R([1-9]\d?)-([1-9]\d*)", str(raw))
    return (
        value.pick_id(match.groups())
        if match
        else "player:" + str(raw).removeprefix("player:")
    )


def label(a):
    return a["name"] + (" · " + a["tier"] if "tier" in a else " · " + a["group"])


def diff(a, b):
    return round(b - a, 2) if None not in (a, b) else None


class Preview:
    """Each replay starts with a new owned-asset map, never a copy of the provider databases."""

    def __init__(self, data, rid, service=None, custom=None, method="", at=None, *, include_pool=False):
        self.data = data
        self.include_pool = include_pool
        self.league = data["league"]
        self.rules = self.league.get("settings") or {}
        self.rid = str(rid)
        self.at = at or now()
        self.s = value.snapshot(data, self.at)
        self.teams = self.s["teams"]
        self.year = self.s["season"]
        if self.rid not in self.teams or not self.teams[self.rid]["roster"]:
            raise Conflict(
                "A complete roster is needed to start a plan. Check Sync Status."
            )
        self.window = planning_window(self.league, data.get("week"))
        self.closed = trade_window_reason(self.league, data.get("week"))
        self.custom = custom
        self.method = method
        self.held = {k: r for r, t in self.teams.items() for k in t["assets"]}
        self.source = {
            str(p["id"]): p
            for t in data["teams"]
            for p in t.get("players") or []
            if p.get("id")
        }
        self.catalog = data.get("players") or {}
        self.initial = {
            k: label(a) for t in self.teams.values() for k, a in t["assets"].items()
        }
        self.room = draft_room(data, None)
        self.rookies = {str(row["pid"]): row for row in self.room["rookies"]}
        self.used = set()
        self.reserved = {}
        self.released = {}
        self.service = service
        self.snap = (
            service.snapshot() if service and data.get("team_strength") else None
        )
        self.profile = compatible_profile(data, self.snap) if self.snap else None
        self.week = data.get("week")
        self.slots = self.league.get("roster_positions") or []
        self.calendar = season_calendar(self.league, nfl_state=data.get("nfl_state"))
        self.weeks = self.calendar.get("remaining_regular_season_weeks") or []
        self.cache = {}
        self.structure_context = None
        self.quotes = {}
        self.members = all(t["roster"] for t in self.teams.values()) and self.s["full"]
        self.stamp = dict(
            ownership=value.signature(
                sorted(
                    (
                        r,
                        t["owner"],
                        t["roster"],
                        t["picks"],
                        sorted(
                            (k, a["role"], a.get("tier"))
                            for k, a in t["assets"].items()
                        ),
                    )
                    for r, t in self.teams.items()
                )
            ),
            rules=value.signature(
                [
                    self.year,
                    self.rules,
                    self.s["phase"],
                    self.slots,
                    self.data.get("scoring_settings")
                    or self.league.get("scoring_settings"),
                ]
            ),
            prices=value.signature(
                [
                    self.s["basis"],
                    self.s["generation"],
                    sorted(
                        (k, a["value"], a["clocks"])
                        for t in self.teams.values()
                        for k, a in t["assets"].items()
                    ),
                ]
            ),
            projections=value.signature(
                [
                    self.week,
                    (self.profile or {}).get("semantic_generation"),
                    (self.snap or {}).get("horizon_generation"),
                    data.get("players_fetched_at"),
                    self.room["class_year"],
                    sorted(self.rookies),
                    self.s["checkpoint"],
                    impact.freshness_state(data.get("players_fetched_at")),
                    self.weeks,
                    self.snap
                    and impact.freshness_state(self.snap.get("source_timestamp")),
                    [
                        (
                            k,
                            self.lookup(k).get("age"),
                            (self.catalog.get(k) or {}).get("injury_status"),
                            p.get("status"),
                            p.get("injury_status"),
                            p.get("fantasy_positions"),
                        )
                        for k, p in sorted(self.source.items())
                    ],
                ]
            ),
            personal=value.signature([method, custom]),
            outlook=value.signature(sorted((pid, self.lookup(pid).get("birth_date")) for pid in self.source)),
        )
        self.signature = value.signature(self.stamp)

    def lookup(self, pid):
        return {**(self.catalog.get(pid) or {}), **self.source.get(pid, {})}

    def foreign(self, pid):
        info = self.catalog.get(pid) or {}
        if (
            str(info.get("player_id", pid)) != pid
            or not info.get("full_name")
            or not info.get("position")
        ):
            return None
        if pid not in self.quotes:
            f = cached_market_facts(self.data.get("market_data") or {}, [pid]).get(pid)
            self.quotes[pid] = value.asset(
                "player:" + pid,
                info["full_name"],
                info["position"],
                "Bench",
                f.value if f else None,
                " + ".join(sorted(f.evidence_coverage)) if f else "",
                f.source_times if f else [],
                value.instant(self.at),
            )
        return self.quotes[pid]

    def projection(self, rid, week):
        if (
            not self.profile
            or type(week) is not int
            or week <= (self.rules.get("last_scored_leg") or 0)
            or self.s["phase"] == "complete"
        ):
            return None
        key = (
            week,
            tuple(
                sorted(
                    (k, a["role"])
                    for k, a in self.teams[rid]["assets"].items()
                    if k.startswith("player:")
                )
            ),
        )
        if key in self.cache:
            return self.cache[key]
        snap = self.service.week_snapshot(week, generation_snapshot=self.snap)
        if (
            not snap
            or snap.get("week") != week
            or any(
                snap.get(k) != self.snap.get(k)
                for k in (
                    "league_id",
                    "season",
                    "horizon_generation",
                    "scoring_profile_id",
                )
            )
        ):
            return None
        result = impact.optimal(
            self.teams[rid]["assets"],
            self.slots,
            week,
            snap,
            set(known_byes(self.profile, week)),
            self.lookup,
            include_pool=self.include_pool,
        )
        self.cache[key] = result
        return result

    def reserve_issues(self, assets):
        for key, a in assets.items():
            if a["role"] == "IR":
                warning = impact.reserve_check(
                    self.league,
                    key,
                    self.catalog.get(key[7:]),
                    self.data.get("players_fetched_at"),
                )
                if warning:
                    yield a["name"] + " · " + warning

    def report(self, full=False):
        t = self.teams[self.rid]
        assets = t["assets"]
        people = [a for a in assets.values() if a["id"].startswith("player:")]
        picks = [a for a in assets.values() if a["group"] == "Picks"]
        ages = [self.lookup(a["id"][7:]).get("age") for a in people]
        ages = [x for x in ages if type(x) in (int, float) and 15 <= x <= 65]
        weekly = self.projection(self.rid, self.week)
        lineup = (weekly or {}).get("points")
        peer = value.cohort(self.s).get(self.rid, {})
        amounts = (
            list(self.custom.get(k) for k in assets) if self.custom is not None else []
        )
        stats = dict(
            total=value.measure(self.s, self.rid),
            players=value.measure(self.s, self.rid, "Players"),
            capital=value.measure(self.s, self.rid, "Picks"),
            priced=t["groups"]["Total"],
            rank=peer.get("rank"),
            share=peer.get("share"),
            bounds=value.comparison_bounds(self.s, self.rid) if not peer else {},
            teams=len(self.teams),
            firsts=sum(
                k.startswith("pick:") and k.split(":")[2] == "1" for k in assets
            ),
            picks=len(picks),
            inventory=t["picks"],
            lineup=lineup,
            week=self.week,
            method=self.method,
            custom=sum(amounts)
            if self.custom is not None
            and None not in amounts
            and t["picks"]
            and t["roster"]
            else None,
            **impact.space(assets, self.league),
        )
        if full:
            model = self.structure(t, people, picks, weekly)
            rest = (
                [
                    (self.projection(self.rid, w) or {}).get("points")
                    for w in self.weeks[:18]
                ]
                if self.profile
                else []
            )
            active = Counter(
                a["group"] for a in people if a["role"] in ("Starter", "Bench")
            )
            top = sorted(
                (a for a in assets.values() if a["value"] is not None),
                key=lambda a: -a["value"],
            )[:3]
            stats.update(
                structure=model,
                weekly=weekly,
                best_ball=self.rules.get("best_ball") == 1,
                blockers=list(self.reserve_issues(assets))[:3],
                reserves={
                    role: self.rules.get(key)
                    for role, key in (("IR", "reserve_slots"), ("Taxi", "taxi_slots"))
                },
                active=sum(active.values()),
                first_years=sorted(
                    k.split(":")[1]
                    for k in assets
                    if k.startswith("pick:") and k.split(":")[2] == "1"
                ),
                remaining=round(sum(rest), 2)
                if rest and len(rest) == len(self.weeks) and None not in rest
                else None,
                weeks=self.weeks,
                positions=active,
                ages=len(ages),
                average=round(mean(ages), 1) if ages else None,
                distribution={
                    k: t["groups"][k] for k in sorted({a["group"] for a in people})
                },
                top=100 * sum(a["value"] for a in top) / stats["total"]
                if stats["total"] and stats["total"] > 0
                else None,
                roster=[
                    [
                        k,
                        label(a),
                        a["role"],
                        a["value"],
                        a.get("basis"),
                        self.reserved.get(k),
                    ]
                    for k, a in sorted(assets.items())
                ],
                years=dict(Counter(a["id"].split(":")[1] for a in picks)),
            )
        return stats

    def structure(self, team, people, picks, weekly):
        players = [
            {**self.lookup(a["id"][7:]), "id": a["id"][7:],
             "name": a["name"], "roster_slot": a["role"]}
            for a in people
        ]
        state = roster_facts(self.league, players, self.catalog, verified=team["roster"],
                             starter_ids=(weekly or {}).get("starter_ids") if (weekly or {}).get("points") is not None else None)
        if self.structure_context is None:
            inventory = future_pick_inventory(self.data, int(self.rid))
            reference = starter_age_reference(
                roster_facts(self.league, row.get("players"), self.catalog,
                             verified=row.get("value_membership_verified", True))
                for row in self.data["teams"]
            )
            self.structure_context = inventory, reference
        inventory, reference = self.structure_context
        exact = []
        known = inventory.get("_owners", {})
        for item in picks:
            year, round_number, original = map(int, item["id"].split(":")[1:])
            if f"{year}-R{round_number}-{original}" in known:
                exact.append((year, round_number, original))
        verified_years = inventory["seasons"] if team["picks"] and inventory["complete"] else ()
        model = structural_outlook(state, reference=reference, picks=exact, verified_seasons=verified_years)
        return {key: model[key] for key in ("year", "slots", "covered", "complete", "one", "two", "capital")} if model else None

    def offer_structure(self, move):
        """Explicit import preview in this disposable overlay. No lineup solve."""
        partner = move.get("other")
        if move.get("kind") != "trade" or partner not in self.teams or partner == self.rid:
            return None, None
        preview = copy(self)
        preview.teams = {**self.teams, **{
            rid: {**self.teams[rid], "assets": self.teams[rid]["assets"].copy()}
            for rid in (self.rid, partner)
        }}
        preview.held = self.held.copy()
        preview.reserved = self.reserved.copy()
        team = preview.teams[self.rid]

        def read():
            assets = team["assets"].values()
            return self.structure(team, [a for a in assets if a["id"].startswith("player:")],
                                  [a for a in assets if a["id"].startswith("pick:")], None)

        before = read()
        try:
            preview.apply(move)
        except Conflict:
            return None, None
        return before, read()

    def apply(self, m, *, verified_taxi=False):
        """Check the whole move before mutating the overlay. Invalid rows stay in the plan."""
        team = self.teams[self.rid]["assets"]
        give = m.get("give", [])
        get = m.get("get", [])
        other = m.get("other", "") if m["kind"] == "trade" else ""
        action = m["kind"]
        if (
            not give + get
            or len(give + get) > 24
            or len(set(give + get)) != len(give + get)
        ):
            raise Conflict("Choose distinct assets for this move.")
        if any(k not in team for k in give):
            raise Conflict("Your team no longer holds this asset. Check earlier moves.")
        if action == "trade" and (
            other == self.rid
            or other not in self.teams
            or not give
            or not get
            or not self.teams[other]["roster"]
            or any(k not in self.teams[other]["assets"] for k in get)
        ):
            raise Conflict(
                "Choose one partner and assets they still hold. Check earlier moves."
            )
        if action != "trade" and (len(give) > 1 or len(get) > 1):
            raise Conflict("Choose one asset per side for this move.")
        outgoing = [team[k] for k in give]
        incoming = []
        note = []
        if action == "trade":
            incoming = [self.teams[other]["assets"][k] for k in get]
            note.append(self.window[1])
            if any(a["role"] in ("IR", "Taxi") for a in outgoing + incoming):
                note.append(
                    "Check reserve restrictions. All incoming players use active spots."
                )
            if any(a["id"] in self.reserved for a in outgoing):
                note.append("Trading this pick replaces its draft intention.")
        elif action in ("draft", "reserve"):
            if not give or not give[0].startswith("pick:"):
                raise Conflict("Choose an owned pick.")
            if action == "reserve":
                if get or m.get("position") not in set(
                    self.slots + ["QB", "RB", "WR", "TE", "K", "DEF", "DL", "DB", "LB"]
                ) - {"IR", "BN", "TAXI", "FLEX", "SUPER_FLEX"}:
                    raise Conflict("Choose a position for the pick.")
                self.reserved[give[0]] = m["position"]
                return dict(
                    label=label(outgoing[0]) + " · plan for " + m["position"],
                    note="Intention only. The unused pick keeps its value.",
                )
            if (
                not get
                or self.room["class_year"] != give[0].split(":")[1]
                or get[0][7:] not in self.rookies
            ):
                raise Conflict(
                    "Choose an unselected rookie from this pick’s verified class."
                )
            if (
                self.room["status"] in ("drafting", "paused")
                and not self.room["progress"]
            ):
                raise Conflict(
                    "Draft progress is incomplete. Reserve the pick by position instead."
                )
            note.append("Assumed selection. Availability at this pick is unknown.")
        elif action in ("add", "drop", "swap"):
            if (bool(give), bool(get)) != {
                "add": (False, True),
                "drop": (True, False),
                "swap": (True, True),
            }[action] or any(not k.startswith("player:") for k in give + get):
                raise Conflict("Choose the player to add or drop.")
            if get:
                if any(
                    "does not qualify" in warning
                    for warning in self.reserve_issues(
                        {k: a for k, a in team.items() if k not in give}
                    )
                ):
                    raise Conflict(
                        "Activate or drop the ineligible IR player before adding another player."
                    )
                if self.rules.get("disable_adds") == 1:
                    raise Conflict("Player additions are disabled in this league.")
                note.append("Check waivers, budget and locks in Sleeper before adding.")
        elif action in ("ir", "activate", "taxi"):
            if not give or get or not give[0].startswith("player:"):
                raise Conflict("Choose one rostered player.")
            a = outgoing[0]
            role = {"ir": "IR", "activate": "Bench", "taxi": "Taxi"}[action]
            if role == "Bench" and a["role"] not in ("IR", "Taxi"):
                raise Conflict("Choose an IR or taxi player to activate.")
            if role == a["role"]:
                raise Conflict("That player already has this designation.")
            if role != "Bench":
                n = self.rules.get("reserve_slots" if role == "IR" else "taxi_slots")
                if type(n) is not int or n <= sum(
                    p["role"] == role for p in team.values()
                ):
                    raise Conflict("A free " + role + " slot could not be confirmed.")
                if role == "IR":
                    problem = impact.reserve_check(
                        self.league,
                        give[0],
                        self.catalog.get(give[0][7:]),
                        self.data.get("players_fetched_at"),
                    )
                    if problem:
                        raise Conflict(problem)
                else:
                    if not verified_taxi and self.lookup(give[0][7:]).get("years_exp") != 0:
                        raise Conflict(
                            "Only a confirmed rookie can be tested for taxi here."
                        )
                    note.append(
                        "Future placement only. Check taxi deadlines and promotion rules in Sleeper."
                    )
            team[give[0]] = dict(a, role=role)
            return dict(
                label=a["name"]
                + " → "
                + ("Active roster" if role == "Bench" else role),
                note=" ".join(note),
            )
        else:
            raise Conflict("Choose a move type.")
        if get and action != "trade":
            k = get[0]
            pid = k[7:]
            if (
                not self.members
                or not k.startswith("player:")
                or k in self.held
                or (action == "draft" and k in self.used)
            ):
                raise Conflict(
                    "This player is taken or current ownership is incomplete."
                )
            if action != "draft" and pid in self.rookies:
                raise Conflict("Use a draft pick for an incoming rookie.")
            a = self.released.get(k) or self.foreign(pid)
            if not a:
                raise Conflict("Check the player’s Sleeper identity.")
            incoming = [a]
        for side, target, items in [
            (self.rid, other, outgoing),
            (other, self.rid, incoming),
        ]:
            for a in items:
                k = a["id"]
                if side in self.teams and (side == self.rid or action == "trade"):
                    del self.teams[side]["assets"][k]
                    self.held.pop(k)
                self.reserved.pop(k, None)
                if action == "trade" or target == self.rid:
                    self.teams[target]["assets"][k] = (
                        dict(a, role="Bench") if k.startswith("player:") else a
                    )
                    self.held[k] = target
                elif action == "draft":
                    self.used.add(k)
                else:
                    self.released[k] = a
        if action == "draft":
            self.used.add(get[0])

        def names(items):
            return ", ".join(label(a) for a in items)

        record = dict(
            label=" · ".join(
                x
                for x in [
                    "Send " + names(outgoing) if outgoing else "",
                    "Get " + names(incoming) if incoming else "",
                ]
                if x
            ),
            sent=price(outgoing),
            received=price(incoming),
        )
        if action == "trade":
            other_team = self.teams[other]
            room = impact.space(other_team["assets"], self.league)["room"]
            record.update(partner=other_team["name"], partner_room=room)
            if room is not None and room < 0:
                note.append(other_team["name"] + f" needs {-room} more active spots.")
        record["note"] = " ".join(note)
        return record

    def advance(self, m):
        other = m.get("other")
        before = (
            (self.projection(other, self.week) or {}).get("points")
            if other in self.teams
            else None
        )
        info = self.apply(m)
        for r in (self.rid, other):
            if r in self.teams:
                self.teams[r]["groups"] = value.totals(self.teams[r])
        if other in self.teams:
            info["partner_delta"] = diff(
                before, (self.projection(other, self.week) or {}).get("points")
            )
        return info

    def replay(self, moves):
        for move in moves:
            try:
                self.apply(move)
            except Conflict:
                continue

    def external_stamp(self, moves):
        return value.signature(
            [
                [
                    self.foreign(k[7:]),
                    {
                        field: self.lookup(k[7:]).get(field)
                        for field in (
                            "age",
                            "injury_status",
                            "status",
                            "fantasy_positions",
                            "team",
                        )
                    },
                ]
                for m in moves
                if m["kind"] in ("add", "swap", "draft")
                for k in m["get"]
            ]
        )

    def changes(self, doc):
        reasons = [k for k, v in self.stamp.items() if doc["basis"].get(k) != v
                   and (k != "outlook" or k in doc["basis"])]
        if "outlook" in doc["basis"] and doc.get("outlook_external") != self.outlook_external(doc["moves"]):
            reasons.append("outlook player evidence")
        if any(m["kind"] == "trade" for m in doc["moves"]) and (
            doc.get("deadline") != self.closed
            or (doc.get("window") and doc["window"][0] != self.window[0])
        ):
            reasons.append("trade timing")
        if self.external_stamp(doc["moves"]) != doc.get("external"):
            reasons.append("player coverage")
        # Opening saved plans checks timestamps without replaying optimizations.
        if any(
            impact.freshness_state(t) != "Fresh"
            for t in doc.get("projection_dates", [])
        ):
            reasons.append("lineup coverage")
        return reasons

    def outlook_external(self, moves):
        return value.signature([
            (k, self.catalog.get(k[7:], {}).get("birth_date"))
            for m in moves if m["kind"] in ("add", "swap", "draft")
            for k in m["get"] if k.startswith("player:")
        ])

    def plan(self, name, goal, moves):
        if not name.strip() or len(name) > 64 or goal not in GOALS:
            raise Conflict("Choose a name up to 64 characters and a planning goal.")
        if len(moves) > LIMIT:
            raise Conflict("Save up to 12 moves per plan.")
        first = self.report(True)
        steps = []
        for m in moves:
            old = steps[-1]["after"] if steps else first
            try:
                result = self.advance(m)
            except Conflict as exc:
                result = dict(
                    error=str(exc),
                    label=m.get("description") or "Check the assets for this move",
                )
            after = self.report()
            steps.append(
                dict(
                    after=after,
                    change=diff(old["total"], after["total"]),
                    gain=diff(old["lineup"], after["lineup"]),
                    **result,
                )
            )
        last = self.report(True) if moves else first
        return dict(
            name=name.strip(),
            goal=goal,
            league=self.s["league"],
            rid=self.rid,
            season=self.year,
            stamp=self.at,
            basis=self.stamp,
            first=first,
            last=last,
            steps=steps,
            moves=[dict(m, description=row["label"]) for m, row in zip(moves, steps)],
            external=self.external_stamp(moves),
            outlook_external=self.outlook_external(moves),
            deadline=self.closed,
            window=list(self.window),
            projection_dates=sorted(
                {r["observed"] for r in self.cache.values() if r and r.get("observed")}
            ),
        )

    def trade_check(self, m, goal, altered):
        """Single explicit manual evaluation. No discovery, adoption, recording or writes."""
        from services.personal_rankings import to_trade_id
        from services.trade_intelligence import evaluate_trade_request
        from services.trade_decision import final_decision
        from services.pick_watchlist import pick_key

        rows = []
        ledger = [
            dict(p, current_owner_id=int(self.held[value.pick_id(pick_key(p))]))
            for p in self.data.get("pick_ledger") or []
            if pick_key(p) and value.pick_id(pick_key(p)) in self.held
        ]
        for t in self.data["teams"]:
            rid = t["roster_id"]
            entries = self.teams[str(rid)]["assets"]
            players = [
                dict(
                    self.lookup(k[7:]),
                    id=k[7:],
                    name=a["name"],
                    position=a["group"],
                    roster_slot=a["role"],
                )
                for k, a in entries.items()
                if k.startswith("player:")
            ]
            rows.append(
                dict(
                    t,
                    players=players,
                    picks_owned=[p for p in ledger if p["current_owner_id"] == rid],
                )
            )
        overlay = (
            dict(self.data, teams=rows, pick_ledger=ledger) if altered else self.data
        )
        if altered:
            # A changed roster cannot inherit the real franchise's prepared strength report.
            overlay.pop("team_strength", None)
        package = dict(
            active_roster_id=int(self.rid),
            partner_roster_id=int(m["other"]),
            workflow="create",
            assets_sent=[to_trade_id(k) for k in m["give"]],
            assets_received=[to_trade_id(k) for k in m["get"]],
        )
        if goal != "BALANCED":
            package["strategy"] = goal
        result = evaluate_trade_request(
            overlay, package, projection_reader=self.service
        )["evaluation"]
        decision = final_decision(result)
        verdict = decision["headline"]
        if (altered or self.closed) and decision["qualified"]:
            verdict = "Recheck against actual rosters before pursuing"
        return dict(
            verdict=verdict,
            qualified=bool(decision["qualified"] and not altered and not self.closed),
            qualification=decision.get("qualification") or result.get("major_drawback"),
            stamp=self.at,
        )
