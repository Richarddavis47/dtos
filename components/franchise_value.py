"""Server-rendered, read-only Franchise Value and Dynasty Value views."""
from src.ui import customer_experience as cx

from datetime import timedelta
from statistics import median
from urllib.parse import quote
from components.front_office_planning import card, e, link, route, navigation
from services.franchise_value import (
    cohort,
    measure,
    comparable,
    instant,
    percentage,
    compatible,
)
from services.value_archive import current, prior_seasons, detail
from services.value_movement import (
    earlier_roster,
    recorded_moves,
    reconcile,
    trade_quotes,
)
from src.core.historical_memory.graph import canonical_pick_id


def fmt(v, signed=False):
    if v is None:
        return "—"
    return format(v, "+,.2f" if signed else ",.2f").rstrip("0").rstrip(".")


def delta(new, old):
    if old is None or new is None:
        return "No comparable change"
    pct = percentage(new, old)
    return fmt(new - old, True) + (f" ({pct:+.1f}%)" if pct is not None else "")


def stamp(at):
    when = instant(at).astimezone(cx.EASTERN)
    return f"{when:%b %d, %Y} · {cx.wall_clock(when, seconds=bool(when.second))}"


def box(label, value):
    return f'<div class="fp-metric"><span>{e(label)}</span><strong>{e(value)}</strong></div>'


def grid(items):
    return '<div class="fp-grid">' + "".join(box(k, v) for k, v in items) + "</div>"


def fold(title, body):
    return f"<details data-value-fold><summary>{e(title)}</summary>{body}</details>"


def asset_link(a):
    k = a["id"]
    url = (
        "/players/" + quote(k[7:], safe="")
        if k.startswith("player:")
        else "/picks/" + canonical_pick_id(*k.split(":")[1:])
    )
    return link(url, a["name"])


def form(query, fields):
    html = '<form method="get" action="/front-offices/planning">'
    for name in ("view", "league", "team", "scope", "sort", "selected", "position"):
        if name in query and name not in fields:
            html += f'<input type="hidden" name="{name}" value="{e(query[name])}">'
    for name, (title, values) in fields.items():
        html += f'<label>{e(title)}<select name="{name}">'
        for k, v in values.items():
            flag = " selected" if k == query.get(name) else ""
            html += f'<option value="{e(k)}"{flag}>{e(v)}</option>'
        html += "</select></label>"
    return html + '<button class="ds-action">Show</button></form>'


def subtotal(t, key):
    value, count, size, valid = t["groups"][key]
    if not valid and not count:
        return "No verified subtotal"
    return fmt(value) + ("" if valid else " priced")


def comparison_text(s, rid, key="Total"):
    from services.franchise_value import comparison_bounds

    if not s.get("full"):
        return "Waiting for the full league roster."
    info = comparison_bounds(s, rid, key)
    if not info:
        target = measure(s, rid, key)
        complete = [
            v for identity in s["teams"] if (v := measure(s, identity, key)) is not None
        ]
        qualified = (
            f"#{1 + sum(v > target for v in complete)} among {len(complete)} fully priced teams. "
            if target is not None and len(complete) > 1
            else ""
        )
        return (
            qualified
            + "Check ownership and pick coverage before comparing the whole league."
        )
    parts = []
    if info["rank"] and info["count"] > 1:
        parts.append(f"#{info['rank']} among {info['count']} fully priced teams")
    if key == "Total":
        if info["best"] != info["worst"]:
            parts.append(f"Possible league rank #{info['best']}–#{info['worst']}")
        else:
            parts.append(f"Rank fixed at #{info['best']} even with missing prices")
        parts.append(
            f"{info['above']} definitely above · {info['below']} below · {info['tied']} tied · {info['uncertain']} unresolved"
        )
    return ". ".join(parts)


