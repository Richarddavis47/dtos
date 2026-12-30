"""Offseason Plan presentation over existing DTOS actions and evidence."""
from src.ui import customer_experience as cx

from urllib.parse import urlencode

from components.front_office_planning import card, counted, details, e, link, n, player_link, route
from services.offseason_plan import SCENARIO, pos_name, scenario_path

ASSET_ACTIONS = {"protect": "Protect in this plan", "open": "Open to moving",
                 "review": "Keep under review", "restore": "Restore DTOS suggestion"}
TASK_ACTIONS = {"working": "In progress", "done": "Mark complete", "deferred": "Defer",
                "dismissed": "Dismiss", "restore": "Restore DTOS suggestion"}
TASK_LABELS = {"recommended": "Recommended", "working": "In progress", "done": "Marked complete",
               "resolved": "Resolved in the current plan", "not_current": "No longer on the current plan",
               "deferred": "Deferred", "dismissed": "Dismissed", "reopened": "Needs attention again"}


def choice_form(controls, key, choices, current=None, condition=""):
    if not controls:
        return ""
    options = "".join(f'<option value="{e(state)}">{e(label)}</option>'
                      for state, label in choices.items() if state != current and (state != "restore" or current))
    fields = {**controls, "choice": key, "condition": condition}
    hidden = "".join(f'<input type="hidden" name="{e(k)}" value="{e(v)}">' for k, v in fields.items())
    return (f'<form class="offseason-choice" method="post" action="/front-offices/planning/preferences">{hidden}'
            f'<label>Planning choice<select name="state" required><option value="">Choose an action</option>{options}</select></label>'
            '<button type="submit" class="ds-action">Save choice</button></form>')


def fold(title, body, key, focus):
    return (f'<details id="{e(key)}"{" open" if key == focus else ""}>'
            f'<summary>{e(title)}</summary>{body}</details>')


def tasks_card(tasks, controls, focus):
    shown, later = [], []
    for row in tasks:
        status, key = row["state"], row["key"]
        status_text = TASK_LABELS[status]
        action = ""
        if "href" in row:
            action = f'<p>{e(row["why"])}</p>' + link(row["href"], row["action"])
        if status == "reopened":
            action = "<p>The current roster or schedule makes this worth another look.</p>" + action
        if status in {"not_current", "resolved"}:
            action += f'<p>Previous choice: {e(TASK_LABELS[row["previous"]])}.</p>'
            if status == "not_current":
                action += "<p>DTOS cannot verify that the original concern was resolved.</p>"
        options = {"restore": "Clear saved choice"} if "href" not in row else TASK_ACTIONS
        action += choice_form(controls, key, options, row.get("previous") or status, row["condition"])
        view = fold(f'{row["title"]} · {status_text}', action, key, focus)
        (later if status in {"done", "deferred", "dismissed", "not_current", "resolved"} else shown).append(view)
    if later:
        past = "".join(later)
        past_views = fold("Completed, deferred and earlier priorities", past, "offseason-later",
                          "offseason-later" if any(f'id="{e(focus)}"' in row for row in later) else focus)
    else:
        past_views = ""
    empty = "<p>No specific change is confirmed. Check lineup coverage before committing picks or players.</p>"
    return card("Your checklist", ("".join(shown) or empty) + past_views)


