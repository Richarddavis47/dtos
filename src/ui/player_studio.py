"""Phone-first views over admitted evidence. No pricing, optimization or persistence."""
from html import escape
from math import fsum
from urllib.parse import quote, urlencode

from src.core.player_value_projection.sleeper_actuals import actual_display, score_number
from src.ui.club import portrait, ROOT
from src.ui.customer_experience import readable_time
from src.ui.market_movement import price_movement

STYLES = '<style>' + (ROOT / 'css/player_studio.css').read_text(encoding='utf-8') + '</style>'


def link(pid, origin, **params):
    query = urlencode({k: v for k, v in {**origin, **params}.items() if v is not None})
    return "/players/" + quote(str(pid), safe="") + ("?" + escape(query) if query else "")


def _number(n, *, price=False):
    if score_number(n) is None:
        return "—"
    return f"{n:,}" if price else actual_display(n)


def _identity(row, url=""):
    p = row["profile"]
    meta = " · ".join(str(s) for s in (p.position, p.nfl_team, f"Age {p.age:g}" if type(p.age) in (int, float) and p.age else "") if s)
    status = escape(str(row["status"]))
    name = escape(p.name)
    if url:
        name = f'<a href="{url}">{name}</a>'
    badge = "ok" if status == "Active" else "watch"
    return (f'<div class="ps-person">{portrait(row["pid"])}<div><h2>{name}</h2>'
            f'<span>{escape(meta)}</span> <b class="ps-badge {badge}">{status}</b></div></div>')


def _season(row):
    rank = row.get('season_rank')
    return escape(rank.detail) if rank else 'No comparable total'


def _ranks(row):
    return " · ".join(f"{escape(pos)} #{n} of {size}" for pos, (n, size) in row["ranks"].items()) or "—"


def _window(sample, count=4):
    if not sample or len(sample.games) < count:
        return None
    return fsum(v for _, v in sample.games[-count:]) / count


def _scoring(row, anchor="game-log"):
    sample = row["sample"]
    if not sample or not sample.games:
        return (f'<section class="ps-card" id="{anchor}"><h2>Game log</h2>'
                '<p>No matched game scores. A roster spot or a forecast cannot verify a game played.</p>'
                + (f'<p>{escape(sample.detail)}</p>' if sample else '') + '</section>')
    recent = sample.games[-4:]
    span = max(abs(v) for _, v in recent) or 1
    chart, log = [], []
    for week, v in recent:
        tone = "loss" if v < 0 else "flat" if v == 0 else "gain"
        chart.append(f'<div class="ps-bar {tone}"><strong>{actual_display(v)}</strong>'
                     f'<i style="height:{round(abs(v)*60/span)}px"></i><span>W{week}</span></div>')
    for w, v in reversed(sample.games):
        correction = " · corrected" if w in sample.corrections else ""
        log.append(f'<li><span>Week {w}{correction}</span><b>{actual_display(v)}</b></li>')
    movement = ""
    if len(sample.games) >= 8:
        previous = fsum(v for _, v in sample.games[-8:-4])/4
        movement = f'<p>Last four vs prior four · <b>{_window(sample) - previous:+.2f} PPG</b></p>'
    return (f'<section id="{anchor}" class="ps-card"><header><h2>Scoring</h2>'
            f'<span>{sample.season} · {len(sample.games)} scored games</span></header>'
            f'<div class="ps-bars">{"".join(chart)}</div>{movement}'
            f'<details><summary>Game log · {actual_display(fsum(v for _, v in sample.games))} points in sample</summary>'
            f'<ol>{"".join(log)}</ol></details><small>{escape(sample.detail)}</small></section>')


def _movement(row):
    return price_movement(row["trend"], "player:" + row["pid"]) or "No comparable dated prices"


