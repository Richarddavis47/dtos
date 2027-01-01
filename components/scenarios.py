"""Private, phone-first scenario presentation. All changes require an explicit form."""
from src.ui import customer_experience as cx

from urllib.parse import urlencode
from components.front_office_planning import e, card, details, metric, grid, link, route
from components.franchise_value import fmt
from services.scenario_planner import GOALS, diff, label
from components.outlook_structure import scenario_changes
from services.franchise_value import percentage

PATH = "/front-offices/scenarios"
TYPES = {
    "trade": "Trade players or picks",
    "swap": "Add and drop",
    "add": "Add a free agent",
    "drop": "Drop a player",
    "draft": "Select a rookie",
    "reserve": "Reserve a pick by position",
    "ir": "Move to injured reserve",
    "activate": "Activate a reserve",
    "taxi": "Plan a taxi placement",
}


def address(**q):
    return PATH + "?" + urlencode(q)


def hid(k, v):
    return f'<input type="hidden" name="{e(k)}" value="{e(v)}">'


def submit(text):
    return f'<button class="ds-action" type="submit">{e(text)}</button>'


def select(k, title, options, chosen=""):
    prompt = (
        '<option value="">Choose an option</option>'
        if k in ("give", "get", "position") and chosen not in options
        else ""
    )
    return (
        f'<label>{e(title)}<select name="{e(k)}" required>{prompt}'
        + "".join(
            f'<option value="{e(v)}"{" selected" if v == chosen else ""}>{e(t)}</option>'
            for v, t in options.items()
        )
        + "</select></label>"
    )


def form(ctx, action, text, doc=None, body="", **args):
    fields = {**ctx["hidden"], "op": action, **args}
    if doc:
        fields.update(sid=doc["sid"], revision=doc["revision"])
    return (
        f'<form method="post" action="{PATH}">'
        + "".join(hid(k, v) for k, v in fields.items())
        + body
        + submit(text)
        + "</form>"
    )


def shell(ctx, body):
    from src.ui.collection import record_heading, crest
    identity = record_heading(ctx['name'], 'Preview only · ' + str(ctx['hidden']['season']),
                              icon=crest(ctx['name']), note=ctx['league'])
    return (
        '<link rel="stylesheet" href="/static/css/franchise-planning.css"><div class="fp sp" data-scenario-planner>'
        + identity
        + body
        + "</div>"
    )


def naming(name, goal):
    return (
        f'<label>Scenario name<input required maxlength="64" name="name" value="{e(name)}"></label>'
        + select("goal", "Planning goal", GOALS, goal)
    )


def timing(window):
    return '<p class="sp-warn">' + e(window[1]) + '</p>' if window else ""


def applies(plan):
    return any(m["kind"] == "trade" for m in plan["moves"])


def home(ctx, plans):
    top = "<p>Try trades, draft picks and roster moves without changing your actual team.</p>"
    top += timing(ctx.get("window"))
    focus = ctx.get("offseason_focus")
    handoff = ""
    if focus:
        top += f'<p><strong>From Offseason Plan · {e(focus["name"])}</strong>. Open a scenario to review the move.</p>'
        handoff = "".join(hid(k, v) for k, v in focus["query"].items())
    elif ctx.get("offseason_unconfirmed"):
        top += '<p class="sp-warn">The selected asset could not be confirmed on that team. Recheck your Offseason Plan.</p>'
    top += form(
        ctx, "create", "Create scenario", body=naming("My offseason", ctx["goal"]) + handoff
    )
    top += link(route("plan"), "Offseason Plan")
    launch = card("Start with your current team", top)
    if not plans:
        return launch + card(
            "Saved scenarios",
            "<p>No plans saved yet. Create your first plan to compare it with your current team.</p>",
        )
    choices = ""
    for index, p in enumerate(plans):
        target = {}
        if focus:
            target = dict(kind=focus["kind"], **focus["query"])
            if focus.get("other"):
                target["other"] = focus["other"]
        choices += (
            f'<div class="sp-item"><label><input type="checkbox" name="plan{index}" value="{e(p["sid"])}">{e(p["name"])}</label>'
            + (timing(ctx.get("window")) if p.get("has_trade") else "")
            + link(address(sid=p["sid"], **target), "Open plan")
            + "</div>"
        )
    prompt = ("Select your saved plan to compare it with your current team."
              if len(plans) == 1 else "Choose up to three plans to compare with your current team.")
    return card(
        "Your plans",
        f'<form method="get" action="{PATH}"><p>{prompt}</p>{choices}{submit("Compare scenarios")}</form>',
    ) + launch


