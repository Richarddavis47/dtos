"""Plain-language views of the shared structural franchise outlook."""

from html import escape

from src.ui.customer_experience import counted
from src.ui.intelligence_presentation import lineup_slot_label


def _slots(slots):
    return ", ".join(lineup_slot_label(slot) for slot in slots)


def _draft(row):
    if not row["complete"]:
        return (f"{counted(row['firsts'], 'first-round pick')} individually recorded. "
                "Full ownership for this draft is unconfirmed." if row["firsts"] else
                "Full ownership for this draft is unconfirmed.")
    return f"{counted(row['firsts'], 'first-round pick')} among {counted(row['picks'], 'owned pick')}."


def _stress(row):
    if row is None:
        return "A named replacement exercise needs confirmed starter roles and eligible depth."
    names = escape(" and ".join(row["names"]))
    if row["open"]:
        return f"If {names} left, the eligible roster would have open slots at {escape(_slots(row['open']))}."
    return f"If {names} left, the eligible roster could still fill every starting slot."


def horizons(model, current):
    if not model:
        return ""
    year = model["year"]
    preseason = current.get("stage")
    lead = current["title"]
    if preseason == "complete":
        lead = "Completed season · " + lead
    elif preseason == "pre_draft":
        lead = "Offseason starting point · " + lead
    now = f"<p><strong>{escape(lead)}</strong></p>"
    if current.get("observed"):
        now += f"<p>{escape(current['observed'])}</p>"
    if current.get("weekly"):
        now += f"<p>{escape(current['weekly'])}</p>"
    if current.get("divergence"):
        now += f"<p>{escape(current['divergence'])}</p>"
    cards = [(year, "Current season", now)]
    for offset, key in ((1, "one"), (2, "two")):
        draft = model["capital"][str(year + offset)]
        cards.append((year + offset, "Next season" if offset == 1 else "Following season",
                      f"<p>{_stress(model[key])}</p><p>{escape(_draft(draft))}</p>"))
    return ('<section class="fp-card fp-horizons" aria-label="Three-season franchise outlook">'
            f'<h2>Three-season outlook</h2><p><strong>{escape(model["status"])}</strong> · {escape(current["guidance"])}</p>'
            '<p class="fp-caption">Later seasons show what your current roster could cover under today’s rules. Availability, future rosters and fantasy points are unknown.</p>'
            '<div class="fp-grid">' + "".join(
                f'<article class="fp-card"><h3>{y} · {label}</h3>{body}</article>'
                for y, label, body in cards) + '</div></section>')


def positions(model):
    if not model or not model["positions"]:
        return ""
    lines = []
    for pos, row in model["positions"].items():
        body = f"{counted(row['eligible'], 'eligible roster option')}"
        if model["starter_count"]:
            body += f" · {counted(row['starts'], 'starter')} at this position"
            if row["backups"]:
                body += f" · {counted(row['backups'], 'option')} outside the starting group"
        if row["ages"]:
            body += " · Starter ages " + ", ".join(map(str, sorted(row["ages"])))
        if row["compared"] and row["ages"]:
            midpoint, count = row["compared"]
            body += f" · League starter median {midpoint:g} across {count} at this position"
        lines.append(f"<li><strong>{escape(pos)}</strong> · {escape(body)}</li>")
    caveat = ("Roster eligibility here is separate from current game availability. A versatile player may appear in more "
              "than one row. The replacement exercise assigns each player once. Ages describe the position group as of August 31.")
    if not model["complete"]:
        caveat += " Some roster roles or eligibility are missing."
    return ('<details class="fp-detail"><summary>Position-by-position outlook</summary>'
            f'<p>{escape(caveat)}</p><ul>{"".join(lines)}</ul></details>')


def scenario_changes(before, after):
    """Compare saved summaries only when both describe the same season."""
    if not before or not after or before["year"] != after["year"]:
        return ""
    rows = []
    if before["complete"] and after["complete"]:
        if before["covered"] != after["covered"]:
            rows.append(f"Eligible starting slots covered · {before['covered']} → {after['covered']} of {after['slots']}.")
        for key in ("one", "two"):
            old, new = before[key], after[key]
            if old and new and old["removed"] == new["removed"]:
                changed = len(old["open"]), len(new["open"])
                if changed[0] != changed[1]:
                    same = old["names"] == new["names"]
                    qualifier = "" if same else " The starters tested differ after the roster changes."
                    rows.append(f"Open slots under the {new['removed']}-starter exercise · {changed[0]} → {changed[1]}." + qualifier)
    for year, current in after["capital"].items():
        prior = before["capital"].get(year)
        if prior and prior["complete"] and current["complete"] and prior["firsts"] != current["firsts"]:
            rows.append(f"{year} first-round picks · {prior['firsts']} → {current['firsts']}.")
    if not rows:
        return ""
    return ('<section class="fp-card" aria-label="Future roster changes"><h3>Future roster changes</h3>'
            + "".join(f'<p>{escape(row)}</p>' for row in rows)
            + '<p>These comparisons use the recorded roster and draft inventory. Future scoring remains unknown.</p></section>')


def peer_outlook(model, horizon):
    if not model:
        return "Compatible roster and draft evidence is incomplete."
    row = model["capital"][str(model["year"] + horizon)]
    return _stress(model["one" if horizon == 1 else "two"]) + " " + escape(_draft(row))
