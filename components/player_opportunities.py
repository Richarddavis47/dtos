"""Market opportunity cards. Forms are ordinary authenticated POSTs."""
from src.ui import customer_experience as cx
from src.ui.club import portrait

from urllib.parse import quote, urlencode
from components.front_office_planning import e, link, route
from services.player_opportunities import ACTIONS
from src.core.accounts import player_watch as watches
from src.ui.player_actions import player_action
from src.ui.market_movement import price_movement

PATH = "/market/opportunities"
PARAMS = (
    "scope",
    "sort",
    "position",
    "owner",
    "q",
    "signal",
    "action",
    "low",
    "high",
    "period",
    "offset",
    "player",
    "format",
    "league",
)


def url(**params):
    return (
        PATH
        + "?"
        + urlencode({k: str(v) for k, v in params.items() if k in PARAMS and v != ""})
    )


def select(key, title, options, selected):
    choices = "".join(
        f'<option value="{e(k)}"{" selected" if k == selected else ""}>{e(v)}</option>'
        for k, v in options
    )
    return f'<label>{title}<select name="{key}">{choices}</select></label>'


def field(key, value):
    return f'<input type="hidden" name="{e(key)}" value="{e(value)}">'


def date(value):
    return e(cx.eastern_day(value))


def watch_form(row, doc, ctx, q):
    if not ctx.get("csrf"):
        return ""
    common = (
        field("csrf_token", ctx["csrf"])
        + field("binding", ctx["binding"])
        + field("pid", row["pid"])
    )
    common += "".join(field(k, v) for k, v in q.items() if k in PARAMS)
    if doc:
        controls = '<button class="ds-action" name="op" value="review">Mark reviewed</button><button class="ds-action" name="op" value="remove">Remove</button>'
    else:
        controls = (
            select("intent", "Watch for", [(v, v) for v in watches.INTENT], "Monitor")
            + '<button class="ds-action" name="op" value="add">Add to watchlist</button>'
        )
    return f'<form action="{PATH}/watch" method="post">{common}{controls}</form>'


def watch_summary(doc, row, ctx):
    if not doc:
        return ""
    first = doc.get("first")
    text = f"Watching · {e(doc['intent'])} since {date(doc['added'])}"
    if doc["original"]["price"] is None:
        text += " · No price at addition"
    if first:
        move = watches.price_change(first, watches.mark(row, ctx))
        text += f" · {'First verified' if doc['original']['price'] is None else 'Added at'} {first['price']:g} on {date(first['date'])} ({e(first['source'])})"
        if move is not None:
            text += f" · {move:+g} since then"
        elif first["price"] != row["price"] or first["basis"] != row["basis"]:
            text += " · No compatible later comparison"
    if ctx["league"] not in doc["checks"]:
        text += ". Mark reviewed to start tracking this league."
    news = " ".join(watches.changes(doc, row, ctx))
    return f"<p>{text}</p>" + (f'<p class="fp-caption">{e(news)}</p>' if news else "")