def num(n, unit=""):
    return fmt(n) + unit if n is not None else "Needs more data"


def signed(v):
    if v is None:
        return "No comparison"
    return f'<span class="sp-{"up" if v > 0 else "down" if v < 0 else "even"}">{fmt(v, True) if v else "0 · even"}</span>'


def rank(s):
    b = s["bounds"]
    if s["rank"]:
        return f"#{s['rank']} of {s['teams']}"
    if b:
        return (
            f"#{b['best']}–#{b['worst']} possible"
            if b["best"] != b["worst"]
            else f"#{b['best']} fixed"
        )
    return "Ownership incomplete"


def summary(doc, window=None):
    a, b = doc["first"], doc["last"]
    gain = diff(a["lineup"], b["lineup"])
    money = diff(a["total"], b["total"])
    picks = (
        diff(a["firsts"], b["firsts"]) if a["inventory"] and b["inventory"] else None
    )
    errors = [i + 1 for i, row in enumerate(doc["steps"]) if row.get("error")]
    risks = []
    if errors:
        risks.append(
            "Fix skipped moves "
            + ", ".join(map(str, errors))
            + ". Other valid moves are included."
        )
    if b["room"] is not None and b["room"] < 0:
        risks.append(
            f"Open {-b['room']} more active roster "
            + ("spot." if b["room"] == -1 else "spots.")
        )
    if b["room"] is None:
        risks.append("Check roster limits and reserve assignments in Sleeper.")
    if b.get("blockers"):
        risks.extend(b["blockers"])
    if any(item[-1] for item in b["roster"]):
        risks.append("Reserved picks keep their value until you choose a rookie.")
    if b["weekly"] and b["weekly"].get("known") is not None:
        risks.append(
            "The listed starters cover only players with verified projections."
        )
    if picks and picks < 0:
        risks.append(
            "You give up your last first-round pick."
            if b["firsts"] == 0
            else f"You have {-picks} fewer first-round picks."
        )
    if b["positions"].get("QB", 0) < a["positions"].get("QB", 0):
        risks.append("Fewer active quarterbacks. Check bye coverage before moving one.")
    if money is None:
        risks.append(
            f"{b['priced'][1]} of {b['priced'][2]} known assets priced. A subtotal cannot establish a gain."
        )
    elif money < 0:
        risks.append(f"Neutral value falls by {fmt(-money)} points.")
    if not b["inventory"]:
        risks.append("The full pick inventory could not be confirmed.")
    if gain is None:
        risks.append(
            "A complete projected lineup comparison needs fresh eligible starters. Next season is not projected."
        )
    elif gain < 0:
        risks.append(
            f"Your best Week {b['week']} lineup loses {fmt(-gain)} projected points."
        )
    restriction = ""
    if applies(doc):
        saved = doc.get("window")
        if not saved and doc.get("deadline"):
            saved = ("future", doc["deadline"])
        restriction = timing(window or saved)
        if saved and window and saved[0] != window[0]:
            risks.append("When saved · " + saved[1])
    for step in doc["steps"]:
        if step.get("partner_room") is not None and step["partner_room"] < 0:
            risks.append(step["partner"] + " needs another roster move at this step.")
        assessment = step.get("assessment")
        if assessment and assessment["verdict"] not in (
            "WORTH PURSUING",
            "SMASH ACCEPT",
        ):
            risks.append("Check the trade review · " + assessment["verdict"])
    if not doc["moves"]:
        title = "Your current team is the starting point"
    elif errors:
        title = "Review the affected moves"
    elif gain and gain > 0:
        title = f"Your Week {b['week']} starters gain {fmt(gain)} projected points"
    elif picks and picks > 0:
        title = f"You add {picks} first-round " + ("pick" if picks == 1 else "picks")
    elif money and money > 0:
        title = "Your team gains " + fmt(money) + " Neutral points"
    elif gain is not None and gain < 0:
        title = "Your starting lineup gets thinner"
    elif money is not None and money == 0:
        title = "Neutral value stays even"
    else:
        title = "Review the trade-offs before deciding"
    if errors:
        action = "Edit the first skipped move or undo the last change."
    elif not doc["moves"]:
        action = "Add one move to see what changes."
    elif b["room"] is not None and b["room"] < 0:
        action = "Test a drop or an eligible reserve move."
    elif doc["goal"] == "REBUILD":
        action = "Compare the firsts left in each year before committing capital."
    elif doc["goal"] == "WIN NOW" and gain is None:
        action = "Compare available depth and prices until projections are complete."
    elif doc["goal"] == "WIN NOW":
        action = "Check the points gained against the depth and picks you give up."
    else:
        action = "Compare an alternative that keeps more of your core roster."
    pct = percentage(b["total"], a["total"])
    return (
        restriction + f"<h3>{e(title)}</h3><p>{e(action)}</p>"
        + grid(
            [
                metric(
                    "Neutral change",
                    signed(money) + (f" ({pct:+.1f}%)" if pct is not None else ""),
                ),
                metric(
                    "Starting points · Week " + str(b["week"] or "pending"),
                    signed(gain),
                ),
                metric(
                    "First-round picks",
                    str(b["firsts"]) if b["inventory"] else "Check holdings",
                ),
                metric("Open active spots", num(b["room"])),
            ]
        )
        + "".join(f'<p class="sp-warn">{e(w)}</p>' for w in risks)
    )