def _market(row):
    trend = row["trend"]
    history = [(r["observed_at"], r["value"]) for r in trend.get("checkpoints") or ()
               if r.get("comparison_status") == "used" and score_number(r.get("value")) is not None]
    chart = ""
    if len(history) >= 2:
        values = [n for _, n in history]
        low, high = min(values), max(values)
        points = " ".join(f"{i*298/(len(values)-1):.2f},{(high-n)*38/(high-low)+5 if high>low else 24:.2f}"
                          for i, n in enumerate(values))
        log = "".join(f'<li>{escape(readable_time(t))}<b>{n:g}</b></li>' for t, n in reversed(history))
        chart = (f'<svg class="ps-line" aria-hidden="true" viewBox="0 0 298 48" preserveAspectRatio="none">'
                 f'<polyline points="{points}" fill="none" stroke="currentColor" stroke-width="2"/></svg>'
                 f'<details><summary>Price history · by observation</summary><ol>{log}</ol></details>')
    return (f'<section id="price-history" class="ps-card"><header><h2>Neutral Market</h2>'
            f'<strong>{_number(row["price"],price=True)}</strong></header>{chart}'
            f'<p>{_movement(row)}</p><small>{escape(str(trend.get("current_qualification") or ""))}</small>'
            '<a href="#player-value-evidence">Value, fit and confidence ›</a></section>')


METHOD = ('<details class="ps-method"><summary>How PPG and ranks work</summary>'
          '<p>PPG averages the listed completed games under this league’s scoring. Sleeper scores need '
          'matching NFL game records. Byes and unverified games are omitted. Zeroes and negatives count. '
          'The sample may miss games. Recent PPG needs four scored games.</p>'
          '<p>Season points rank uses primary position and completed games through the stated week. '
          'The measured pool only includes players with scores for every recorded appearance. '
          'Players outside this league’s results can be missing. Tied totals share a place.</p>'
          '<p>PPG ranks cover players with matched scores in this league’s prepared sample. '
          'Ties at two decimals share a rank. One game qualifies, so small samples can move quickly. '
          'Market and personal order are separate. A dash means insufficient evidence.</p></details>')


def overview(row, origin, ownership, decision):
    sample, proj = row["sample"], row["projection"]
    price, custom = row["price"], row["custom"]
    risk = proj.get("participation_label") or (proj.get("gap_label") if proj["value"] is None else "")
    warning = f'<p class="ps-alert">{escape(risk)}</p>' if risk else ""
    compare = link(row["pid"], origin, compare="choose", week=proj["week"])
    return f"""<div class="ps"><section class="ai-context ps-intro" aria-label="Player details">
<div class="ps-top"><div class="ai-player-identity">{_identity(row)}<small>{escape(ownership["label"])}</small></div>
<div class="ps-metrics">
<div><strong>{_number(sample.ppg if sample else None)}</strong>PPG</div>
<div><strong>{escape(str(proj["display"])) if proj["value"] is not None else "—"}</strong>PROJ · W{proj["week"]}</div>
<div><strong>{_number(price,price=True)}</strong><span title="Neutral Market value">MARKET</span></div>
<div><strong>{_number(custom,price=True)}</strong>CUSTOM</div></div>
<small>Season points · {_season(row)}</small>
<small>PPG ranks · {_ranks(row)}{f' · {len(sample.weeks)} games' if sample else ''}</small>
{warning}<section aria-label="Player decision summary" class="ps-reason">{decision}</section>
<nav aria-label="Player shortcuts"><a href="#game-log">Game log</a>
<a href="#price-history">Value</a><a class="ps-primary" href="{compare}">Compare</a></nav></div>
</section><div class="ps-grid">{_scoring(row)}{_market(row)}</div>{METHOD}</div>"""


