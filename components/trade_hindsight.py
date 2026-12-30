"""Plain-language views over the admitted historical trade comparison."""
from src.ui import customer_experience as cx

from html import escape
from src.ui.intelligence_presentation import lineup_slot_label


def _text(value):
    return escape(str(value))


def _points(value):
    return "Price not established" if value is None else f"{value:g}"


def _lineup(result):
    before, kept = result["actual_slots"], result["kept_slots"]
    def entries(rows):
        return "".join(f"<li>{_text(lineup_slot_label(e.slot))} · {_text(e.label)} · {e.projected_points:g}</li>"
                       for e in rows)
    matchup = result.get("matchup")
    comparison = ""
    if matchup:
        change = ("The head-to-head result could have changed." if matchup["changed"]
                  else "The head-to-head result stays the same in this replay.")
        comparison = (f'<p>Recorded margin {matchup["margin"]:+.2f}. Replay margin '
                      f'{matchup["possible_margin"]:+.2f}. {change}</p>')
    return (f'<h4>Week {result["week"]} lineup replay · Hindsight</h4><p>Official score {result["official"]:.2f}. '
            f'Best legal lineup with the trade {result["actual_optimal"]:.2f}. Best legal lineup keeping the '
            f'players {result["kept_optimal"]:.2f} ({result["change"]:+.2f}).</p>'
            f'{comparison}'
            f'<details><summary>See starters and linked slot changes</summary><h5>With the trade</h5>'
            f'<ul>{entries(before)}</ul><h5>Keep the players</h5><ul>{entries(kept)}</ul></details>')


def render_outcome(model, comparison, *, preview_url, lineup_url):
    if not comparison:
        return ('<section class="card" id="trade-outcome"><h3>How this trade turned out</h3>'
                '<p>Compare today’s retained assets and later observed scoring. You can also preview '
                'keeping the players where a verified lineup can be replayed.</p>'
                f'<a class="ds-action" href="{_text(preview_url)}">Review trade outcome</a></section>')
    if comparison.get("reason"):
        return f'<section class="card" id="trade-outcome"><h3>How this trade turned out</h3><p>{_text(comparison["reason"])}</p></section>'
    cards = []
    for side in comparison["sides"]:
        production = side["production"]
        headline = "Current value on both paths could not be totaled."
        if side["net"] is not None:
            headline = (f'Observed retained endpoints {side["retained_subtotal"]:g} Market points. '
                        f'Original assets at current prices {side["kept_subtotal"]:g} '
                        f'({side["net"]:+g} for the observed path).')
        elif side["retained_subtotal"] is not None or side["kept_subtotal"] is not None:
            headline = (f'Priced retained endpoints: {_points(side["retained_subtotal"])}. '
                        f'Original assets at current prices: {_points(side["kept_subtotal"])}. '
                        'A whole-package difference could not be established.')
        held = "".join(f'<li><a href="{_text(row["url"])}">{_text(row["label"])}</a> · {_points(row["price"])} '
                       f'<small>Ownership checked {_text(cx.eastern_day(row["as_of"]))}</small></li>' for row in side["held"])
        sent = "".join(f'<li>{_text(row["name"])} · {_points(row["price"])}</li>' for row in side["sent"])
        hops = "".join(
            f'<li><a href="{_text(hop["url"])}">{_text(cx.eastern_day(hop["date"]))} completed exchange</a> · '
            f'{_text(", ".join(hop["sent"]))} → {_text(", ".join(hop["received"]))}. '
            f'{"Exclusive return followed." if hop["exclusive"] else "Shared package; its return stays together."}</li>'
            for hop in side["hops"])
        history = f'<ol>{hops}</ol>' if hops else '<p>No later exchange verified for these receipts.</p>'
        gaps = "".join(f'<li>{_text(gap)}</li>' for gap in side["gaps"])
        scoring = ""
        if production:
            weeks = ", ".join(str(row["week"]) for row in production["weeks"])
            scoring = (f'<p>Comparable Sleeper scoring in regular-season weeks {_text(weeks)}. Players received '
                       f'{production["received"]:.2f} points. Players sent {production["sent"]:.2f} points. '
                       'These are player scores across their recorded teams. Lineup points actually received '
                       'are in the production section below.</p>')
        direct = "".join(
            f'<li>{_text(p["name"])} · {p["points"]:.2f} points across {p["weeks"]} recorded roster weeks'
            + (f' · {p["starter_points"]:.2f} points in {p["starts"]} starts.'
               if p["tracked"] == p["weeks"] else ' · Some starting roles are unrecorded.') + '</li>'
            for p in side["direct"]
        )
        actual = ('<h5>Production received after this trade</h5><ul>' + direct
                  + '</ul><p>Recorded regular-season roster weeks between arrival and departure.</p>'
                  if direct else "")
        lineup = _lineup(side["lineup"]) if side["lineup"] else ""
        cards.append(f'<article class="card"><h4>{_text(side["party"]["name"])}</h4><p>{headline}</p>{scoring}{lineup}'
                     f'{actual}{f"<ul>{gaps}</ul>" if gaps else ""}'
                     f'<details><summary>Where those assets went and current prices</summary>{history}'
                     f'<h5>Observed retained assets</h5><ul>{held or "<li>No retained asset verified for this path.</li>"}</ul>'
                     f'<h5>Original assets given up</h5><ul>{sent or "<li>No player or exact pick recorded.</li>"}</ul>'
                     '<p>Current Market prices do not establish trade-time value. A used pick cannot be priced as an unused pick. '
                     'A linked shared return carries no individual credit.</p></details></article>')
    action = (f'<a class="ds-action" href="{_text(lineup_url)}">What if you kept them? Check the lineup</a>'
              if not comparison["lineup_requested"] else "")
    no_lineup = (f'<p>{_text(comparison["lineup_reason"])}</p>'
                 if comparison.get("lineup_reason") else "")
    if not any(side["direct"] or side["production"] for side in comparison["sides"]):
        no_lineup += '<p>There are no matching scoring weeks for a production comparison here.</p>'
    week = (f' · Week {comparison["week"]}' if type(comparison.get("week")) is int and comparison["week"] > 0
            else ' · Offseason' if comparison.get("week") == 0 else '')
    return (f'<section class="card" id="trade-outcome" data-franchise-planning><h3>How this trade turned out</h3>'
            f'<p>{model["season"]}{week} · Sleeper completed trade.</p>'
            '<p>Original evidence, later player scoring and current Market value describe separate parts of the outcome. '
            'Matchup replays cover one week. Other decisions and playoff outcomes can change.</p>'
            + "".join(cards) + action + no_lineup + '</section>')