def outlook(doc, window=None, stale=False):
    from services.offseason_plan import scenario_priority_effect

    a, b = doc["first"], doc["last"]
    before = {k: n for k, n, *_ in a["roster"]}
    after = {k: n for k, n, *_ in b["roster"]}
    copy = ""
    for text, names, other in [("Added", after, before), ("Moved out", before, after)]:
        diff_names = [n for k, n in names.items() if k not in other]
        if diff_names:
            copy += f"<p>{text} · {e(', '.join(diff_names))}</p>"
    strengths = []
    for pos in sorted(a["positions"].keys() | b["positions"].keys()):
        n = diff(a["positions"].get(pos, 0), b["positions"].get(pos, 0))
        if n:
            strengths.append(f"{pos} {n:+d}")
    if strengths:
        copy += "<p>Active depth · " + e(", ".join(strengths)) + "</p>"
    if b["inventory"] and a["inventory"]:
        years = sorted(a["years"].keys() | b["years"].keys())
        if years:
            copy += (
                "<p>Picks kept by year · "
                + e(
                    " · ".join(
                        f"{y} {a['years'].get(y, 0)} → {b['years'].get(y, 0)}"
                        for y in years
                    )
                )
                + "</p>"
            )
        if b["first_years"]:
            copy += (
                "<p>Firsts to build with · " + e(", ".join(b["first_years"])) + "</p>"
            )
        elif a["firsts"]:
            copy += "<p>No firsts left to select a rookie or trade up.</p>"
    if a["top"] is not None and b["top"] is not None:
        copy += (
            f"<p>Value in your top three assets · {a['top']:.1f}% → {b['top']:.1f}%</p>"
        )
    if b["weekly"] and b["weekly"].get("points") is not None:
        copy += f"<p>{b['active'] - len(b['weekly']['starters'])} active players outside your projected starters. Check bye and injury cover.</p>"
    copy += "<p>Use these picks and depth changes to plan the next three years. Longer-term results depend on future drafts, injuries and player roles.</p>"
    structure = scenario_changes(a.get("structure"), b.get("structure"))
    if structure:
        if stale:
            structure = '<p class="sp-warn">Future roster comparison at assessment. Refresh to compare with today’s team.</p>' + structure
        if applies(doc):
            structure = timing(window or doc.get("window")) + structure
    notes = scenario_priority_effect(a, b) if not stale and not any(step.get("error") for step in doc["steps"]) else []
    offseason = ""
    if notes:
        text = "".join(f"<p>{e(note)}</p>" for note in notes)
        if applies(doc) and window and window[0] != "open":
            text += timing(window)
        offseason = card("Offseason priorities in this preview", text + link(route("plan"), "Review Offseason Plan"))
    return offseason + structure + details("What changed and future flexibility", copy)