def selector(pid, name, origin, query, matches):
    back = link(pid, origin)
    hidden = "".join(f'<input type="hidden" name="{k}" value="{escape(str(v))}">' for k, v in origin.items())
    links = "".join(
        f'<a href="{link(pid, origin, compare=other)}">{portrait(other)}<span>{escape(label)}'
        f'<small>{escape(pos)} · {escape(team)} · #{escape(other)}</small></span><b>+</b></a>'
        for label, other, pos, team in matches)
    return STYLES + f"""<div class="ps"><a class="back" href="{back}">← Back to {escape(name)}</a>
<section class="ps-card"><h2>Compare with {escape(name)}</h2>
<form method="get" class="ps-search">{hidden}<input type="hidden" name="compare" value="choose">
<input name="find" type="search" aria-label="Find another player" placeholder="Search players" maxlength="80" required value="{escape(query)}">
<button class="ps-primary">Search</button></form>
<div class="ps-results">{links or ('No matching players. Try a shorter name.' if query else '')}</div></section></div>"""


def comparison(rows, origin):
    left = rows[0]
    back = link(left["pid"], origin)
    content = f'<a class="back" href="{back}">← Back to {escape(left["profile"].name)}</a>'
    right = rows[1]
    names = "".join(f'<div>{_identity(row,link(row["pid"],origin))}'
                    f'<a href="{link(other["pid"],origin,compare="choose")}">Replace</a></div>'
                    for row, other in ((left,right),(right,left)))
    a, b = left["sample"], right["sample"]
    equal = a and b and a.weeks == b.weeks and a.games and b.games
    week = left["projection"]["week"]
    context = f'{escape(str(left["season"]))} · Week {week} projections'
    if not equal:
        context += ' · Scoring samples differ or are incomplete. Compare the listed weeks.'
    if left["profile"].position != right["profile"].position:
        context += ' · Different positions and lineup eligibility.'
    metrics = []

    def pair(label, values, difference=False, price=False, labels=None):
        x, y = values
        delta = ""
        if difference and score_number(x) is not None and score_number(y) is not None:
            gap = abs(x-y)
            delta = f'<small>Gap {_number(gap,price=price)}</small>'
        vx, vy = (escape(v) if isinstance(v, str) else _number(v,price=price) for v in values)
        if labels:
            vx, vy = (escape(str(label)) if value is not None else "—"
                      for value, label in zip(values, labels))
        metrics.append(f'<div><b>{vx}</b><span>{label}{delta}</span><b>{vy}</b></div>')

    pair("Market", [r["price"] for r in rows], True, True)
    pair("Custom", [r["custom"] for r in rows], True, True)
    pair(f"PROJ · W{week}", [r["projection"]["value"] for r in rows], True,
         labels=[r["projection"]["display"] for r in rows])
    pair("Week status", [r["projection"].get("participation_label") or r["projection"].get("gap_label")
                         if r["projection"]["value"] is None else r["projection"].get("participation_label") or "Projected" for r in rows])
    pair("PPG", [s.ppg if s else None for s in (a,b)], equal)
    pair("Last 4 PPG", [_window(s) for s in (a,b)], equal)
    if any(r["projection"].get("eligibility_note") for r in rows):
        pair("Eligibility", [r["projection"].get("eligibility_note") or r["profile"].position for r in rows])
    pair("Scored games", [str(len(s.weeks)) if s else None for s in (a,b)])
    pair("Sample pts", [fsum(v for _, v in s.games) if s and s.games else None for s in (a,b)], equal)
    pair("Season points rank", [_season(r) for r in rows])
    pair("PPG ranks", [_ranks(r) for r in rows])
    evidence = "".join(f'<section class="ps-card"><h3>{escape(r["profile"].name)}</h3>'
                       f'{_movement(r)}{_scoring(r, "game-log-" + str(i))}</section>' for i, r in enumerate(rows))
    return (STYLES + f'<div class="ps">{content}<section class="ps-card"><header><h2>Side by side</h2>'
            f'<a href="{back}">Remove comparison</a></header><div class="ps-pair">{names}</div>'
            f'<p>{context}</p><div class="ps-table">{"".join(metrics)}</div></section>{METHOD}'
            f'<div class="ps-grid">{evidence}</div></div>')