def standings(rows, viewer, q):
    now = rows[-1]
    teams = now["teams"]
    order = cohort(now)
    prior = next(
        (
            s
            for s in reversed(rows[:-1])
            if compatible(s, now)
            and order
            and cohort(s)
            and s["teams"].keys() == teams.keys()
        ),
        None,
    )
    before = cohort(prior)
    options = {
        "Total": "Total value",
        "Players": "Player value",
        "Picks": "Draft capital",
        "change": "Recent change",
        "name": "Team name",
    }
    field = q.get("sort", "Total")

    def sort(rid):
        value = (
            measure(now, rid, field) if field in ("Total", "Players", "Picks") else None
        )
        if field == "change" and prior:
            value = order[rid]["value"] - before[rid]["value"]
        return value is None, -(value or 0), teams[rid]["name"].casefold(), rid

    intro = (
        "Neutral Market · "
        + stamp(now["at"])
        + ". Official standings and playoff spots use game results."
    )
    if not order:
        intro += " Shares need all prices. Partial amounts are subtotals. Row order is not a league rank."
    if order and not prior:
        intro += " Rank movement will appear after the next comparable update."
    if prior:
        intro += " Movement since " + stamp(prior["at"]) + "."
    body = card(
        teams[viewer]["name"] if viewer in teams else "Compare franchises",
        f"<p>{intro}</p>"
        + form(q, dict(sort=("Sort by", options)))
        + (
            fold(
                "How rank ranges work",
                "<p>Each missing quote could be anywhere from 0 to 1,000. A range includes those possibilities.</p>",
            )
            if not order
            else ""
        )
        + link("/league", "Official standings"),
    )
    tiles = ""
    for rid in sorted(teams, key=sort):
        t = teams[rid]
        rank = order.get(rid, {})
        title = (
            (f"#{rank['rank']} of {len(teams)} · " if rank else "")
            + t["name"]
            + (" · Your team" if rid == viewer else "")
        )
        line = ""
        changed = None
        if prior:
            diff = before[rid]["rank"] - rank["rank"]
            line = (
                f"Up {diff}"
                if diff > 0
                else f"Down {-diff}"
                if diff < 0
                else "Rank unchanged"
            )
            changed = fmt(rank["value"] - before[rid]["value"], True)
        _, count, size, _ = t["groups"]["Total"]
        gaps = [asset_link(a) for a in t["assets"].values() if a["value"] is None]
        extra = fold(f"Missing prices ({len(gaps)})", " ".join(gaps)) if gaps else ""
        if not order:
            line = comparison_text(now, rid)
            for group in ("Players", "Picks"):
                part = cohort(now, group).get(rid)
                note = (
                    f"#{part['rank']} of {len(teams)}"
                    if part
                    else comparison_text(now, rid, group)
                )
                if note:
                    extra += f"<p>{group} · {note}</p>"
        points = grid(
            [(key, subtotal(t, key)) for key in ("Total", "Players", "Picks")]
            + ([("Change since " + stamp(prior['at']), changed)] if changed is not None else [])
        )
        share = (
            (" · " if line else "") + f"{rank['share']:.2f}% of league value"
            if rank.get("share") is not None
            else ""
        )
        tiles += (
            f'<article class="fp-card{" fv-mine" if rid == viewer else ""}"><h2>{e(title)}</h2><p>{line}{share}</p>{points}<p>{count} of {size} known assets priced</p>'
            + extra
            + link(route("value", team=rid, league=now["league"]), "Inspect franchise")
            + "</article>"
        )
    return body + '<div class="fv-teams">' + tiles + "</div>"


def overview(rows, prior, rid):
    s = rows[-1]
    t = s["teams"][rid]
    own = cohort(s).get(rid)
    total = measure(s, rid)
    value, count, size, valid = t["groups"]["Total"]
    title = "Neutral Market total" if valid else "Priced subtotal"
    content = f'<div class="fv-total">{subtotal(t, "Total")}</div><p>{count} priced · {size - count} unpriced · {stamp(s["at"])}</p>'
    if not s.get("preview"):
        content += (
            "<p>Last saved league update. Market quotes can have earlier dates.</p>"
        )
    if s.get("preview"):
        content += "<p>These totals use your current league data. A league update can save the value for a later comparison.</p>"
    if not t["roster"]:
        content += "<p>The complete Sleeper roster could not be verified.</p>"
    if not t["picks"]:
        content += (
            "<p>The full draft order or future ownership ledger is incomplete.</p>"
        )
    content += grid(
        [("Players", subtotal(t, "Players")), ("Draft capital", subtotal(t, "Picks"))]
    )
    if own:
        content += grid(
            [
                ("Dynasty Value", f"#{own['rank']} of {len(s['teams'])}"),
                (
                    "League share",
                    fmt(own["share"]) + "%"
                    if own["share"] is not None
                    else "No positive league total",
                ),
                ("League average", fmt(own["average"])),
                ("Median", fmt(own["median"])),
                ("Behind leader", fmt(own["leader"] - total)),
                ("Next higher", fmt(own["next"]) if own["next"] else "At the top"),
            ]
        )
    else:
        comparison = comparison_text(s, rid).removesuffix(".")
        content += f"<p>{comparison}. League share needs all prices.</p>"
    previous = next((r for r in reversed(rows[:-1]) if comparable(r, s, rid)), None)
    if previous:
        content += f"<p><strong>{delta(total, measure(previous, rid))}</strong> since {stamp(previous['at'])}</p>"
    elif not valid:
        content += "<p>Changes in price coverage can move the subtotal. We wait for complete values to measure performance.</p>"
    else:
        content += "<p>First comparable value. A later compatible update can establish movement.</p>"
    for label, test in [
        ("Season start", lambda r: r["week"] == 0 and r["phase"] == "in_season"),
        (
            "Previous offseason",
            lambda r: r["phase"] in ("pre_draft", "drafting", "off_season"),
        ),
    ]:
        ref = next((r for r in rows if test(r) and comparable(r, s, rid)), None)
        if ref:
            content += f"<p>{label} · {stamp(ref['at'])} · {delta(total, measure(ref, rid))}</p>"
        else:
            content += f"<p>{label} · No comparable observation saved.</p>"
    if (
        prior
        and prior["teams"][rid]["owner"]
        and t["owner"]
        and prior["teams"][rid]["owner"] != t["owner"]
    ):
        content += (
            "<p>The recorded manager changed. These figures follow the franchise.</p>"
        )
    return card(
        title,
        content + link(route("dynasty", league=s["league"]), "Dynasty Value standings"),
    )


