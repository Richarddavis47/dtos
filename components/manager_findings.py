"""Supporting observations for a manager report. No grade calculation."""
from src.ui import customer_experience as cx

from html import escape
from statistics import mean
from urllib.parse import quote, urlencode

from services.manager_comparison import AREAS, board, trades
from services.manager_report import recent_finish, current_team
from src.ui.customer_experience import counted
from src.ui.intelligence_presentation import lineup_slot_label


def peer_view(data, scores, retained, league_id, area, period, roster):
    area, period, choices, rows = board(data, scores, retained, area, period)

    def selector(name, title, options, chosen):
        return (
            f'<label>{title}<select data-report-period autocomplete="off" name="{name}">'
            + "".join(
                f'<option value="{key}"{" selected" if chosen == key else ""}>{escape(value)}</option>'
                for key, value in options.items()
            )
            + "</select></label>"
        )

    body = (
        '<a class="back" href="/fois?'
        + urlencode(dict(league_id=league_id))
        + '">← Manager grades</a>'
        '<h2>Compare managers</h2><form method="get" action="/fois" class="card manager-compare">'
        f'<input name="league_id" type="hidden" value="{escape(league_id)}">'
        + selector("area", "Compare", AREAS, area)
        + selector("period", "Period", choices, period)
        + '<button class="ds-action primary" type="submit">Show comparison</button></form>'
        "<p>Periods depend on the selected area. Listed by name. Ranks use matching records only.</p>"
    )
    if period == "current":
        body += "<p>Franchise results include work by other managers. These figures do not grade individual decisions.</p>"
    if not rows:
        return body + "<p>There are no saved manager reports for this league yet.</p>"
    for s, r in rows:
        team = current_team(data, s)
        own = bool(
            team and roster is not None and str(team["roster_id"]) == str(roster)
        )
        path = (
            "/fois/gms/"
            + quote(s.gm_id or "", safe=":")
            + "?"
            + urlencode(dict(league_id=league_id, area=area, period=period))
        )
        body += (
            '<article class="card manager-row">'
            + ("<strong>Your franchise</strong>" if own else "")
            + f"<h3>{escape(s.gm_name or 'Manager name missing')}</h3><p>{escape(s.franchise_name or 'Franchise name missing')}</p>"
            f"<b>{escape(r['label'])}</b>"
        )
        if r.get("rank"):
            body += f"<p>#{r['rank']} of {r['size']} comparable teams</p>"
        body += f"<p>{escape(r['note'])}</p>"
        ends = recent_finish(s)
        if ends:
            a, b = ends
            body += f"<p>Finishes · {a['season']} #{a['finish']} → {b['season']} #{b['finish']}</p>"
        body += (
            f'<a class="ds-action" href="{escape(path)}">Open report card</a></article>'
        )
    return (
        "<style>.manager-compare label,.manager-compare select{display:block;width:100%;max-width:100%;min-height:44px;margin-bottom:8px}.manager-row{overflow-wrap:anywhere;margin-block:10px}.manager-row strong{color:var(--accent)}</style>"
        + body
    )


