"""Compact views and safe contextual links for Decision History."""

from html import escape
from urllib.parse import parse_qs, quote, urlencode, urlsplit

from services.decision_history import KINDS
from src.ui.customer_experience import readable_time

PATH = "/front-offices/decisions"


def decision_return(value, league):
    if not value or len(value) > 460 or any(character in value for character in "\r\n\\"):
        return None
    try:
        parts = urlsplit(value)
        league_ids = parse_qs(parts.query, max_num_fields=16).get("history_league")
    except ValueError:
        return None
    if (parts.scheme or parts.netloc or parts.path != PATH or parts.fragment
            or league_ids != [str(league)]):
        return None
    return value


def decision_url(**params):
    if "league" in params:
        params["history_league"] = params.pop("league")
    values = {key: value for key, value in params.items() if value is not None and value != ""}
    return PATH + ("?" + urlencode(values) if values else "")


def decision_link(label="Decision History", **params):
    return f'<a class="ds-action" href="{escape(decision_url(**params), quote=True)}">{escape(label)}</a>'


def _text(value):
    return escape(str(value))


def _asset(asset, back):
    kind, identity = asset["kind"], asset.get("id")
    label = _text(asset["label"])
    if identity and kind in {"player", "pick", "selection"}:
        path = "/players/" if kind == "player" else "/picks/"
        query = urlencode({"from_decisions": back})
        label = f'<a href="{path}{quote(str(identity), safe="")}?{escape(query, quote=True)}">{label}</a>'
    return f'<li>{label} <span class="muted">· {_text(asset["from"])} → {_text(asset["to"])}</span></li>'


def _production(players):
    rows = "".join(
        f'<li>{_text(player["name"])} · {player["starts"]} starts · '
        f'{player["starter_points"]:,.2f} starting points across '
        f'{player["tracked"]} of {player["weeks"]} covered weeks'
        + (f' · Departure recorded in Week {player["exit"]}' if player.get("exit") else "") + '</li>'
        for player in players
    )
    return f'<h4>Production while held</h4><ul>{rows}</ul>' if rows else ""


def _draft(review):
    if review is None:
        return ""
    price = review.get("price")
    market = f'<p>Current Market value · {price:,.0f} points</p>' if price is not None else ""
    holder = f'<p>Last recorded holder · {_text(review["holder"])}</p>' if review.get("holder") else ""
    alternatives = ""
    if review["alternatives"]:
        rows = []
        for item in review["alternatives"]:
            production = (f' · {item["points"]:,.2f} points compared with {item["selected_points"]:,.2f} '
                          f'across {len(item["weeks"])} matching weeks' if item["weeks"] else "")
            rows.append(f'<li>Pick {item["slot"]} · <a href="/players/{quote(item["id"], safe="")}">'
                        f'{_text(item["name"])}</a>{production}</li>')
        alternatives = f'<h4>Other players selected shortly after</h4><ul>{"".join(rows)}</ul>'
    return market + holder + alternatives + f'<p class="muted">{_text(review["limitation"])}</p>'