def chart(rows, rid, q):
    end = rows[-1]
    names = {k: v["name"] for k, v in end["teams"].items()}
    ranges = {
        "season": "Current season",
        "7": "7 days",
        "30": "30 days",
        "90": "90 days",
        "365": "One year",
        "1095": "Three years",
        "all": "All saved history",
    }
    scope = q.get("scope")
    if scope in ("7", "30", "90", "365", "1095"):
        rows = [
            r
            for r in rows
            if instant(end["at"]) - instant(r["at"]) <= timedelta(days=int(scope))
        ]
    elif scope != "all":
        rows = [r for r in rows if r["season"] == end["season"]]
    measures = {
        k: k
        for k in [
            "Total",
            "Players",
            "Picks",
            *sorted(set(end["teams"][rid]["groups"]) - {"Total", "Players", "Picks"}),
        ]
    }
    measures.update(rank="League rank", share="League share (%)")
    key = q.get("position")
    if key not in measures:
        key = "Total"
    targets = {
        "none": "No comparison",
        "average": "League average",
        "median": "League median",
        "leader": "Leader",
        **{k: v for k, v in names.items() if k != rid},
    }
    other = q.get("selected")
    if other not in targets:
        other = "none"
    body = form(
        dict(q, position=key, selected=other),
        dict(
            team=("Franchise", names),
            scope=("Period", ranges),
            position=("Measure", measures),
            selected=("Compare with", targets),
        ),
    )
    pairs = []
    for r in rows:
        base = "Total" if key in ("rank", "share") else key
        scores = cohort(r, base)

        def read(k):
            return scores.get(k, {}).get(key) if key != base else measure(r, k, key)

        nums = [read(k) for k in scores if read(k) is not None]
        benchmark = read(other) if other in names else None
        if nums and other in ("leader", "median", "average"):
            benchmark = {
                "leader": min(nums) if key == "rank" else max(nums),
                "average": sum(nums) / len(nums),
                "median": median(nums),
            }[other]
        pairs.append((read(rid), benchmark))
    points = [v for pair in pairs for v in pair if v is not None]
    if points:
        lo, hi = min(points), max(points)
        start = instant(rows[0]["at"])
        duration = (instant(end["at"]) - start).total_seconds()
        svg = '<svg class="fv-chart" viewBox="0 0 300 166" role="img" aria-label="Dated observations. Exact values follow the chart.">'
        for i, y in enumerate((hi, lo) if hi != lo else [hi]):
            h = 18 + 110 * i if hi != lo else 73
            svg += f'<text x="0" y="{h + 4}">{fmt(y)}</text><path d="M64 {h}H293" stroke="#59686e"/>'
        for i, (r, pair) in enumerate(zip(rows, pairs)):
            x = (
                67 + 220 * (instant(r["at"]) - start).total_seconds() / duration
                if duration
                else 170
            )
            for j in (1, 0):
                v = pair[j]
                if v is None:
                    continue
                y = 128 - 110 * (v - lo) / (hi - lo) if hi != lo else 73
                svg += f'<circle data-dot="{i}" cx="{x:.2f}" cy="{y:.2f}" r="{5 if j else 3.4}" fill="{"none" if j else "#bcf961"}" stroke="{"#78cef7" if j else "#bcf961"}"/>'
        finish = instant(end["at"])
        start, finish = start.astimezone(cx.EASTERN), finish.astimezone(cx.EASTERN)
        same_day = start.date() == finish.date()
        def axis_label(instant):
            return cx.wall_clock(instant, seconds=duration < 60) if same_day else instant.date().isoformat()
        body += (svg + f'<text y="157">{axis_label(start)}</text>'
                 + (f'<text y="157" x="298" text-anchor="end">{axis_label(finish)}</text>' if duration else "")
                 + "</svg>")
        if same_day:
            body += f"<p>{start:%b %d, %Y}</p>"
    suffix = "%" if key == "share" else ""
    body += (
        f"<p>● {e(names[rid])}"
        + (f" · ○ {e(targets[other])}" if other != "none" else "")
        + "</p>"
    )
    labels = []
    for i, (r, (v, bench)) in enumerate(zip(rows, pairs)):
        line = (
            stamp(r["at"])
            + " · "
            + ("Incomplete evidence" if v is None else fmt(v) + suffix)
        )
        if other != "none":
            line += " · comparison " + (
                fmt(bench) + suffix if bench is not None else "incomplete"
            )
        if (
            i
            and v is not None
            and pairs[i - 1][0] is not None
            and compatible(rows[i - 1], r)
        ):
            line += " · " + fmt(v - pairs[i - 1][0], True) + " since previous"
        elif i:
            line += " · separate observation"
        labels.append(line)
    if len(rows) > 1:
        body += (
            '<label>Inspect observation<input type="range" min="0" max="'
            + str(len(rows) - 1)
            + '" value="'
            + str(len(rows) - 1)
            + '"></label>'
        )
    body += f'<output aria-live="polite">{e(labels[-1])}</output>'
    body += fold(
        "Dates and exact values",
        "<ol>"
        + "".join("<li data-observation>" + e(label) + "</li>" for label in labels)
        + "</ol>",
    )
    body += "<p>Each dot is a saved value. Missing prices leave gaps. Prior seasons are shown separately when league and ownership links match.</p>"
    return card(
        "Value history · " + e(measures[key]),
        "<div data-value-chart>" + body + "</div>",
    ), rows