def show_players(model, controls, focus, ctx):
    sections = []
    for heading, states in (
        ("Build around", {"Core", "Protect"}),
        ("Compare trade returns", {"Shop", "Roster bubble"}),
        ("Keep for now", {"Hold"}),
        ("Develop or review", {"Developmental", "Review"}),
    ):
        group = [row for row in model["players"] if row["label"] in states]
        if not group:
            continue
        html = ""
        for row in group:
            metadata = " · ".join(filter(None, (pos_name(row["position"]), row["role"])))
            body = f'<p>{e(row["reason"])}</p>'
            if row["risk"]:
                body += f'<p class="offseason-risk">{e(row["risk"])}</p>'
            body += f'<p>{e(metadata)} · Neutral Market {n(row["value"], "price missing")}</p>'
            if row["preference"]:
                body += f'<p>Your choice · {e(ASSET_ACTIONS[row["preference"]])}</p>'
            if row["personal"]:
                body += "<p>Your existing Custom protection also applies to this plan.</p>"
            if row["peers"]:
                body += "<ul>" + "".join(
                    f'<li>{e(name)} · {e(pos_name(row["position"]))} {e(need)}. '
                    + (f'Player alone adds {gain:+.2f} projected points before outgoing assets. ' if gain is not None else "")
                    + link(scenario_path(ctx, row["pid"], peer, give=True), "Preview with this team") + '</li>'
                    for peer, name, need, gain in row["peers"]
                ) + "</ul><p>Compare a replacement or draft capital. A roster need alone does not confirm interest.</p>"
            quote = row["evidence"]
            support = f'<p>{e(row["change"])}</p>'
            if sample := quote.get("production"):
                support += f'<p>{n(sample["total"])} Sleeper points across {counted(sample["weeks"], "recorded roster week")}.</p>'
            if quote.get("outproduced"):
                support += f'<p>Outscored {e(quote["outproduced"])} across the same recorded weeks.</p>'
            action = row["action"]
            body += player_link(row["pid"], "Player Details")
            if action and action[0]:
                body += link(action[1] + ("&offseason=1" if action[1].startswith("/trades/") else ""), action[0])
            body += details("What would change this?", support)
            if row["editable"]:
                body += choice_form(controls, row["key"], ASSET_ACTIONS, row["preference"])
            title = f'{row["name"]} · {row["label"]}'
            html += fold(title, body, row["key"], focus)
        section_id = "offseason-players-" + heading.lower().split()[0]
        section_focus = section_id if any(row["key"] == focus for row in group) else focus
        sections.append(fold(f'{heading} · {len(group)}', html, section_id, section_focus))
    body = "".join(sections) or "<p>Load your current roster to review individual players.</p>"
    return '<div id="offseason-roster">' + card("My roster", body) + "</div>"


def show_targets(model):
    items = ""
    for row in model["targets"]:
        actions = link(row["trade"][1] + "&offseason=1", row["trade"][0]) if row["trade"] and row["trade"][0] else ""
        actions += link(row["scenario"], "Preview in Scenario Planner")
        compensation = ("Their lineup may benefit from " + ", ".join(row["counterpart"]) + " depth you can review."
                        if row["counterpart"] else "Compare what they would lose before choosing a return.")
        impacts = ""
        if row["gain"] is not None and row["week"] is not None:
            qualifier = "Provisional · " if row["provisional"] else ""
            impacts = (f'<p>{qualifier}Week {row["week"]} · {row["gain"]:+.2f} projected points with this player added, '
                       'before accounting for what you send.</p>')
        support = f'<p>{e(compensation)}</p>'
        if row["manager_history"]:
            support += f'<p>{e(row["manager_history"])}</p>'
        if sample := row["production_sample"]:
            support += f'<p>{sample["average"]:.2f} actual points per game with a recorded score across {counted(sample["count"], "week")}.</p>'
        if move := row["movement"]:
            support += f'<p>Neutral Market {move["change"]:+,.2f} since {e(cx.eastern_day(move["start"]))}.</p>'
        items += ('<article class="fp-asset"><h3>' + player_link(row["pid"], row["name"]) + '</h3>'
                  f'<p>{e(row["owner"] or "Franchise name pending")} · {e(row["fit"])} · Neutral Market {n(row["value"], "price missing")}</p>'
                  + impacts + f'<p class="offseason-risk">{e(row["risk"])}</p>'
                  + details("Why this target fits", support) + actions + "</article>")
    intro = "<p>These players fit a supported need. Confirm availability and evaluate a package before committing.</p>"
    empty = "<p>No rostered target meets the current position and ownership checks. Review your outlook before opening a search.</p>"
    return '<div id="offseason-targets">' + card("Acquisition targets", intro + items if items else empty) + "</div>"