def card(row, ctx, q, doc=None, *, brief=False):
    pid = row["pid"]
    p = row["production"]
    a = row["action"]
    owner = row["ownership"]
    f = row["fit"]
    shift = row["shift"]
    price = row["price"]
    target = quote(pid, safe="")
    name = e(row["name"])
    position = e(row.get("position") or "Position pending")
    heading = (
        "Player outlook"
        if brief
        else f'<a href="/players/{target}">{name}</a> · {position}'
    )
    photo = "" if brief else portrait(pid)
    body = f'<article class="fp-card opportunity" id="op-{e(pid)}"><header class="op-title">{photo}<h2>{heading}</h2></header><div class="op-line"><strong class="fp-caption">{e(a)}</strong><strong>Neutral · {price if price is not None else "No matching Market price"}</strong></div>'
    if brief:
        body += f"<p>{e(ctx['name'])} · {e(ctx['goal'] or 'No saved goal')}</p>"
    if not brief:
        body += f'<div class="op-owner">{e(owner["label"])}</div>'
    if ctx.get("personal_label"):
        value = ctx["custom"].get("player:" + pid)
        body += f"<p>Custom · {ctx['personal_label']} · {value if value is not None else 'No supported personal price'}</p>"
    body += f'<p class="op-why">{e(row["why"])}</p>'
    movement = price_movement(row.get('market_comparison') or {}, 'player:' + pid)
    if movement:
        body += f'<p>{movement}</p>'
    elif shift and not shift["change"]:
        body += f"<p>Price unchanged · {price:g} points<br><small>{date(shift['start'])} to {date(shift['end'])} · {e(row['source'])}</small></p>"
    elif shift:
        body += f"<p>{shift['prior']:g} → {price:g} · {shift['change']:+g} points<br><small>{date(shift['start'])} to {date(shift['end'])} · {e(row['source'])}</small></p>"
    if row["signal"] and row["signal"] != a:
        body += f"<p>Market signal · {row['signal']}. For {e(ctx['name'])} · {a}.</p>"

    if "gain" in f:
        body += f"<p>Week {f['week']} · +{f['gain']:g} projected starting points before outgoing cost.</p>"
    if "loss" in f:
        name = ctx.get("replacements", {}).get(f.get("backup"))
        body += f"<p>Week {f['week']} · {(-f['loss'] if f['loss'] else 0):+g} projected points without him. "
        if name:
            body += f"{e(name)} enters the best lineup. "
        body += f"{f['depth']} other {position} backups projected above zero after the move.</p>"
    if "recent" in p:
        body += f"<p>Sleeper scoring median · {p['prior']:g} → {p['recent']:g} points over two groups of three.</p>"
    body += f'<p class="op-risk">{e(row["risk"])}</p>' + watch_summary(doc, row, ctx)
    detail = f"<p>{e(ctx['name'])} · {e(ctx['goal'] or 'No saved goal')} · Neutral evidence</p>"
    if row.get("position") and ctx.get("slots"):
        slots = ctx["slots"]
        detail += f"<p>{slots.count(row['position'])} dedicated {position} slots · {slots.count('FLEX')} Flex · {slots.count('SUPER_FLEX')} Superflex. Lineup comparisons include eligible flex slots.</p>"
    if price is not None:
        detail += f"<p>{e(row['source'])} · retrieved {date(row['date'])}."
        if row.get("unknown_update"):
            detail += " The provider did not date its update."
        if not shift:
            detail += " No earlier saved price can be compared with this current quote."
        detail += "</p>"
    if p:
        detail += f"<p>Last recorded · Week {p['week']} · {p['last']:g} points. Season average {p['average']:g} over {p['count']} completed score records. A score alone cannot verify participation.</p>"
        if p.get("values"):
            detail += (
                "<p>"
                + " · ".join(f"W{w} {v:g}" for w, v in zip(p["weeks"], p["values"]))
                + "</p>"
            )
        else:
            detail += "<p>Six comparable results could not be confirmed. Missing results and byes are excluded from the comparison.</p>"
    else:
        detail += "<p>No compatible completed Sleeper results for this season.</p>"
    for metric, (before, after) in (p.get("usage") or {}).get("metrics", {}).items():
        detail += f"<p>{e(metric.title())} per game · {before:.1f} → {after:.1f} · nflverse</p>"
    if not p.get("usage"):
        detail += "<p>No matching six-game workload comparison. A steady role is unconfirmed.</p>"
    if row.get("peer") is not None:
        detail += f"<p>Typical recent score among {row['peers']} rostered {position} players over the same weeks: {row['peer']:g} points. DTOS takes each player’s median, then the median of those players.</p>"
    if row.get("age") is not None:
        detail += f"<p>Age {e(row['age'])} · {e(row.get('team') or 'NFL team unconfirmed')}. Age alone does not determine this action.</p>"
    if row.get("projection") is not None:
        detail += (
            f"<p>Week {ctx['week']} · Sleeper projection {row['projection']:g}.</p>"
        )
    if not f:
        detail += f"<p>{e(ctx['closed'] or (ctx['reason'] if owner['state'] == 'OWNED_BY_OTHER' else 'No verified removal or replacement comparison.'))}</p>"
    if ctx.get("closed"):
        detail += (
            "<p>Lineup comparisons are hypothetical. Use the Calculator to plan.</p>"
        )
    body += f"<details data-value-fold><summary>Evidence and what could change</summary><p><strong>{e(row['recheck'])}</strong></p>{detail}</details>"
    links = []
    if brief:
        links.append(link(url(player=pid, league=ctx["league"]), "Review and watch"))
    else:
        if ctx.get("saved_week"):
            links.append(link(f"/trades/calculator?front_office={ctx['rid']}", "Open Calculator"))
        elif owner["state"] == "FREE_AGENT":
            links.append(link(f"/players/{target}", "Check pickup options"))
            body += "<p>Check waiver rules and room on your roster in Sleeper.</p>"
        elif owner.get("owner"):
            label, href = player_action(owner, pid, ctx["rid"])
            if ctx.get("discovery_restriction"):
                links.append(
                    link(
                        f"/trades/calculator?front_office={ctx['rid']}",
                        "Open Calculator",
                    )
                )
            elif row.get("blocked"):
                body += "<p>Your saved preference excludes this player from search.</p>"
            elif href:
                links.append(
                    link(
                        href + "&investigate=1",
                        "Shop this player" if label == "Shop Asset" else "Trade For",
                    )
                )
            if owner["state"] == "OWNED_BY_OTHER":
                links.append(
                    link("/teams/" + str(owner["owner"]["roster_id"]), "View team")
                )
        links.append(
            link("/market?selected=" + quote("player:" + pid), "Market details")
        )
    return (
        body
        + '<div class="fo-links">'
        + "".join(links)
        + "</div>"
        + ("" if brief else watch_form(row, doc, ctx, q))
        + "</article>"
    )