def numbers(s):
    change = [
        (
            "Neutral Market" if s["total"] is not None else "Priced subtotal",
            fmt(s["priced"][0]),
        ),
        ("Dynasty Value", rank(s)),
        ("Players", num(s["players"])),
        ("Draft picks", num(s["capital"])),
        ("Week " + str(s["week"] or "pending") + " starters", num(s["lineup"])),
        ("Active spots open", num(s["room"])),
        ("Firsts held", str(s["firsts"]) if s["inventory"] else "Incomplete"),
    ]
    if s.get("method"):
        change.append(("Custom · " + s["method"], num(s["custom"])))
    if s["share"] is not None:
        change.append(("League value", f"{s['share']:.2f}%"))
    if s.get("remaining") is not None:
        change.append(
            (
                f"Regular season · Weeks {s['weeks'][0]}–{s['weeks'][-1]}",
                num(s["remaining"]),
            )
        )
    return grid([metric(title, e(v)) for title, v in change])


def breakdown(s):
    weekly = s["weekly"] or {}
    line = ""
    if weekly.get("count"):
        line += f"<p>{weekly['count']} missing projections or uncertain starters including {e(', '.join(weekly['missing']))}. A full total is withheld.</p>"
    if weekly.get("observed"):
        line += f"<p>Oldest included projection · {e(cx.readable_time(weekly['observed']))}</p>"
    if weekly.get("out"):
        line += "<p>Bye or absent · " + e(", ".join(weekly["out"])) + "</p>"
    if weekly.get("starters"):
        line += (
            (
                "<p>Supported starters only</p>"
                if weekly.get("count")
                else "<p>Best projected lineup under league rules</p>"
            )
            + "<ul>"
            + "".join(
                f"<li>{e(slot.replace('_', ' ').title() if '_' in slot else slot)} · {e(name)} · {fmt(pts)}</li>"
                for slot, name, pts in weekly["starters"]
            )
            + "</ul>"
        )
    if weekly.get("age"):
        line += f"<p>Average age in this lineup · {weekly['age']}</p>"
    if s["best_ball"]:
        line += "<p>Best ball sets the scoring lineup from actual results. This is a projection.</p>"
    if s["remaining"] is None:
        line += "<p>Some remaining weeks lack a full lineup or a verified regular-season schedule.</p>"
    body = details(
        "Projected starters and coverage",
        line
        + "<p>Current-season Sleeper projections only. This preview ignores execution timing and leaves submitted starters alone.</p>",
    )
    mix = f"<p>IR {s['ir']} · Taxi {s['taxi']}"
    for role, n in s["reserves"].items():
        if type(n) is int:
            mix += f" · {role} limit {n}"
    if s["ages"]:
        mix += f" · Average age {s['average']} across {s['ages']} known ages"
    mix += "</p>"
    if s["top"] is not None:
        mix += f"<p>Your top three assets hold {s['top']:.1f}% of team value.</p>"
    for pos, (v, n, total, complete) in sorted(s["distribution"].items()):
        mix += (
            f"<p>{e(pos)} · {s['positions'].get(pos, 0)} active · {fmt(v)} points"
            + ("" if complete else f" from {n} of {total}")
            + "</p>"
        )
    picks = []
    players = []
    for key, name, role, v, basis, intent in s["roster"]:
        row = f"<li>{e(name)} · {fmt(v) if v is not None else 'No current price'}"
        if key.startswith("pick:"):
            picks.append(
                row
                + (" · " + e(basis) if basis else "")
                + (" · Reserved for " + e(intent) if intent else "")
                + "</li>"
            )
        else:
            players.append(
                row + (" · " + e(role) if role in ("IR", "Taxi") else "") + "</li>"
            )
    return (
        body
        + details("Position depth and value", mix)
        + details(
            f"Picks by season ({s['picks']})",
            "<p>"
            + e(" · ".join(f"{y} × {n}" for y, n in sorted(s["years"].items())))
            + "</p><ul>"
            + "".join(picks)
            + "</ul>",
        )
        + details(f"Players ({len(players)})", "<ul>" + "".join(players) + "</ul>")
    )