def breakdown(s, rid, old, actions=None):
    t = s["teams"][rid]
    denominator = t["groups"]["Total"][0]
    priced = sorted(
        (a for a in t["assets"].values() if a["value"] is not None),
        key=lambda a: -a["value"],
    )
    missing = [a for a in t["assets"].values() if a["value"] is None]
    content = ""
    if missing:
        content += fold(
            f"{len(missing)} missing Market prices",
            "<p>Excluded from priced amounts until a current, compatible quote is verified.</p>"
            + "".join("<p>" + asset_link(a) + "</p>" for a in missing),
        )
    if denominator:
        share = 100 * sum(a["value"] for a in priced[:3]) / denominator
        content += f"<p>Top {min(3, len(priced))} · {share:.1f}% of priced value. Premium starters can justify concentration. Check backup options before making changes.</p>"
    for k, (value, count, n, complete) in sorted(t["groups"].items()):
        if k == "Total":
            continue
        peer = cohort(s, k).get(rid)
        text = f"{count} of {n} priced"
        if denominator:
            text += f" · {value / denominator:.1%} of priced assets"
        if peer:
            text += f" · #{peer['rank']} · league average {fmt(peer['average'])}"
        elif complete and (note := comparison_text(s, rid, k)):
            text += " · " + note
        if comparable(old, s, rid, k):
            text += f" · {delta(value, measure(old, rid, k))} since {stamp(old['at'])}"
        content += f'<div class="fp-asset"><strong>{e(k)} · {subtotal(t, k)}</strong><br>{text}</div>'

    def item(a):
        dates = "".join(
            f"<p>Retrieved {cx.exact_time(v)} · "
            + (f"provider update {cx.exact_time(u)}" if u else "provider update time unknown")
            + "</p>"
            for v, u in a["clocks"]
        )
        return (
            '<div class="fp-asset">'
            + asset_link(a)
            + f" · {fmt(a['value'])}<p>{e(a.get('tier') or a['group'])} · {e(a.get('basis') or a['source'])} · {e(a['role'])}</p>"
            + dates
            + (actions or {}).get(a["id"], "")
            + "</div>"
        )

    content += fold(
        "Individual values and sources",
        "".join(map(item, priced)) or "No priced assets yet.",
    )
    return card(
        "Where value sits",
        content
        + "<p>Position, roster role, draft year and round are different views of the same assets. Each counts once in the total.</p>",
    )