def _event(event, back, roster):
    kind = event.get("decision_kind", event["kind"])
    rows = event.get("assets") or []
    titles = {"trade": "Completed trade", "draft selection": "Draft selection", "waiver": "Waiver claim",
              "free_agent": "Free-agent addition", "drop": "Roster drop"}
    title = titles.get(kind, "Recorded decision")
    if kind == "trade":
        partners = {row["from"] for row in rows if row.get("received_by") == str(roster)}
        partners |= {row["to"] for row in rows if row.get("sent_by") == str(roster)}
        if partners and "Franchise identity not established" not in partners:
            title = "Trade with " + next(iter(partners)) if len(partners) == 1 else "Multi-team trade"
    elif kind == "draft selection" and rows:
        title = rows[0]["label"]
    time = readable_time(event.get("occurred_at")) if event.get("occurred_at") else ""
    date = f' · {_text(time)}' if time else ""
    week = f' · Week {event["week"]}' if event.get("week") else ""
    assets = "".join(_asset(a, back) for a in rows)
    bid = (f'<p>Recorded waiver cost · {event["waiver_bid"]:,} FAAB</p>'
           if event.get("waiver_bid") is not None else
           '<p class="muted">No waiver cost was recorded.</p>' if event["kind"] == "waiver" else "")
    uncertain = event.get("attribution") != "source-linked roster-slot continuity"
    limitation = ('<p class="muted">This happened in an earlier roster slot. Its connection to the current franchise is uncertain.</p>'
                  if uncertain else "")
    later = "".join(
        f'<li>{_text(player["name"])} · Week {result["week"]} · '
        f'{result["points"]:,.2f} points for {_text(result["franchise"])}</li>'
        for player in event.get("after_drop") or [] for result in player["weeks"])
    after_drop = f'<h4>Recorded after release</h4><ul>{later}</ul>' if later else ""
    later_moves = ""
    for move in event.get("later_moves") or ():
        outcome = f'{_text(move["player"])} · {_text(move["type"])} · {_text(readable_time(move["date"]))}'
        if move["url"]:
            url = move["url"] + "?" + urlencode({"outcome": 1, "from_decisions": back}) + "#trade-outcome"
            outcome += f' · <a href="{escape(url, quote=True)}">Review later trade</a>'
            if move["other_receipts"]:
                text = "Shared package received" if move["shared"] else "Recorded return"
                outcome += f' · {_text(text)} · {_text(", ".join(move["other_receipts"]))}'
        later_moves += f'<li>{outcome}</li>'
    if later_moves:
        later_moves = f'<h4>Later recorded moves</h4><ul>{later_moves}</ul>'
    trade = ""
    if event.get("detail_url"):
        params = urlencode({"outcome": "1", "from_decisions": back})
        href = event["detail_url"] + "?" + params + "#trade-outcome"
        trade = f'<p><a class="ds-action" href="{escape(href, quote=True)}">Review how this trade turned out</a></p>'
    followup = _production(event.get("production") or []) + _draft(event.get("draft_review")) + after_drop + later_moves
    details = f'<details><summary>See what happened next</summary>{followup}</details>' if followup else ""
    return (f'<article class="fp-card decision-card"><h3>{_text(title)}</h3>'
            f'<p class="muted">{event["season"]}{week}{date}</p>{limitation}'
            f'<ul class="decision-assets">{assets}</ul>{bid}{trade}{details}</article>')


def _insight(item, league, roster):
    names = ", ".join(
        decision_link(row["name"], league=league, roster=roster, seasons=item["season"], asset=row["id"])
        for row in item["evidence"] if row["starts"]
    )
    return (
        f'<article class="ds-card"><h3>{item["season"]} · What worked on waivers</h3>'
        f'<p>{item["contributors"]} of {item["covered"]} measured waiver or free-agent stays produced a start. '
        f'Those players made {item["starts"]} starts and scored {item["points"]:,.2f} starting points.</p>'
        f'<p><strong>Next step</strong> · {_text(item["action"])}</p>'
        f'<details><summary>See the sample</summary><p>{item["covered"]} of {item["observed"]} recorded additions '
        f'had scoring for every tracked week. {item["without_start"]} of the measured stays produced zero starts.</p>'
        + (f'<p>Examples · {names}</p>' if names else "") + '</details></article>'
    )


def _summary(samples):
    groups = {"trade": "Trades", "rookie": "Draft selections",
              "waiver": "Waivers", "free_agent": "Free-agent additions"}
    lines = []
    for season in samples:
        for kind, label in groups.items():
            result = season["groups"].get(kind) or {}
            if result.get("points") is not None:
                lines.append(f'<li>{season["season"]} · {label} · {result["appearances"]} starts'
                             f' · {result["points"]:,.2f} starting points · '
                             f'{result["covered"]} of {result["periods"]} measured stays</li>')
    if not lines:
        return ""
    return ('<details><summary>See starting contributions from additions</summary>'
            '<p>Regular-season scoring is grouped by the original move. Each recorded stay is counted once.</p>'
            + '<ul>' + "".join(lines) + '</ul></details>')