def show_draft(model, controls, focus):
    body = ""
    for row in model["draft"]:
        year, rnd, _ = row["key"]
        slot = f'Confirmed slot {row["slot"]}' if row["slot"] else row["tier"]
        notes = (f'<p>{e(row["cost"])}</p><p>{e(slot)} · Neutral Market {n(row["value"], "price missing")}</p>'
                 + link(row["path"], "Pick Details"))
        notes += link(SCENARIO + "?" + urlencode({"offseason_pick": row["pref_key"]}), "Preview use of this pick")
        notes += choice_form(controls, row["pref_key"], ASSET_ACTIONS, row["preference"])
        title = f'{year} Round {rnd} · {row["original"]} · {row["label"]}'
        body += fold(title, notes, row["pref_key"], focus)
    if not body:
        body = "<p>No exact owned picks are confirmed in the current league update.</p>"
    return '<div id="offseason-draft">' + card("Draft plan", body + link(route("draft"), "Open Draft War Room")) + "</div>"


def show_capacity(model):
    row = model["capacity"]
    room = row["room"]
    if room is None:
        body = "<p>Active roster space needs confirmed slot settings and roster assignments.</p>"
    else:
        figure = f'{counted(room, "open active spot")}' if room >= 0 else f'{-room} over the configured active limit'
        body = f'<p><strong>{e(figure)}</strong> · {counted(row["active"], "active player")} · {counted(row["bench"], "configured bench spot")}</p>'
    for label, (used, slots) in row["reserves"].items():
        if type(slots) is int:
            note = f"{used} of {slots} used."
            if used > slots:
                note += " Check assignments in Sleeper."
            body += f'<p>{e(label)} · {e(note)}</p>'
    if row["draft_pending"]:
        count = row["draft_pending"]
        body += f'<p>{counted(count, "selection")} recorded after the roster was checked. Recheck capacity once Sleeper updates the roster.</p>'
        if room is not None and count > room:
            body += f'<p class="offseason-risk">If all those selections join the active roster, it would be {count-room} over its configured limit.</p>'
    body += "<p>Future picks alone don't occupy roster spaces. Check eligibility and league exceptions before moving anyone to IR or taxi.</p>"
    return '<div id="offseason-space">' + card("Roster space and reserves", body) + "</div>"


def show_progress(model):
    row = model["progress"]
    if not row:
        body = "<p>Two compatible dated league updates are needed to compare offseason changes.</p>"
    else:
        from src.ui.customer_experience import readable_time
        movement = row["movement"] or {}
        period = f'{readable_time(row["start"])} to {readable_time(row["end"])}'
        body = ''
        if row["comparable"]:
            body += (f'<p><strong>{n(row["start_value"])} → {n(row["end_value"])} Neutral Market</strong>'
                     f' · {row["end_value"] - row["start_value"]:+,.2f}<br><small>{e(period)}</small></p>')
        else:
            body += f'<p class="offseason-risk">Price or ownership coverage changed between {e(period)}. The two totals don’t show a reliable gain or loss.</p>'
        if None not in row["picks"]:
            body += f'<p>Exact picks held · {row["picks"][0]} → {row["picks"][1]}</p>'
        new = ", ".join(row["added"]) or "None identified"
        gone = ", ".join(row["gone"]) or "None identified"
        more = '<p>The first date is the earliest comparable saved update in this view.</p>' + f'<p>Added to the recorded roster · {e(new)}</p><p>Removed from the recorded roster · {e(gone)}</p>'
        if movement:
            more += f'<p>Comparable held players {movement["held_players"]:+,.2f} · held picks {movement["held_picks"]:+,.2f}</p>'
            more += "".join(f'<p>{e(group)} · {amount:+,.2f}</p>' for group, amount in movement["components"].items())
            if movement["excluded"]:
                more += f'<p>{counted(len(movement["excluded"]), "asset")} excluded from comparable price movement.</p>'
        body += details("See roster and value changes", more)
    return '<div id="offseason-progress">' + card("Offseason progress", body + link(route("value"), "Review Franchise Value")) + "</div>"