def number(q, k, default):
    value = q.get(k, "")
    return int(value) if value.isdecimal() and len(value) <= 6 else default


def render(rows, ctx, q, watch):
    scope = q.get("scope", "")
    watched = scope == "watch"
    pid = q.get("player", "")
    league = ctx["league"]

    def tab(title, **kw):
        return link(url(league=league, **kw), title)

    body = '<link rel="stylesheet" href="/static/css/franchise-planning.css"><div class="fp op" data-franchise-planning>'
    body += f'<section class="fp-card"><div class="fp-caption">{e(ctx["name"])} · {e(ctx["goal"] or "No saved goal")}</div>'
    body += (
        '<div class="fo-links">'
        + tab("All opportunities")
        + tab("My roster", owner="mine")
        + tab(f"Watchlist ({len(watch)})", scope="watch")
        + link("/market", "Market")
        + "</div>"
    )
    body += (
        "<p>Neutral prices guide these reviews. Check a full offer before acting.</p>"
    )
    if ctx["closed"]:
        note = (" You can still explore deals and plan future trades."
                if not ctx.get("discovery_restriction") else "")
        body += f"<p>{e(ctx['closed'])}{note}</p>"
    if ctx.get("strategy"):
        body += "<p>" + e(ctx["strategy"]) + "</p>"
    if ctx.get("custom_error"):
        body += "<p>Personal prices need a compatible saved board. Neutral prices remain visible.</p>"
    if watched:
        body += "<p>Interest follows your account. Ownership and reviews use the active league. Mark reviewed saves today’s comparison here.</p>"
    if not pid:
        positions = sorted({r["position"] for r in rows if r["position"]})
        filters = select(
            "action",
            "Assessment",
            [("", "All actions")] + [(a, a) for a in ACTIONS],
            q.get("action"),
        )
        filters += select(
            "signal",
            "Neutral signal",
            [("", "Any signal"), ("Buy Low", "Buy Low"), ("Sell High", "Sell High")],
            q.get("signal"),
        )
        filters += select(
            "owner",
            "Ownership",
            [
                ("", "All players"),
                ("mine", "My team"),
                ("other", "Other teams"),
                ("free", "Free agents"),
            ],
            q.get("owner"),
        )
        filters += select(
            "position",
            "Position",
            [("", "All positions")] + [(k, k) for k in positions],
            q.get("position"),
        )
        filters += select(
            "sort",
            "Sort",
            [
                ("fit", "Team relevance"),
                ("rise", "Price gains"),
                ("fall", "Price drops"),
                ("price", "Highest price"),
                ("position", "Position"),
            ],
            q.get("sort"),
        )
        filters += select(
            "period",
            "Price comparison",
            [
                ("", "All dates"),
                ("30", "Within 30 days"),
                ("90", "Within 90 days"),
                ("365", "Within one year"),
            ],
            q.get("period"),
        )
        filters += select(
            "format",
            "Show prices",
            [("", "Neutral"), ("personal", "Also show Custom")],
            q.get("format"),
        )
        filters += "".join(
            f'<label>{title}<input type="{kind}" name="{key}" maxlength="60" value="{e(q.get(key, ""))}"></label>'
            for key, title, kind in [
                ("q", "Player", "search"),
                ("low", "Min price", "number"),
                ("high", "Max price", "number"),
            ]
        )
        body += (
            '<details data-value-fold><summary>Search and filters</summary><form method="get" action="'
            + PATH
            + '">'
            + field("league", league)
            + field("scope", scope)
            + filters
            + '<button class="ds-action">Apply filters</button></form></details>'
        )
    body += '<details data-value-fold><summary>How to read these reviews</summary><p>Price movement uses compatible Market observations. A buy lead needs sustained scoring against same-position peers and a projected upgrade. A selling lead needs spare depth. Each reflects the selected team. A change in price does not explain its cause. Projections are estimates, and availability can change.</p><div class="fo-links">'
    if ctx.get("picks"):
        body += f"<p>{ctx['picks']} owned future picks tracked · {ctx['pick_prices']} priced. Review capital and roster space before spending.</p>"
    body += (
        "".join(
            link(route(key), text)
            for key, text in [
                ("window", "Competitive Window"),
                ("plan", "Offseason Plan"),
                ("season", "Season Performance"),
                ("value", "Franchise Value"),
                ("draft", "Draft War Room"),
            ]
        )
        + link("/front-offices", "Trade partners")
        + link("/teams/" + str(ctx["rid"]) + "#team-picks", "Pick Watch")
        + "</div></details></section>"
    )
    if ctx["limited"]:
        body += "<p>Showing a bounded selection. Search for a specific player to narrow the list.</p>"
    if watched:
        rows = [r for r in rows if r["pid"] in watch]
    owner = {
        "mine": "OWNED_BY_ME",
        "other": "OWNED_BY_OTHER",
        "free": "FREE_AGENT",
    }.get(q.get("owner"))

    def qualifies(r):
        if owner and r["ownership"]["state"] != owner:
            return False
        if any(q.get(k) and q[k] != r[k] for k in ("position", "action", "signal")):
            return False
        if q.get("low") or q.get("high"):
            if r["price"] is None or not number(q, "low", 0) <= r["price"] <= number(
                q, "high", 1000
            ):
                return False
        if q.get("period") and r["shift"].get("days", 99999) > number(q, "period", 365):
            return False
        return True

    rows = [r for r in rows if qualifies(r)]

    def order(r):
        direction = q.get("sort")
        d = r["shift"].get("change")
        if direction in ("rise", "fall"):
            return (d is None, (d or 0) * (1 if direction == "fall" else -1))
        if direction == "position":
            return (r["position"] or "ZZ",)
        if direction == "price":
            return (r["price"] is None, -(r["price"] or 0))
        return (
            not bool(r.get("changes")),
            ACTIONS.index(r["action"]),
            not bool(r["fit"]),
            not bool(r["signal"]),
            r["price"] is None,
            -(r["price"] or 0),
        )

    rows.sort(key=lambda r: (order(r), r["name"], r["pid"]))
    offset = min(number(q, "offset", 0), max(0, len(rows) - 1) // 8 * 8)
    if not rows:
        body += (
            "<p>No watched players yet. Add one from an opportunity or player review.</p>"
            if watched and not watch
            else "<p>No players meet these filters and evidence requirements. Try another position or include Monitor.</p>"
        )
    else:
        body += f'<p>{len(rows)} players · {offset + 1}–{min(len(rows), offset + 8)}</p><div class="op-grid">'
        body += (
            "".join(
                card(r, ctx, q, watch.get(r["pid"])) for r in rows[offset : offset + 8]
            )
            + "</div>"
        )
    for step, title in [(-8, "Previous"), (8, "Next")]:
        if 0 <= offset + step < len(rows):
            body += link(url(**dict(q, offset=offset + step)), title)
    return body + "</div>"