def trade_record(score, current):
    from src.core.fois.manager_history import scouting

    html = ""
    years = trades(score)
    if years:
        html += "<h4>Recorded manager seasons</h4><p>Season ownership can include shared duties. Each package counts once for this side.</p>"
    for row in years:
        counts = row["counts"]
        n = sum(counts.get(k, 0) for k in ("favorable", "mixed", "unfavorable"))
        html += (
            f"<p><b>{row['year']}</b> · {counted(counts['trades'], 'trade')}. "
            f"{counts.get('rated', 0)} rated at the time. {counts.get('priced', 0)} with full Market comparisons.</p>"
        )
        if n:
            html += (
                f"<p>{n} with enough follow-up · {counts.get('favorable', 0)} favorable, "
                f"{counts.get('unfavorable', 0)} unfavorable, {counts.get('mixed', 0)} mixed or even.</p>"
            )
        if counts.get("developing"):
            html += f"<p>Still developing · {counts['developing']}. Kept out of the outcome counts.</p>"
        if row["n"]:
            html += (
                f"<p>Market difference at the time · mean {row['average']:+.1f}%, median {row['median']:+.1f}% "
                f"across {counted(row['n'], 'package')} with a positive outgoing price.</p>"
            )
        example = row["example"]
        if example:
            html += (
                f"<p>{escape(example['date'])} · Received {example['received']:,.2f} Market points for {example['given']:,.2f} "
                f"({example['received'] - example['given']:+,.2f})."
            )
            if example["outcome"]:
                html += f" Later outcome · {example['outcome']}."
            html += "</p>"
        if counts.get("packages"):
            html += (
                f"<p>Across {counted(counts['packages'], 'recorded package')} · {counts.get('in', 0)} picks in, {counts.get('out', 0)} out. "
                f"First-round picks · {counts.get('first_in', 0)} in, {counts.get('first_out', 0)} out. "
                f"Multiple assets for one player · {counts.get('many_for_one', 0)}.</p>"
            )
    if years:
        html += "<p>Raw price differences omit roster fit and package premiums. Later results use the original follow-up assessments.</p>"
    behavior = score.gm_behavioral_profile or {}
    if (
        behavior.get("league_id") == score.league_id
        and behavior.get("gm_id") == score.gm_id
    ):
        text = scouting(behavior)
        if text:
            html += f"<p>At assessment · {escape(text)} This does not predict interest in an offer.</p>"
    stats = current.get("study", {}).get("patterns")
    if stats:
        html += f"<h4>Franchise activity · {current['sample']['season']}</h4><p>{counted(stats['count'], 'observed trade')}."
        if stats["ages"]:
            html += f" Players with a known age at acquisition · {stats['ages']['under 25']} under 25 and {stats['ages']['25 or older']} aged 25 or older."
        study = current["study"]
        if study.get("at_deadline"):
            html += f" Recorded in the configured deadline week (Week {study['deadline']}) · {study['at_deadline']}."
        if stats["partners"]:
            html += f" Most deals with one team · {max(stats['partners'].values())}."
        html += "</p>"
    return html


def assets(current):
    result = current.get("portfolio") or {}
    if not result:
        return ""
    html = ""
    if result["ages"]:
        html += f"<p>Average roster age · {mean(result['ages']):.1f} across {len(result['ages'])} of {result['size']} players.</p>"
    if not result.get("at"):
        return (
            html
            + "<p>No matching franchise value update. Review the recorded roster moves below.</p>"
        )
    amount = result["total"]
    subtotal, n, total, _ = result["coverage"]
    html += (
        f"<h4>Neutral Market · {escape(cx.readable_time(result['at']))}</h4>"
    )
    if amount is None:
        html += f"<p>Priced subtotal · {subtotal:,} across {n} of {total} recorded assets. The full total is unconfirmed.</p>"
    else:
        html += f"<p>{amount:,} points including {result['picks']:,} in picks."
        if result.get("top") is not None:
            html += f" Up to three top players account for {result['top']:.1f}%."
        html += "</p>"
    movement = result.get("movement")
    now = result.get("standing")
    if now and now["share"] is not None:
        html += f"<p>League value share · {now['share']:.2f}%."
        previous = result.get("previous_standing")
        if previous and previous["share"] is not None:
            html += (
                f" Change · {now['share'] - previous['share']:+.2f} percentage points."
            )
        html += "</p>"
    if not movement or movement["total"] is None:
        return (
            html
            + "<p>Movement needs two fully priced updates on the same basis for this franchise.</p>"
        )
    html += (
        f"<p>Since {escape(cx.readable_time(result['prior']))} · {movement['total']:+,} points. "
        f"Held players {movement['held_players']:+,}, held picks {movement['held_picks']:+,}, "
        f"roster changes {movement['ownership']:+,}, uncertain ownership {movement['uncertain']:+,}.</p>"
    )
    if "draft_delta" in result:
        html += f"<p>Draft capital alone · {result['draft_delta']:+,}. Already included in the total.</p>"
    for key, number in movement["components"].items():
        if key.endswith((" · in", " · out")):
            html += f"<p>{escape(key)} · {number:+,}</p>"
    return (
        html
        + "<p>Transfers use prices at the two dates. They do not measure profit. Market changes on held assets are separate from management decisions.</p>"
    )