def movement(data, rid, old, s, q):
    if not old:
        return card(
            "What changed?",
            "<p>We need two observations on the same pricing basis. Earlier prices alone cannot establish who held each asset.</p>",
        )
    ledger, uncertain = recorded_moves(data, rid, instant(old["at"]), instant(s["at"]))
    report = reconcile(old, s, rid, ledger, uncertain)
    if not report:
        return card(
            "Separate periods",
            "<p>The season, league or pricing rules changed. Review each dated value separately.</p>",
        )
    before, after = [r["teams"][rid]["assets"] for r in (old, s)]
    dates = f"{stamp(old['at'])} → {stamp(s['at'])}"
    body = f"<p>{dates}</p>"
    if report["total"] is None:
        body += "<p>Only assets with matching prices at both dates are compared. The full change needs every asset priced on a matching basis.</p>"
        restored = sum(before[k]["value"] is None and after[k]["value"] is not None for k in before.keys() & after.keys())
        lost = sum(before[k]["value"] is not None and after[k]["value"] is None for k in before.keys() & after.keys())
        if restored or lost:
            body += f"<p>Prices added · {restored}. Prices lost · {lost}. Neither counts as a gain or loss.</p>"
    else:
        body += (
            "<p>Net change · <strong>"
            + delta(measure(s, rid), measure(old, rid))
            + "</strong></p>"
        )
    if report["total"] is not None:
        body += grid([("Player prices", fmt(report["held_players"], True)),
                      ("Pick prices", fmt(report["held_picks"], True)),
                      ("Roster and draft moves", fmt(report["ownership"], True))])
        if report["uncertain"]:
            body += f"<p>Ownership changed or was uncertain · {fmt(report['uncertain'],True)} points.</p>"
        capital = measure(s, rid, "Picks") - measure(old, rid, "Picks")
        body += f"<p>Draft capital including moves · {fmt(capital, True)}. Already included in the total.</p>"
        left_rank, right_rank = cohort(old).get(rid), cohort(s).get(rid)
        if (left_rank and right_rank and old["teams"].keys() == s["teams"].keys()
                and all(comparable(old,s,k) for k in s["teams"])):
            body += f"<p>League value rank · #{left_rank['rank']} → #{right_rank['rank']}</p>"
    body += f"<p>{report['common']} {'asset' if report['common']==1 else 'assets'} priced at both dates with no recorded transfer. The transaction record can be incomplete.</p>"
    if report["excluded"]:
        body += f"<p>{len(report['excluded'])} shared {'asset lacks' if len(report['excluded']) == 1 else 'assets lack'} matching source or price evidence.</p>"
    if report["components"]:
        body += fold("See the numbers by move", grid([
            (k.replace("Free agents · out", "Free-agent drops").replace("Waivers · out", "Waiver drops"), fmt(v, True))
            for k,v in report["components"].items()]))
    if report["residual"] is not None:
        body += f"<p>Unreconciled difference · {fmt(report['residual'], True)}</p>"
    body += "<p>Incoming assets use closing prices and outgoing assets use opening prices. These amounts include price movement and are not a grade or a trade-time gain.</p>"
    if report["total"] is not None:
        legs = sorted(((after[k]["value"] if k in after else -before[k]["value"], k)
                      for k in before.keys() ^ after.keys()), key=lambda pair:(-abs(pair[0]),pair[1]))
        if legs:
            body += fold("Roster changes by asset", "".join(
                f"<p>{'Added' if k in after else 'Moved out'} · {asset_link(after.get(k) or before[k])} · {fmt(v,True)}</p>"
                for v,k in legs))

    def mover(m):
        a = before[m["key"]]
        b = after[m["key"]]
        tier = (
            f"<br>{e(a['tier'])} → {e(b['tier'])} · {e(b['basis'])}"
            if b.get("tier")
            else ""
        )
        return f'<div class="fp-asset">{asset_link(b)}<br>{fmt(a["value"])} → {fmt(b["value"])} · <strong>{delta(b["value"], a["value"])}</strong><br>{e(b["source"])}{tier}</div>'

    for title, field, sign in [
        ("Biggest gains", "delta", 1),
        ("Biggest losses", "delta", -1),
        ("Largest percentage gains", "percent", 1),
        ("Largest percentage losses", "percent", -1),
    ]:
        group = sorted(
            [
                m
                for m in report["movers"]
                if m[field] is not None and sign * m[field] > 0
            ],
            key=lambda m: -sign * m[field],
        )
        if group:
            body += fold(title, "".join(map(mover, group[:8])))
    picks = [m for m in report["movers"] if m["key"].startswith("pick:")]
    if picks:
        body += fold(
            "Pick movements · one quote can cover a whole round",
            "".join(map(mover, picks)),
        )
    if report["turnover"]:
        body += f"<p>{len(report['turnover'])} {'asset has' if len(report['turnover']) == 1 else 'assets have'} intermediate or uncertain ownership. They are excluded from held-asset gains and losses.</p>"

    def name(key):
        if key in after or key in before:
            return asset_link(after.get(key) or before[key])
        from services.season_review import label

        a = dict(
            id=key,
            name=label(data, key[7:])
            if key.startswith("player:")
            else "{} round {} · original franchise #{}".format(*key.split(":")[1:]),
        )
        return asset_link(a)

    activity = ""
    last = {key: i for i, event in enumerate(ledger) for key, _ in event["moves"]}
    for i in range(len(ledger) - 1, max(-1, len(ledger) - 41), -1):
        rec = ledger[i]
        action = {
            "trade": "Trade",
            "draft": "Rookie selection",
            "waiver": "Waiver",
        }.get(rec["kind"], "Roster change")
        row = ""
        incoming = []
        for key, sign in rec["moves"]:
            desc = "Received" if sign > 0 else "Sent or released"
            row += f"<p>{desc} · {name(key)}</p>"
            if sign > 0 and i == last[key] and key in after:
                incoming.append(after[key]["value"])
        if incoming and None not in incoming:
            row += f"<p>Still held · {len(incoming)} priced at {fmt(sum(incoming))} now. Outgoing cost is separate.</p>"
        if rec["kind"] == "trade":
            row += link(
                "/trades/history/" + quote(rec["tid"], safe=""),
                "Trade Tree and original prices",
            )
            if q.get("from_trade") == rec["tid"]:
                receipt = trade_quotes(rec, s["league"])
                for key, val in receipt["quotes"].items():
                    row += f"<p>{name(key)} · {fmt(val['value'])} · {e(val['source'])} · {stamp(val['date'])}</p>"
                if "received" in receipt:
                    row += f"<p>At the trade · {fmt(receipt['received'])} received − {fmt(receipt['sent'])} sent = {fmt(receipt['received'] - receipt['sent'], True)}</p>"
                    from src.core.valuation.config import NORMALIZATION_VERSION

                    for key, sign in rec["moves"]:
                        val = receipt["quotes"][key]
                        a = after.get(key)
                        if (
                            sign > 0
                            and a
                            and i == last[key]
                            and a["source"] == val["source"]
                            and val["version"] == NORMALIZATION_VERSION
                            and a["value"] is not None
                        ):
                            row += f"<p>{name(key)} since receipt · {delta(a['value'], val['value'])}</p>"
                else:
                    row += "<p>No complete, simultaneous package prices verified. Dated quotes are separate estimates.</p>"
                body += card("Trade evidence · " + stamp(rec["at"]), row)
            else:
                row += link(
                    route(**dict(q, from_trade=rec["tid"])), "Inspect original prices"
                )
        activity += fold(action + " · " + stamp(rec["at"]), row)
    if len(ledger) > 40:
        activity += "<p>Showing the latest 40 changes. See Transactions for earlier activity.</p>"
    missing = before.keys() ^ after.keys()
    if missing:
        activity += fold(
            "Assets entering or leaving the portfolio",
            "".join(
                "<p>"
                + ("In · " if k in after else "Out · ")
                + name(k)
                + " · "
                + fmt((after.get(k) or before[k])["value"])
                + "</p>"
                for k in sorted(missing)
            ),
        )
    return card("What changed?", body) + card(
        "Recorded moves",
        (activity or "<p>No matching dated moves were verified for this interval.</p>")
        + link("/transactions", "Review Transactions"),
    )