def _trade_counts(trades):
    if trades.get("completed_trades") is None:
        return ""
    lines = [f'<p>{trades["completed_trades"]} verified completed trades for the selected seasons.</p>']
    players = (trades.get("movements") or {}).get("player") or {}
    if players.get("complete_in_sample"):
        lines.append(f'<p>Players received · {players["acquired"]}. Players sent · {players["sent"]}.</p>')
    if trades.get("pick_counts_complete_in_sample"):
        lines.append(f'<p>First-round picks received · {trades["firsts_received"]}. '
                     f'First-round picks sent · {trades["firsts_sent"]}.</p>')
    if trades["state"] != "complete":
        lines.append('<p>Some transaction periods are missing. These counts cover the trades we can verify.</p>')
    return '<details><summary>See trade and draft-capital activity</summary>' + "".join(lines) + '</details>'


def _coaching(view):
    summary = view.get("lineup")
    season = view["selected"][0]
    if len(view["selected"]) != 1:
        return "<p>Choose a single season to review a specific lineup.</p>"
    if view.get("own_team") and season == view["current_season"] and view.get("week"):
        link = '/front-offices/planning?' + urlencode({"view": "coaching", "week": view["week"]})
        destination = "See the weekly report"
    else:
        franchise = quote(view["franchise_id"], safe=":")
        link = f'/history/team/{franchise}?' + urlencode({"season": season})
        destination = "See franchise history"
    if not summary:
        explanation = ("Choose a recorded week to see the lineup result." if view.get("lineup_weeks")
                       else f"No completed weeks with team scores were found here for {season}.")
        return f'<p>{explanation} <a href="{escape(link, quote=True)}">{destination}</a></p>'
    row = next((row for row in summary["weekly"] if row["week"] == view.get("week")), None)
    if row is None:
        return f'<p>A team score could not be confirmed this week. <a href="{escape(link, quote=True)}">{destination}</a></p>'
    observed = f'<p>Week {row["week"]} · {row["points"]:,.2f} official points.</p>'
    alternative = next(iter(summary["opportunities"]), None)
    if summary.get("automatic"):
        finding = "Best ball selected the scoring lineup automatically."
    elif alternative:
        finding = (f'Hindsight only · Best verified lineup {alternative["maximum"]:,.2f} points '
                   f'({alternative["gain"]:+.2f}).')
    elif row.get("partial"):
        finding = f'Hindsight only · One verified lineup change adds {row["partial"][0]:,.2f} points.'
    else:
        finding = "No verified alternative lineup is recorded for this week."
    return observed + f'<p>{finding} <a href="{escape(link, quote=True)}">{destination}</a></p>'