def lineup_record(current):
    stats = current.get("study", {}).get("coaching")
    if not stats or not stats["covered"]:
        return ""
    html = f"<p>{stats['points']:.2f} starting points across {stats['covered']} of {stats['expected']} regular-season weeks."
    if stats["deviation"] is not None:
        html += (
            f" Weekly standard deviation · {stats['deviation']:.2f}. "
            f"Highest · Week {stats['high']['week']} ({stats['high']['submitted']:.2f}). "
            f"Lowest · Week {stats['low']['week']} ({stats['low']['submitted']:.2f})."
        )
    html += "</p>"
    if stats.get("empty"):
        html += f"<p>Empty starter slots recorded · {stats['empty']}. Availability at kickoff may differ.</p>"
    if stats["zeros"]:
        html += f"<p>Recorded zero scores among listed starters · {stats['zeros']}. A zero cannot establish an absence.</p>"
    for slot, row in stats["slots"].items():
        html += f"<p>{escape(lineup_slot_label(slot))} · {row['average']:.2f} per week over {counted(row['weeks'], 'week')}."
        if row["compared"]:
            html += f" Above peer average {row['above']} times and below it {row['below']} times across {counted(row['compared'], 'matched week')}."
        html += "</p>"
    return html


def packages(study, kinds):
    rows = [d for d in study.get("decisions", []) if d["move"]["kind"] in kinds]
    html = ""
    bids = [d["move"]["bid"] for d in rows if d["move"].get("bid") is not None]
    if bids:
        html += f"<p>Waiver budget spent · {sum(bids)} across {counted(len(bids), 'known bid')}. Only completed acquisitions count.</p>"
    for row in rows[:6]:
        move = row["move"]
        incoming = move.get("received") or ", ".join(p["name"] for p in move["players"])
        html += f"<h4>{escape(incoming)}</h4><p>{escape(move['cost'])}."
        if move["date"]:
            html += f" {escape(cx.eastern_day(move['date']))}."
        selection = row["selection"]
        if selection:
            html += f" Original pick · {escape(selection['original'] or 'Original franchise unconfirmed')}."
            html += (
                " Selection credited to this manager."
                if selection["credited"]
                else " Selecting manager unconfirmed for this report."
            )
        if type(move.get("priority")) is int:
            html += f" Waiver priority · {move['priority']}."
        html += "</p>"
        for detail in row["additions"]:
            p = detail["player"]
            if p["weeks"] and p["tracked"] == p["weeks"]:
                html += f"<p>{escape(p['name'])} · {p['points']:.2f} points on the roster over {counted(p['weeks'], 'week')}, including {p['starter_points']:.2f} starting points.</p>"
            elif p["weeks"]:
                html += f"<p>{escape(p['name'])} · {p['points']:.2f} rostered points. Starts not fully recorded.</p>"
            if detail["post"]:
                post = detail["post"]
                html += f"<p>Playoffs separately · {post['lineup']:.2f} starting points in {counted(post['weeks'], 'recorded week')}.</p>"
            if detail["later"]:
                html += f"<p>Later trade · The whole package brought back {escape(detail['later'])}. No individual share assigned.</p>"
            elif p["exit"]:
                html += f"<p>{escape(p['exit_reason'])} in Week {p['exit']}.</p>"
            held = detail["held"]
            if held and held["value"] is not None:
                html += f"<p>On the latest roster · {held['value']:,} Neutral Market points.</p>"
        for name, line in row["sent"]:
            html += f"<p>Sent away · {escape(name)} contributed {line['lineup']:.2f} starting points for the recipient over {counted(line['weeks'], 'recorded week')}. This is not a projection for the former team.</p>"
        if move["tid"]:
            html += f'<a class="ds-action" href="/trades/history/{quote(str(move["tid"]), safe="")}">View trade and later moves</a>'
    if "waiver" in kinds:
        for player, o in study.get("releases", []):
            html += f"<p>Hindsight · After release, {escape(player)} scored {o['lineup']:.2f} starting points on a different team. This alone cannot judge the drop.</p>"
    if len(rows) > 6:
        html += "<p>Showing six examples. See the roster moves below for more.</p>"
    return html
