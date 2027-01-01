"""League and report comparisons over already selected, prepared observations."""
from collections import Counter, defaultdict
from html import escape
from math import fsum, isfinite
from statistics import mean

from src.ui.club import crest
from src.ui.intelligence_presentation import lineup_slot_label


def mark(team):
    name = team.get("team_name") or team.get("team") or "Franchise"
    avatar = str(team.get("avatar") or "")
    image = ""
    if avatar and avatar.isascii() and all(c.isalnum() or c in "-_" for c in avatar):
        image = (f'<img src="https://sleepercdn.com/avatars/thumbs/{avatar}" width="38" height="38" '
                 'alt="" loading="lazy" decoding="async" onerror="this.hidden=true">')
    return f'<span class="lb-mark" aria-hidden="true">{crest(name)}{image}</span>'


def known(value):
    return type(value) in (int, float) and isfinite(value)


def closest(view):
    """Require competition and two full totals, never compare live or old predictions."""
    if view.get('period') not in ('current', 'future') or not view.get("opponents_locked"):
        return None
    pairs = []
    for key, sides in view["groups"].items():
        if len(sides) != 2 or view["states"].get(key) != "pregame":
            continue
        if any(not known(s.get("projection")) for s in sides):
            continue
        if not sides[0].get("roster_id") or not sides[1].get("roster_id") or sides[0]["roster_id"] == sides[1]["roster_id"]:
            continue
        a, b = (side["projection"] for side in sides)
        pairs.append((abs(a - b), -(a + b), key))
    return min(pairs)[2] if len(pairs) >= 2 else None


def slot_totals(sides, field):
    """Return only additive contributions, grouped by assigned slot, not eligibility."""
    if len(sides) != 2 or field not in {"actual", "projection"}:
        return {}
    seen = set()
    counts = []
    totals = []
    for side in sides:
        rows = side.get("lineup") or []
        if not rows or len(rows) != side.get("expected_slots") or not known(side.get(field)):
            return {}
        groups = defaultdict(list)
        for row in rows:
            pid = str(row.get("player_id") or "")
            slot = row.get("slot")
            if (not pid or pid == '0' or pid in seen or not slot or slot == "Source starter"
                    or not known(row.get(field)) or (field == "projection" and row.get("participation_gap"))):
                return {}
            seen.add(pid)
            groups[slot].append(row[field])
        counted = {slot: fsum(values) for slot, values in groups.items()}
        if abs(fsum(counted.values()) - side[field]) > .00500001:
            return {}
        totals.append(counted)
        counts.append(Counter(row["slot"] for row in rows))
    if counts[0] != counts[1]:
        return {}
    return {key: (totals[0][key], totals[1][key]) for key in totals[0]}


def difference_bar(label, delta, scale):
    pct = abs(delta) * 50 / scale if scale else 0
    start = 50 if delta >= 0 else 50 - pct
    return (f'<div class="lb-swing" data-side="{"left" if delta < 0 else "right"}">'
            f'<b>{escape(str(label))}</b><strong>{delta:+.2f}</strong>'
            f'<span class="lb-axis" aria-hidden="true"><i style="width:{pct:.3f}%;left:{start:.3f}%"></i></span></div>')


def breakdown(sides, state, *, component=None):
    if len(sides) != 2:
        return ""
    left, right = sides
    if right.get("is_viewer"):
        left, right = right, left
    label = "Projected" if state == "pregame" else "Final" if state == "final" else "Current"
    if component is not None:
        label = f"Week {int(component)} · {label}"
    field = "projection" if state == "pregame" else "actual"
    values = slot_totals([left, right], field)
    if not values:
        return ('<p class="lb-note">Slot comparison needs two matching lineups with individual scores '
                'that add up to both totals. Check the listed starters below.</p>')
    margins = {slot: round(a - b, 2) for slot, (a, b) in values.items()}
    peak = max(map(abs, margins.values()))
    rows = "".join(difference_bar(lineup_slot_label(slot), delta, peak) for slot, delta in margins.items())
    details = "".join(f'<li>{escape(lineup_slot_label(key))} · {a:.2f} vs {b:.2f}</li>'
                      for key, (a, b) in values.items())
    a, b = escape(left["team"]), escape(right["team"])
    margin = left[field] - right[field]
    return (f'<section class="lb-breakdown"><h3>{label} edge by slot</h3>'
            f'<p>From {a}’s side · <b>{margin:+.2f}</b> vs {b}</p>{rows}'
            f'<details><summary>Both lineups by slot</summary><p>{a} vs {b} · each player counted in their '
            'assigned slot only. Displayed differences can round separately.</p>'
            f'<ul>{details}</ul></details></section>')


def season_form(report):
    valid = [r for r in report["weekly"] if known(r.get("points")) and known(r.get("league_average"))]
    if not valid:
        return '<p class="lb-note">Weekly comparison needs scores for the full league in the same week.</p>'
    deltas = [r["points"] - r["league_average"] for r in valid]
    avg = mean(deltas)
    status = "above" if avg > 0 else "below" if avg < 0 else "level with"
    expected = len(report["expected_weeks"])
    qualifier = " · Partial" if len(valid) != expected else ""
    if any(r.get("retained") for r in valid):
        qualifier += " · Includes saved results"
    details = "".join(f'<li>Week {r["week"]} · {r["points"]:.2f} vs {r["league_average"]:.2f}'
                      f' ({delta:+.2f})</li>' for r, delta in zip(valid, deltas))
    scale = max(map(abs, deltas))
    bars = "".join(difference_bar(f'W{row["week"]}', delta, scale)
                   for row, delta in list(zip(valid, deltas))[-5:])
    return (f'<section class="lb-form"><small>Regular season · {len(valid)} of {expected} weeks{qualifier}</small>'
            f'<h2>{abs(avg):.2f} points per week {status} league average</h2>'
            f'<p>Your average <b>{mean(r["points"] for r in valid):.2f}</b> · League '
            f'<b>{mean(r["league_average"] for r in valid):.2f}</b></p>'
            f'<h3>Recent weeks vs average</h3>{bars}'
            '<details><summary>All matched scores</summary><p>Your points vs the league mean, including your team. '
            f'Only weeks with every team counted.</p><ul>{details}</ul></details></section>')


def reports_nav():
    return ('<nav class="lb-links" aria-label="League reports">'
            '<a href="/front-offices/planning?view=season">Season</a>'
            '<a href="/front-offices/planning?view=coaching">Coaching</a>'
            '<a href="/front-offices/planning?view=window">Window</a>'
            '<a href="/fois">Grades</a></nav>')