def decision(first, plans, window):
    """Report metric leaders. Prefer a plan only for a strict gain without measured sacrifices."""
    teams = [first] + [p["last"] for p in plans]
    goals = {p["goal"] for p in plans}
    same_week = bool(first["week"]) and all(t["week"] == first["week"] for t in teams)
    same_span = bool(first["weeks"]) and all(t["weeks"] == first["weeks"] for t in teams)
    keys = {"total": "Neutral value", "capital": "draft value", "firsts": "first-round picks",
            "room": "open active spots"}
    if same_week:
        keys["lineup"] = f"Week {first['week']} projected points"
    if same_span:
        keys["remaining"] = "remaining regular-season points"
    names = ["Keep your team"] + [p["name"] for p in plans]
    def label(i):
        text = e(names[i])
        if i and applies(plans[i-1]) and window and window[0] != "open":
            text += " · " + e(window[1])
        return text
    results, leaders = [], {}
    for key, title in keys.items():
        values = [t[key] for t in teams]
        if None in values or (key == "firsts" and not all(t["inventory"] for t in teams)):
            continue
        top = max(values)
        leaders[key] = [i for i,v in enumerate(values) if v == top]
        if len(leaders[key]) == 1 and key != "room":
            results.append(f"<li>{title} · {fmt(top)} · {label(leaders[key][0])}</li>")
    goal = next(iter(goals)) if len(goals) == 1 else None
    priority = {"WIN NOW":"lineup", "REBUILD":"firsts", "RETOOL":"capital", "BALANCED":"total"}.get(goal)
    finding = "No clear winner. Compare the benefits and costs below." if goal else "Different goals. Compare individual results instead."
    if (priority and same_week and same_span and set(leaders) == set(keys)
            and len(leaders[priority]) == 1):
        i = leaders[priority][0]
        best = teams[i]
        plan = plans[i-1] if i else None
        blocked = (best["room"] < 0 or best["blockers"] or
            any(best["positions"].get(k, 0) < n for k,n in first["positions"].items()) or
            (plan and any(
                m["kind"] not in ("trade", "drop", "activate")
                or (m["kind"] == "trade" and (
                    not window or window[0] != "open"
                    or not (step.get("assessment") or {}).get("qualified")
                    or step.get("partner_room") is None or step["partner_room"] < 0
                ))
                for m, step in zip(plan["moves"], plan["steps"])
            )))
        if not blocked and all(i in rows for rows in leaders.values()):
            finding = ("Keeping your team leads" if not i else label(i) + " leads") + " for " + e(GOALS[goal]) + " on these measures."
    if not same_week or "lineup" not in leaders:
        finding += " We need matching weekly projections to compare starters."
    return '<div class="fp-card"><h3>' + finding + '</h3>' + ("<ul>" + "".join(results) + "</ul>" if results else "") + "</div>"