def context(data, rid, s, old, viewer):
    from services.franchise_planning import league_context

    ctx = league_context(data, int(rid))
    report = ctx["results"][int(rid)]
    scoring = ctx["scoring"].get(int(rid))
    order = cohort(s).get(rid, {})
    picks = cohort(s, "Picks").get(rid, {})
    text = grid(
        [
            ("Value rank", fmt(order.get("rank"))),
            ("Scoring rank", fmt(scoring)),
            ("Pick value rank", fmt(picks.get("rank"))),
        ]
    )
    text += "<p>Ranks need matching league coverage. Neutral prices measure asset value. They do not predict wins.</p>"
    record = report["peer_record"]
    if record["weeks"]:
        text += f"<p>All-play · {record['wins']} wins, {record['losses']} losses and {record['ties']} ties over {len(record['weeks'])} weeks.</p>"
    peers = [r["peer_record"] for r in ctx["results"].values()]
    if record["weeks"] and all(p["weeks"] == record["weeks"] for p in peers):

        def wins(p):
            return 2 * p["wins"] + p["ties"]

        text += f"<p>All-play rank · #{1 + sum(wins(p) > wins(record) for p in peers)} of {len(peers)}. Ties count as half a win.</p>"
    if rid != viewer:
        return card("Value and results", text)
    from src.platform.league_context import current_league_context
    from src.core.intelligence.team_strength import compatible_profile

    runtime = current_league_context()
    if runtime and data.get("team_strength"):
        profile = compatible_profile(data, runtime.projection.snapshot())
        if profile:
            member = profile["teams"].get(int(rid)) or profile["teams"].get(rid) or {}
            weekly = (member.get("horizons") or {}).get("current_week") or {}
            if (
                weekly.get("availability") == "complete"
                and weekly.get("total") is not None
            ):
                text += f"<p>Week {e(profile['current_week'])} · projected best lineup {fmt(weekly['total'])} points"
                if weekly.get("league_rank"):
                    text += f" · #{e(weekly['league_rank'])}"
                text += " · separate from your submitted starters.</p>"
    ages = [
        p["age"]
        for p in ctx["team"].get("players") or []
        if p.get("roster_slot") == "Starter"
        and type(p.get("age")) in (int, float)
        and p["age"] > 0
    ]
    if ages:
        text += f"<p>Median age · {fmt(median(ages))} across {len(ages)} submitted starters with a recorded age.</p>"
    tasks = []
    if old and compatible(old, s):
        left = old["teams"][rid]["assets"]
        for key, asset in s["teams"][rid]["assets"].items():
            prior = left.get(key) or {}
            if asset.get("band") == "Early" and prior.get("band") in ("Mid", "Late"):
                tasks.append(
                    (
                        f"{asset['name']} moved from {prior['band']} to Early. Check the original franchise and pricing basis before spending it. The final slot can differ.",
                        "/picks/" + canonical_pick_id(*key.split(":")[1:]),
                        "Inspect pick",
                    )
                )
                break
    if scoring and order and scoring != order["rank"]:
        tasks.append(
            (
                f"Scoring ranks #{scoring} and value ranks #{order['rank']}. Check lineup strength and depth before changing direction.",
                route("window"),
                "Compare competitiveness",
            )
        )
    if comparable(old, s, rid, "Picks") and measure(old, rid, "Picks") > measure(
        s, rid, "Picks"
    ):
        tasks.append(
            (
                f"Draft capital fell by {fmt(measure(old, rid, 'Picks') - measure(s, rid, 'Picks'))}. Check picks spent and remaining flexibility before committing more.",
                route("draft"),
                "Review draft capital",
            )
        )
    t = s["teams"][rid]
    total = measure(s, rid)
    if total:
        slots = safe_slots(data)
        for k, (v, _, _, _) in sorted(t["groups"].items(), key=lambda r: -r[1][0]):
            if k not in slots:
                continue
            pos = cohort(s, k)
            if pos and v > pos[rid]["average"] and v / total >= 0.3:
                tasks.append(
                    (
                        f"{k} holds {v / total:.0%} of value, above the league average in points. {slots[k]} Check depth before changing a productive group.",
                        route("plan"),
                        "Review the plan",
                    )
                )
                break
    if t["groups"]["Total"][1] < t["groups"]["Total"][2]:
        tasks.append(
            (
                "Missing prices limit the comparison. Check the excluded assets before using this subtotal.",
                "/market",
                "Review Market",
            )
        )
    if not ctx["closed"]:
        text += link(
            f"/trades/recommended?front_office={viewer}", "Review trade options"
        )
    if ctx["closed"]:
        text += "<p>" + e(ctx["closed"]) + " Use the Calculator for planning only.</p>"
    text += "".join(f"<p>{e(t)}</p>" + link(url, title) for t, url, title in tasks[:3])
    return card(
        "Value and results",
        text
        + f"<p>{link(route('season'), 'Season Performance')} {link(route('plan'), 'Offseason Plan')} {link('/trades/calculator?front_office=' + viewer, 'Open Calculator')}</p>",
    )


