"""Small season summaries shared by franchise history, season review and manager profiles."""
from src.ui import customer_experience as cx

from html import escape
from src.ui.customer_experience import counted
from urllib.parse import quote

from services.manager_seasons import owner_scope, season_sample, predecessor_sample


def acquisition_lines(groups, automatic=False):
    labels = {
        "trade": "Trades",
        "rookie": "Rookie draft",
        "waiver": "Waivers",
        "free_agent": "Free agents",
    }
    rows = []
    for key, group in groups.items():
        title = labels[key]
        count = group["deals"]
        text = f"<b>{title}</b> · {count} recorded " + (
            "move" if count == 1 else "moves"
        )
        if group["points"] is None:
            text += ". No complete player scoring period confirmed."
        else:
            text += (
                f" · {group['points']:.2f} points from "
                + counted(group['appearances'], "scoring appearance" if automatic else "start")
                + f". {group['entered']} of {counted(group['covered'], 'measured addition')} entered the lineup."
            )
            if group["covered"] != group["periods"]:
                text += f" Only {group['covered']} of {counted(group['periods'], 'player period')} could be measured."
            if group["leader"]:
                text += f" Most starting points · {escape(group['leader']['name'])} ({group['leader']['starter_points']:.2f})."
        rows.append("<p>" + text + "</p>")
    if rows:
        rows.append(
            "<p>Only recorded weeks after arrival and before departure count. Repeat additions count separately. "
            "These totals measure production received. They cannot establish profit or trade quality.</p>"
        )
    return "".join(rows)


def season_panel(data, rid, year=None, *, manager_id=None, sample=None):
    from src.core.fois.identity import canonical_league_identity, identity_from_team

    league = str((data.get("league") or {}).get("league_id") or "")
    teams = data.get("teams") or []
    matches = [t for t in teams if str(t.get("roster_id")) == str(rid)]
    if not league or len(matches) != 1 or not str(rid).isdigit():
        return ""
    identity = identity_from_team(canonical_league_identity(data["league"]), matches[0])
    if manager_id and (not identity.owner_id or identity.gm_id != manager_id):
        return ""
    sample = sample if sample is not None else (
        predecessor_sample(data, int(rid), year)
        if year
        else season_sample(data, int(rid))
    )
    if not sample:
        return ""
    tenure = sample.get("owner", owner_scope(teams, rid, identity.owner_id))
    note = {
        "different": "A different owner was recorded that season.",
        "matching": "Ownership records alone cannot identify who set each lineup.",
        "shared": "This franchise had co-managers. Individual decisions are unconfirmed.",
        "unknown": "This season’s manager could not be confirmed.",
    }[tenure]
    body = (
        f"<p>{note} These are franchise results.</p>"
        f"<p>{sample['mean']:.2f} points per week across {counted(sample['weeks'], 'regular-season score')}. "
        f"High · Week {sample['high'][0]} ({sample['high'][1]:.2f}). Low · Week {sample['low'][0]} ({sample['low'][1]:.2f}).</p>"
        f"<p>Weekly player lists · {counted(sample['listed'], 'week')}. "
    )
    body += (
        "Best ball selected the scoring lineup automatically."
        if sample["automatic"]
        else "A weekly list can include taxi or injured players. It cannot establish lineup mistakes."
    ) + "</p>"
    body += (
        acquisition_lines(sample["groups"], sample["automatic"])
        or "<p>There are no verified additions to measure in the available periods.</p>"
    )
    if sample["rookies"]:
        body += "<h4>Same rookie draft and round</h4><p>Player scoring over matching weeks, including points for later teams. These comparisons do not add to the franchise totals.</p>"
        for player in sample["rookies"]:
            body += (
                f"<p>{escape(player['name'])} · {escape(player['cost'])} · {player['points']:.2f} points over "
                f"{counted(player['weeks'], 'week')}. Median for {counted(player['peers'], 'other selection')} with those weeks · {player['median']:.2f}.</p>"
            )
    if not year and manager_id and tenure == "matching":
        recorded = [
            m for m in sample["moves"] or [] if m["actor"] == str(identity.owner_id)
        ]
        if recorded:
            from services.manager_seasons import outcomes

            body += (
                f"<h4>Recorded under this manager · {counted(len(recorded), 'move')}</h4>"
                "<p>Only trades this manager initiated, claims they made or selections credited to them are included. "
                "These are a subset of the franchise results.</p>"
                + acquisition_lines(outcomes(data, rid, recorded), sample["automatic"])
            )
    if sample["moves"]:
        body += "<h4>Recorded packages and costs</h4><ul>"
        for move in sample["moves"]:
            when = cx.eastern_day(move["date"]) if move["date"] else str(sample["season"])
            incoming = move["received"] or ", ".join(p["name"] for p in move["players"])
            body += f"<li>{escape(when)} · {escape(incoming)} · {escape(move['cost'])}"
            if move["tid"]:
                body += f' <a class="ds-action" href="/trades/history/{quote(move["tid"], safe="")}">Trade details</a>'
            body += "</li>"
        body += "</ul>"
    if manager_id:
        body += f'<a class="ds-action" href="/history/team/{quote(identity.franchise_id, safe="")}">Review franchise history</a>'
    elif year:
        body += f'<a class="ds-action" href="/history/{year}">Review the season</a>'
    return (
        f'<details class="cx-evidence"><summary>{escape(str(sample["season"]))} · Results from roster moves</summary>'
        + body
        + "</details>"
    )