def comparison(ctx, plans, stale):
    if not plans:
        return home(ctx, [])
    first = plans[0]["first"]
    same = not any(stale) and all(
        p["basis"] == plans[0]["basis"]
        and p["first"] == first
        and not any(x.get("error") for x in p["steps"])
        for p in plans
    )
    body = ""
    if same:
        body += card("Current team", numbers(first) + breakdown(first))
        finding = decision(first, plans, ctx.get("window"))
    else:
        body = '<p class="sp-warn">These plans need matching team, pricing and projection evidence and valid moves. Compare each saved result only with its own starting point.</p>'
    for p, why in zip(plans, stale):
        text = f"<p>{e(GOALS[p['goal']])} · {e(cx.eastern_day(p['stamp']))}</p>"
        if why:
            text += (
                '<p class="sp-warn">Changed since saving · '
                + e(", ".join(why))
                + "</p>"
            )
        if not same:
            text += details("Starting team at save", numbers(p["first"]))
        body += card(
            p["name"],
            text
            + summary(p, ctx.get("window"))
            + outlook(p, ctx.get("window"), bool(why) or not same)
            + numbers(p["last"])
            + breakdown(p["last"])
            + (timing(ctx.get("window")) if p.get("has_trade") else "")
            + link(address(sid=p["sid"]), "Open plan"),
        )
    return link(PATH, "All scenarios") + (finding if same else "") + '<div class="sp-compare">' + body + "</div>"


def moves(ctx, doc, stale):
    body = ""
    for i, (m, r) in enumerate(zip(doc["moves"], doc["steps"])):
        text = f"<strong>{i + 1}. {e(TYPES[m['kind']])}</strong><p>{e(r['label'])}</p>"
        if stale and m["kind"] == "trade":
            text += timing(ctx.get("window"))
        if r.get("error"):
            text += f'<p class="sp-warn">Skipped · {e(r["error"])}</p>'
        else:
            if r.get("note"):
                prior = "At save · " if stale and m["kind"] == "trade" else ""
                text += '<p class="sp-warn">' + prior + e(r["note"]) + "</p>"
            text += (
                "<p>Neutral change "
                + signed(r["change"])
                + " · Starting points "
                + signed(r["gain"])
                + "</p>"
            )
            if r.get("partner"):
                text += f"<p>{e(r['partner'])} · Starting points {signed(r['partner_delta'])} · {num(r['partner_room'])} open spots</p>"
            text += details("Team after this move", numbers(r["after"]))
        if m.get("original"):
            text += "<p>Original review only · " + e(m["original"]) + "</p>" + original_advice(m)
        if r.get("assessment"):
            x = r["assessment"]
            text += (
                "<p>Neutral trade review · "
                + e(x["verdict"])
                + " · "
                + e(cx.eastern_day(x["stamp"]))
                + "</p>"
            )
            if x.get("qualification"):
                text += "<p>" + e(x["qualification"]) + "</p>"
        elif m["kind"] == "trade":
            text += "<p>Modeled only. No qualified offer is implied.</p>"
        if not stale:
            if m["kind"] == "trade" and not r.get("error"):
                text += form(ctx, "evaluate", "Check both teams", doc, index=i)
            text += link(
                address(
                    sid=doc["sid"], edit=i, kind=m["kind"], other=m.get("other", "")
                ),
                "Edit move",
            ) + form(ctx, "remove", "Remove move", doc, index=i)
        body += '<div class="sp-step">' + text + "</div>"
    return card("Move history", body) if body else ""


def plan(ctx, p, stale):
    intro = (
        link(PATH, "All scenarios")
        + f"<p>{e(GOALS[p['goal']])} · Assessed {e(cx.readable_time(p['stamp']))} · Private</p>"
    )
    if stale:
        intro += (
            '<p class="sp-warn">Saved results only. Changes to '
            + e(", ".join(stale))
            + " need review. Your original stays saved.</p>"
            + form(ctx, "preview", "Review updated copy", p)
        )
    else:
        intro += link(address(sid=p["sid"], kind="trade"), "Add move")
        if p["undo"]:
            intro += form(ctx, "undo", "Undo last edit", p)
    body = card(p["name"], intro + summary(p, ctx.get("window")))
    if not stale:
        body += details(
            "Manage scenario",
            form(ctx, "rename", "Save name and goal", p, naming(p["name"], p["goal"]))
            + form(ctx, "reset", "Reset moves (undo available)", p),
        )
    body += details(
        "Duplicate or delete",
        form(ctx, "duplicate", "Duplicate scenario", p)
        + form(
            ctx,
            "delete",
            "Delete scenario",
            p,
            '<label><input type="checkbox" name="confirm" required value="yes">Delete this plan permanently</label>',
        ),
    )
    body += outlook(p, ctx.get("window"), bool(stale)) + moves(ctx, p, stale)
    body += (
        '<div class="sp-compare">'
        + card(
            "Starting team" if stale else "Current team",
            numbers(p["first"]) + breakdown(p["first"]),
        )
        + card("Your scenario", numbers(p["last"]) + breakdown(p["last"]))
        + "</div>"
    )
    body += (
        link(route("window"), "Current competitive window")
        + link(route("plan"), "Offseason Plan")
        + link(route("draft"), "Draft War Room")
        + link("/trades/create", "Calculator")
    )
    return body