def safe_slots(data):
    slots = (data.get("league") or {}).get("roster_positions") or []
    return {
        k: (
            "Superflex can increase demand for quarterbacks."
            if k == "QB" and "SUPER_FLEX" in slots
            else f"The lineup has {slots.count(k)} dedicated {k} slots."
        )
        for k in set(slots) - {"BN", "TAXI", "IR", "FLEX", "SUPER_FLEX"}
    }


def personal_view(data, t, personal, reader):
    from services.personal_rankings import (
        personal_values,
        build_universe,
        PersonalRankingError,
        RELATIVE_METHOD,
    )

    try:
        result = personal_values(
            personal,
            build_universe(data, reader(), requested_ids=personal.get("order") or []),
        )
    except PersonalRankingError:
        return card(
            "Custom today",
            "<p>Open My DTOS when the matching Market board is ready. Your rankings are unchanged.</p>",
        )
    method = (
        "Relative Priced-Order"
        if result["method"] == RELATIVE_METHOD
        else "Absolute Slot"
    )
    values = {
        k: result["values"][k]
        for k in t["assets"]
        if result["values"].get(k) is not None
    }
    label = fmt(sum(values.values())) if values else "No compatible prices"
    return card(
        "Custom today · " + method,
        f"<p>Priced subtotal · {label} · {len(values)} of {len(t['assets'])} known assets. Your saved board does not affect Neutral history or league ranks.</p>"
        + fold(
            "Personal prices",
            "".join(
                f"<p>{asset_link(t['assets'][k])} · {fmt(v)}</p>"
                for k, v in values.items()
            ),
        ),
    )