def render_offseason(ctx, own, model, controls, query, evidence):
    rid = ctx["rid"]
    timing, title, _ = model["phase"]
    visible = [t for t in model["priorities"] if t["state"] in {"recommended", "working", "reopened"}]
    first = visible[0] if visible else None
    body = f'<p class="fp-caption">{e(title)}</p><h3>{e(model["direction"])}</h3>'
    if first:
        body += f'<p><strong>{e(first["title"])}</strong></p>' + link(first["href"], first["action"])
    elif timing == "saved":
        body += "<p>Update the league before acting on roster recommendations from this saved plan.</p>"
    else:
        body += "<p>Keep your options open while you check the roster and remaining picks.</p>"
        body += link("#offseason-roster", "Review my roster")
    if controls and query.get("saved") == "yes":
        body += '<p role="status">Planning choice saved.</p>'
    if goal := ctx["goal"]:
        body += f'<p>Your saved goal · <strong>{e(goal.title())}</strong>.</p>'
        if model["goal"] and model["goal"] != goal:
            body += "<p>The roster assessment points in a different direction. Compare both paths in Scenario Planner before committing key assets.</p>"
            body += link(SCENARIO + "?" + urlencode({"offseason_goal": model["goal"]}), "Preview this direction")
    if model["strength"]:
        body += f'<p>Current strength · {e(model["strength"])}.</p>'
    if risk := next((t for t in visible if t["key"].startswith(("task:depth", "task:replace", "task:capacity", "task:first"))), None):
        if risk is not first:
            body += f'<p class="offseason-risk">{e(risk["why"])}</p>'
    if timing == "postseason":
        body += '<p class="offseason-risk">Check the bracket in Sleeper before committing to offseason changes.</p>'
    if model["window"][0] != "open":
        body += f'<p class="offseason-risk">{e(model["window"][1])} The Calculator remains available for planning.</p>'
    capital = (model["structure"] or {}).get("capital", {})
    if capital and all(year["complete"] for year in capital.values()):
        body += "<p>First-round flexibility · " + " · ".join(
            f'{e(year)}: {row["firsts"]}' for year, row in capital.items()) + ".</p>"
    else:
        body += "<p>Future pick totals need complete ownership records.</p>"
    completed = sum(t["state"] in {"done", "resolved"} for t in model["priorities"])
    if completed:
        body += f'<p>{counted(completed, "completed or resolved priority")} saved in your checklist.</p>'
    body += link(route("window"), "Three-season outlook")
    body += '<nav class="offseason-nav" aria-label="Offseason plan sections">' + "".join(link(url, label) for url, label in [
        ("#offseason-roster", "My roster"), ("#offseason-targets", "Targets"), ("#offseason-draft", "Draft plan"),
        ("#offseason-progress", "Progress"),
    ]) + "</nav>"
    search = link(f"/trades/recommended?front_office={rid}&offseason=1", "Set up a trade search") if timing != "saved" and model["window"][0] != "future" else ""
    tools = card("Test a move", search + link(f"/trades/calculator?front_office={rid}", "Open Calculator")
                 + link("/front-offices/roster-space", "Plan roster space") + link(SCENARIO, "Scenario Planner") + link("/front-offices#potential-partners", "Explore trade partners")
                 + link("/market/opportunities", "Market Opportunities"))
    focus = query.get("choice", "")
    if model["past_assets"] and controls:
        inactive = "".join(f'<p>{e(ASSET_ACTIONS[status])} · Former {"player" if key.startswith("player:") else "pick"}</p>'
                           + choice_form(controls, key, {"restore": "Clear this choice"}, status)
                           for key, status in model["past_assets"])
        tools += details("Choices for assets you no longer hold", inactive)
    return ('<div class="offseason-plan">' + card("Offseason overview", body)
            + tasks_card(model["priorities"], controls, focus)
            + show_players(model, controls, focus, ctx) + show_targets(model)
            + show_draft(model, controls, focus) + show_capacity(model) + show_progress(model)
            + tools + evidence + "</div>")