def editor(ctx, p, sim, q, index, shortlist):
    kind = q.get("kind", "trade")
    m = p["moves"][index] if index < len(p["moves"]) else {}
    give = m.get("give", [])
    get = m.get("get", [])
    mine = sim.teams[sim.rid]["assets"]
    partners = {r: t["name"] for r, t in sim.teams.items() if r != sim.rid}
    other = q.get("other") if q.get("other") in partners else next(iter(partners), "")
    head = link(address(sid=p["sid"]), "Return to plan")
    menu = (
        hid("sid", p["sid"])
        + hid("edit", index)
        + select("kind", "Move type", TYPES, kind)
        + select("other", "Trading partner", partners, other)
    )
    head += f'<form action="{PATH}" method="get">{menu}{submit("Show options")}</form>'
    if kind == "trade":
        head += timing(sim.window)
    focus = ctx.get("offseason_focus")
    if focus and not m and kind == focus["kind"]:
        asset = focus["asset"]
        eligible = (asset in mine if focus["side"] == "give" else
                    other == focus.get("other") and asset in sim.teams.get(other, {}).get("assets", {}))
        if eligible and (kind != "trade" or other == focus.get("other")):
            if focus["side"] == "give":
                give = [asset]
            else:
                get = [asset]
            head += f'<p>From Offseason Plan · <strong>{e(focus["name"])}</strong>. Review the move before saving.</p>'
        else:
            head += '<p class="sp-warn">The selected asset is no longer held by that team after this plan’s earlier moves.</p>'
    if kind == "trade" and shortlist:
        options = {
            x["offer_id"]: x["snapshot"]["target"]["label"]
            + " · "
            + cx.eastern_day(x["evaluated_at"])
            for x in shortlist
        }
        head += details(
            "Use a saved Trade For offer",
            form(
                ctx,
                "shortlist",
                "Preview offer",
                p,
                select("offer", "Saved offer", options),
                index=index,
            ),
        )

    def choice(k, a):
        return label(a) + (
            " · " + fmt(a["value"]) if a["value"] is not None else " · No price"
        )

    def checks(name, title, items, preset):
        rows = "".join(
            f'<label><input type="checkbox" name="{name}" value="{e(k)}"{" checked" if k in preset else ""}>{e(choice(k, a))}</label>'
            for k, a in sorted(items.items())
        )
        return f"<fieldset><legend>{e(title)}</legend>{rows or 'No confirmed assets'}</fieldset>"

    if kind == "trade":
        body = (
            "<p>Choose assets on both sides. Save move changes this plan only.</p>"
            + checks("give", "You send", mine, give)
            + checks(
                "get",
                "You receive from " + partners.get(other, ""),
                sim.teams.get(other, {}).get("assets", {}),
                get,
            )
        )
    else:
        body = ""
        if kind != "add":
            pick = kind in ("draft", "reserve")
            options = {
                k: choice(k, a)
                for k, a in mine.items()
                if k.startswith("pick:") == pick
            }
            if not options:
                return head + "<p>No matching assets held at this step.</p>"
            body += select(
                "give",
                "Your pick" if pick else "Your player",
                options,
                next(iter(give), ""),
            )
        if kind == "reserve":
            body += select(
                "position",
                "Plan for",
                {k: k for k in ("QB", "RB", "WR", "TE", "K", "DEF", "DL", "LB", "DB")},
                m.get("position"),
            )
        if kind == "draft":
            options = {
                "player:" + pid: r["name"] + " · " + r["pos"]
                for pid, r in sim.rookies.items()
                if "player:" + pid not in sim.held and "player:" + pid not in sim.used
            }
            if not options:
                return (
                    head
                    + "<p>No unselected rookies are confirmed for this class. Reserve a pick by position instead.</p>"
                )
            body += select(
                "get",
                f"Assumed rookie · {sim.room['class_year']}",
                options,
                next(iter(get), ""),
            )
        if kind in ("add", "swap"):
            term = q.get("q", "").strip().casefold()[:60]
            head += (
                f'<form method="get" action="{PATH}">'
                + hid("sid", p["sid"])
                + hid("edit", index)
                + hid("kind", kind)
                + f'<label>Free agent name<input name="q" minlength="2" required value="{e(term)}"></label>'
                + submit("Find players")
                + "</form>"
            )
            options = {}
            if get and get[0] not in sim.held and (chosen := sim.foreign(get[0][7:])):
                options[get[0]] = choice(get[0], chosen)
            if len(term) >= 2 and sim.members:
                for pid, row in sim.catalog.items():
                    if not isinstance(row, dict) or not isinstance(pid, str):
                        continue
                    key = "player:" + pid
                    if (
                        key not in sim.held
                        and pid not in sim.rookies
                        and term in str(row.get("full_name") or "").casefold()
                        and row.get("position")
                    ):
                        options[key] = (
                            row["full_name"]
                            + " · "
                            + row["position"]
                            + " · "
                            + (row.get("team") or "Team pending")
                        )
                        if len(options) >= 30:
                            break
            if not options:
                return (
                    head
                    + "<p>Search for a confirmed unrostered player. Waiver priority and budget still apply.</p>"
                )
            body += select("get", "Player to add", options, next(iter(get), ""))
    return head + card(
        TYPES[kind],
        form(
            ctx,
            "move",
            "Save move",
            p,
            body,
            kind=kind,
            index=index,
            other=other if kind == "trade" else "",
        ),
    )