def render_value(data, viewer, query, personal, reader):
    viewer = str(viewer)
    q = {
        k: v
        for k, v in query.items()
        if k
        in (
            "view",
            "team",
            "scope",
            "position",
            "selected",
            "sort",
            "format",
            "since",
            "week",
            "from_trade",
        )
    }
    q["league"] = str(data["league"]["league_id"])
    rows = current(data)
    s = rows[-1]
    outer = '<link rel="stylesheet" href="/static/css/franchise-planning.css"><div class="fp fv" data-franchise-planning>'
    if q["view"] == "dynasty":
        return outer + standings(rows, viewer, q) + "</div>"
    rid = q.get("team") if q.get("team") in s["teams"] else viewer
    if q.get("scope") in ("all", "365", "1095"):
        rows = prior_seasons(data, rows[0]) + rows
    graph, selected = chart(rows, rid, q)
    choices = [r for r in selected[:-1] if compatible(r, s)]
    previous = next((r for r in reversed(choices) if r["at"] == q.get("since")), None)
    if not previous:
        previous = next(
            (r for r in reversed(choices) if comparable(r, s, rid)),
            choices[-1] if choices else None,
        )
    old = detail(previous)
    if len(choices) > 1:
        graph += form(
            dict(q, since=previous["at"]),
            dict(
                since=(
                    "Explain movement since",
                    {r["at"]: stamp(r["at"]) for r in reversed(choices)},
                )
            ),
        )
    body = f'<p class="fp-caption">{e(s["teams"][rid]["name"])} · {e(data["league"].get("name") or "Current league")}</p>'
    if (
        q.get("scope") in ("all", "365", "1095")
        and s.get("previous") not in ("", "0")
        and rows[0]["season"] == s["season"]
    ):
        body += "<p>Previous season values need saved prices and verified continuity between the two leagues.</p>"
    if len(selected) > 1 and not previous:
        body += "<p>These observations use separate seasons or pricing methods. A direct change would be misleading.</p>"
    actions = {}
    from src.core.intelligence.trade_window import trade_window_reason

    if not trade_window_reason(data["league"], data.get("week")):
        from src.core.player_ownership import PlayerOwnershipIndex
        from src.ui.player_actions import player_action

        ownership = PlayerOwnershipIndex(data)
        for key in s["teams"][rid]["assets"]:
            if not key.startswith("player:"):
                continue
            flags = (personal or {}).get("preferences", {}).get(key) or {}
            if flags.get("protect" if viewer == rid else "avoid"):
                continue
            label, url = player_action(
                ownership.resolve(key[7:], int(viewer)), key[7:], int(viewer)
            )
            if url:
                actions[key] = link(url, label)
    body += (
        overview(rows, old, rid)
        + graph
        + movement(data, rid, old, s, q)
        + breakdown(s, rid, old, actions)
        + context(data, rid, s, old, viewer)
    )
    if rid == viewer:
        if personal and reader and q.get("format") == "personal":
            body += personal_view(data, s["teams"][rid], personal, reader)
        elif personal:
            body += link(
                route(**dict(q, format="personal")), "Inspect my Custom prices"
            )
        weeks = (data.get("season_matchups") or {}).get("lineup_evidence") or {}
        if weeks:
            text = "<p>A saved roster can verify players without verifying every pick. These quotes are separate from total franchise history.</p>"
            text += form(
                q, dict(week=("Saved roster", {k: f"Week {k}" for k in weeks}))
            )
            if q.get("week") in weeks:
                prior = earlier_roster(data, rid, int(q["week"]))
                if prior:
                    text += f"<p>{stamp(prior['at'])} · {len(prior['quotes'])} of {prior['count']} players have compatible earlier quotes.</p>"
                    for key, price in prior["quotes"].items():
                        from services.season_review import label

                        text += f"<p>{asset_link(dict(id=key, name=label(data, key[7:])))} · {fmt(price['value'])} · {e(price['source'])} · {stamp(price['date'])}</p>"
                else:
                    text += "<p>No matching saved lineup was verified for this franchise and week.</p>"
            body += card("Earlier roster evidence", text)
    return outer + body + navigation("value") + "</div>"