def render_decisions(view):
    from src.ui.collection import record_heading, section_links, crest
    context = record_heading(view['team'], ' · '.join(map(str, view['selected'])),
                             icon=crest(view['team']), note=view['league'])
    jump = section_links("Decision history sections", (("Records", "#decision-list"),
                         ("Change filters", "#decision-options"), ("Coverage", "#decision-coverage")))
    filter_params = dict(league=view["league_id"], seasons=",".join(map(str, view["selected"])),
                         roster=view["roster"], kind=view.get("category"), asset=view.get("asset"),
                         week=view.get("week"))
    back = decision_url(**filter_params, page=view["page"])
    years = sorted(set(view["available_seasons"]) | {view["current_season"]}, reverse=True)
    periods = []
    for year in years:
        selected = " selected" if view["selected"] == (year,) else ""
        periods.append(f'<option value="{year}"{selected}>{year}</option>')
    for count in (2, 3):
        if len(years) >= count:
            period = tuple(years[:count])
            selected = " selected" if view["selected"] == period else ""
            periods.append(f'<option value="{",".join(map(str, period))}"{selected}>Last {count}</option>')
    known = {(y,) for y in years} | {tuple(years[:i]) for i in (2, 3) if len(years) >= i}
    if view["selected"] not in known:
        periods.append(f'<option value="{filter_params["seasons"]}" selected>{_text(filter_params["seasons"])}</option>')
    kinds = ['<option value="">All decisions</option>']
    kinds += [f'<option value="{kind}"{" selected" if view["category"] == kind else ""}>{label}</option>'
              for kind, label in KINDS.items()]
    franchises = "".join(
        f'<option value="{t["roster_id"]}"{" selected" if t["roster_id"] == view["roster"] else ""}>'
        f'{_text(t["name"])}</option>' for t in view["franchises"])
    choices = [("", "All assets"), *view["asset_options"]]
    if view.get("asset") and all(value != view["asset"] for value, _ in choices):
        choices.append((view["asset"], view.get("asset_name") or "Selected asset"))
    assets = "".join(f'<option value="{_text(value)}"{" selected" if value == view["asset"] else ""}>'
                     f'{_text(name)}</option>' for value, name in choices)
    weeks = ""
    if view.get("lineup_weeks"):
        options = "".join(f'<option value="{number}"{" selected" if number == view["week"] else ""}>'
                          f'{"Playoff " if playoff else ""}Week {number}</option>'
                          for number, playoff in view["lineup_weeks"])
        if view["week"] is None:
            options = '<option selected disabled value="">Choose a week</option>' + options
        weeks = ('<label for="decisions-week">Completed week<select id="decisions-week" name="week" '
                 f'data-report-period autocomplete="off">{options}</select></label>')
    form = (
        f'<form class="decision-filters" action="{PATH}" method="get">'
        f'<input name="history_league" type="hidden" value="{_text(view["league_id"])}">'
        f'<label for="decisions-franchise">Franchise<select id="decisions-franchise" name="roster" data-report-period autocomplete="off">{franchises}</select></label>'
        f'<label for="decisions-period">Season<select id="decisions-period" name="seasons" data-report-period autocomplete="off">{"".join(periods)}</select></label>'
        f'<label for="decisions-kind">Decision type<select id="decisions-kind" name="kind" data-report-period autocomplete="off">{"".join(kinds)}</select></label>'
        f'<label for="decisions-asset">Player or pick<select id="decisions-asset" name="asset" data-report-period autocomplete="off">{assets}</select></label>'
        + weeks
        + '<button class="ds-action" type="submit">Show decisions</button></form>'
    )
    coverage = "".join(f'<li>{item["season"]} · '
                       + {"complete": "Recorded transaction periods covered",
                          "partial": "Some transaction periods or details are missing"}.get(
                              item["state"], "Transaction coverage is unknown")
                       + f' · {item["completed_transactions"]} completed transactions found'
                         f' · {item["draft_selections"]} recorded picks</li>' for item in view["seasons"])
    empty = ("No matching decisions were found in the recorded history."
             if view["stable_source"] else "League history changed during this review. Reopen to see the updated records.")
    events = "".join(_event(item, back, view["roster"]) for item in view["events"]) if view["stable_source"] else ""
    pager = []
    for direction, label in ((-1, "Newer decisions"), (1, "Older decisions")):
        number = view["page"] + direction
        if 1 <= number <= view["pages"]:
            pager.append(decision_link(label, **filter_params, page=number))
    reset = (f'<p>Filtered to {_text(view.get("asset_name") or "this asset")}. '
             + decision_link("Show all assets", **{**filter_params, "asset": None}) + '</p>' if view.get("asset") else "")
    listing = _coaching(view) if view["category"] == "lineup" else events or f"<p>{empty}</p>"
    lessons = "".join(_insight(item, view["league_id"], view["roster"])
                      for item in view["insights"]) if view["stable_source"] else ""
    return (
        '<link rel="stylesheet" href="/static/css/franchise-planning.css">'
        '<section class="fp decision-history" data-franchise-planning><a class="ds-action" href="/front-offices">Front Office</a>'
        f'{context}{jump}<div id="decision-options">{form}</div>{reset}'
        '<p>Review what the franchise received, what it gave up and what happened afterward.</p>'
        f'{lessons}<details id="decision-coverage"><summary>See history coverage</summary>'
        + (f'<ul>{coverage}</ul>' if coverage else '<p>No recorded transaction coverage for this period.</p>')
        + '<p>Season records follow the franchise. An earlier move may predate the current manager.</p></details>'
        + _summary(view["samples"] if view["stable_source"] else [])
        + (_trade_counts(view["completed_trade_observations"]) if view["stable_source"] else "")
        + '<h2 id="decision-list">Recorded decisions</h2>'
        f'{listing}<nav aria-label="Decision pages">{" ".join(pager)}</nav></section>'
    )