def original_advice(move):
    review = move.get("original_advice")
    if not review:
        return ""
    plan = review.get("decision") or {}
    terms = review.get("offer_comparison") or {}
    lines = [plan.get("headline") or terms.get("title"), plan.get("reason") or terms.get("reason"),
             plan.get("next_step") or terms.get("stop"), review.get("partner")]
    depth = review.get("decision_depth") or {}
    strategy = depth.get("strategy") or {}
    lines.extend([strategy.get("lead"), *strategy.get("lines", [])])
    for side, team_name in [("active", "Your team"), ("partner", "Their team")]:
        facts = depth.get(side)
        if facts:
            lines.extend([team_name, facts.get("alert"), *facts.get("lines", [])])
    return details("Recorded trade advice", "".join("<p>" + e(line) + "</p>" for line in lines if line))


def import_review(ctx, plans, sim, m, packed, doc=None, index=None):
    def assets(keys):
        return "".join(f"<li>{e(sim.initial.get(k, 'Ownership needs review'))}</li>" for k in keys)

    text = (
        '<link rel="stylesheet" href="/static/css/trade_workspace.css">'
        '<section class="tw-studio"><div class="tw-saved-sides">'
        '<section><h3>Send</h3><ul>'
        + assets(m["give"])
        + '</ul></section><section><h3>Receive</h3><ul>'
        + assets(m["get"])
        + '</ul></section></div></section><p>Original review · '
        + e(m["original"])
        + "</p>" + original_advice(m)
        + "<p>Ownership and prices will be checked again. The original verdict applies only to the reviewed offer.</p>"
    )
    if not doc:
        text += scenario_changes(*sim.offer_structure(m))
        text += form(
            ctx,
            "import",
            "Start new scenario",
            body=naming("Trade plan", ctx["goal"]),
            packed=packed,
        )
        for p in plans:
            text += form(ctx, "import", "Add to " + p["name"], p, packed=packed)
    else:
        text += form(
            ctx, "import", "Save to this scenario", doc, packed=packed, index=index
        )
    return card("Add to scenario", timing(sim.window) + text)
