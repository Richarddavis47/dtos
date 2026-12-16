"""Manager-facing planning views. Links open existing tools. No mutations or search."""

from collections import Counter
from html import escape
from statistics import median
from src.ui.customer_experience import counted
from urllib.parse import quote, urlencode

from services import franchise_planning as planning, season_review
from services.outlook_structure import league_structures, window_guidance
from components.outlook_structure import horizons as outlook_horizons, peer_outlook, positions as outlook_positions
from services.planning_activity import acquisitions
from services.history import prepared_season_sections
from src.core.history_context.playoffs import playoff_facts

VIEWS = {
    "season": "Season Performance",
    "coaching": "Weekly Coaching Report",
    "window": "Competitive Window",
    "plan": "Offseason Plan",
    "draft": "Draft War Room",
    "value": "Franchise Value",
}
PATH = "/front-offices/planning"


def e(value):
    return escape(str(value))


def n(value, default="Not recorded"):
    return (
        default
        if value is None
        else f"{value:,.2f}"
        if type(value) is float
        else e(value)
    )


def link(url, text):
    return f'<a class="ds-action" href="{e(url)}">{e(text)}</a>'


def route(view, **options):
    return PATH + "?" + urlencode(dict(view=view, **options))


def navigation(active=None):
    return (
        '<nav class="fo-links" aria-label="Franchise planning">'
        + "".join(link(route(k), v) for k, v in VIEWS.items() if k != active)
        + link("/front-offices/scenarios", "Scenario Planner")
        + link("/market/opportunities?owner=mine", "Roster strategy")
        + link("/market/opportunities?scope=watch", "Watchlist")
        + "</nav>"
    )


def card(title, body):
    return f'<section class="fp-card"><h2>{e(title)}</h2>{body}</section>'


def details(title, body):
    return f"<details><summary>{e(title)}</summary>{body}</details>"


def grid(items):
    return '<div class="fp-grid">' + "".join(items) + "</div>"


def metric(title, text):
    return (
        f'<div class="fp-metric"><span>{e(title)}</span><strong>{text}</strong></div>'
    )


def team_name(ctx, rid):
    return (ctx["teams"].get(rid) or {}).get("team_name") or "Franchise name pending"


def positions(items):
    return ", ".join(map(e, items))


def player_link(pid, name):
    return link("/players/" + quote(str(pid), safe=""), name)


def record(team):
    if any(team.get(k) is None for k in ("wins", "losses", "ties")):
        return "Record not verified"
    return f"{team['wins']}–{team['losses']}–{team['ties']}"


def finish(ctx, rid):
    p = ctx["playoffs"]
    if p["kind"] == "bracket":
        return (
            "Playoff berth confirmed"
            if rid in p["qualifiers"]
            else "Outside the championship bracket"
        )
    if p["qualifiers"]:
        return (
            "Currently in playoff position"
            if rid in p["qualifiers"]
            else "Currently outside playoff positions"
        )
    return "Playoff qualification not confirmed"


def results(data, ctx):
    league = ctx["league"]
    sections = prepared_season_sections(
        data, str(league["league_id"]), int(league["season"])
    )
    bracket = next(
        (
            b["payload"]["bracket"]
            for b in sections.get("brackets", [])
            if b["payload"]["type"] == "winners"
        ),
        [],
    )
    rid = ctx["rid"]
    lines = [finish(ctx, rid)]
    for game in bracket:
        if rid in (game.get("t1"), game.get("t2")) and game.get("w") and game.get("l"):
            lines.append(
                f"Round {game['r']} · " + ("won" if game["w"] == rid else "lost")
            )
    champion = playoff_facts(bracket).get("champion_roster_id")
    lines.append(
        "Champion · " + team_name(ctx, int(champion))
        if champion
        else "Champion not confirmed"
    )
    return "<p>" + e(" · ".join(lines)) + "</p>"


def summary(team, rank, report):
    metrics = [
        metric("Sleeper record", e(record(team))),
        metric("Standing", f"#{rank}" if rank else "Order not verified"),
    ]
    for key, title in [
        ("points_for", "Points for"),
        ("points_against", "Points against"),
        ("max_points", "Sleeper Max PF"),
    ]:
        metrics.append(metric(title, n(team.get(key))))
    if report.get("high"):
        metrics += [
            metric("Weekly average", n(report["average"])),
            metric(
                "Weekly spread",
                n(report["deviation"])
                if len(report["weeks"]) > 1
                else "Needs two weeks",
            ),
        ]
        for key in ("high", "low"):
            row = report[key]
            metrics.append(
                metric(f"{key.title()} · Week {row['week']}", n(row["points"]))
            )
    body = grid(metrics)
    official = report.get("official", {})
    if official.get("gap"):
        body += "<p>" + e(official["gap"]) + "</p>"
    elif official:
        ratio = (
            f"{official['percent']:.2f}% of Sleeper Max PF"
            if official["percent"] is not None
            else "A percentage needs positive Max PF"
        )
        body += f"<p><b>{ratio}</b> · Max PF minus points for · {n(official['difference'])} points.</p>"
        if official.get("sample"):
            body += f"<p>{n(official['peer'])}% average across {official['sample']} other franchises with matching totals.</p>"
        if not official["checked"]:
            body += "<p>Based on the standings only. Weekly results do not cover the whole period.</p>"
        body += "<p>This season gap does not establish avoidable mistakes. Weekly alternatives require separate roster evidence.</p>"
    return body + details(
        "How to read these numbers",
        "<p>Wins, losses and ties follow league rules, including any median games. Weekly figures use recorded regular-season scores, including official adjustments. Spread is the population standard deviation in points. Lower means steadier. Sleeper supplies both totals. Its total does not identify which bench, taxi or injured reserve players counted. Score corrections can affect the gap.</p>",
    )


def peer_line(report):
    peer = report["peer_record"]
    if not peer["weeks"]:
        return "All-play needs at least one week with every franchise score."
    return f"All-play {peer['wins']}–{peer['losses']}–{peer['ties']} over {counted(len(peer['weeks']), 'week')} against every other team."


def efficiency(actual, maximum):
    return (
        f"{100 * actual / maximum:.1f}%"
        if maximum > 0 and actual >= 0
        else "Percentage needs a positive maximum and nonnegative score"
    )


def efficiency_panel(ctx, report):
    if report["automatic"]:
        return card(
            "Best ball",
            "<p>Scoring starters are selected automatically. Use the weekly scoring and all-play results to review roster strength. Bench points are not manual lineup decisions.</p>",
        )
    rows = report["opportunities"]
    body = f"<p>Lineup comparison · {len(rows)} of {counted(len(report['expected_weeks']), 'completed week')}.</p>"
    if not report["expected_weeks"]:
        body = "<p>Weekly comparisons need verified completed regular-season weeks.</p>"
    elif report["missing"]:
        body += "<p>Missing scores for weeks " + positions(report["missing"]) + ".</p>"
    if rows:
        total = sum(o["actual"] for o in rows)
        maximum = sum(o["maximum"] for o in rows)
        body += grid(
            [
                metric("Submitted", n(total)),
                metric("Legal maximum", n(maximum)),
                metric("Left on bench", n(maximum - total)),
                metric("Efficiency", efficiency(total, maximum)),
            ]
        )
        body += "<p>Hindsight only. The same league slots are filled with eligible players from that week using actual Sleeper results. Efficiency divides submitted points by this analytical maximum.</p>"
        for o in rows:
            description = f"Week {o['week']} · {o['gain']:.2f} left"
            content = f"<p>Submitted {n(o['actual'])} · Best {n(o['maximum'])} · {efficiency(o['actual'], o['maximum'])}</p>"
            if o["score"] is not None:
                content += f"<p>Against {e(team_name(ctx, o['opponent']))} · {n(o['score'])} · Original margin {o['actual'] - o['score']:+.2f}</p>"
            if o["flip"]:
                description += " · A win was possible"
            if o["additions"]:
                changes = [
                    f"{name} ({pos}, {slot.replace('SUPER_FLEX', 'Superflex')}, {value:.2f})"
                    for name, pos, slot, value in o["additions"]
                ]
                content += f"<p>Start {positions(changes)} together in place of {positions(o['removals'])}.</p>"
            if o["moves"]:
                content += (
                    "<p>Change these slots together</p><ul>"
                    + "".join(
                        f"<li>{e(slot.replace('SUPER_FLEX', 'Superflex'))} · {e(before)} → {e(after)}</li>"
                        for slot, before, after in o["moves"]
                    )
                    + "</ul>"
                )
            if o["excluded"]:
                content += (
                    "<p>Kept out of the alternatives · "
                    + positions([f"{k} × {v}" for k, v in o["excluded"].items()])
                    + "</p>"
                )
            if o["forecast_gain"] is None:
                content += "<p>Pregame projections do not cover every option. No judgment about the decision at kickoff.</p>"
            else:
                content += f"<p>Before kickoff, the best projected alternative offered {n(o['forecast_gain'])} more points at most. A projection is uncertain.</p>"
                if o["forecast_additions"]:
                    content += (
                        "<p>Projected alternatives · "
                        + positions(
                            [
                                f"{name} ({slot.replace('SUPER_FLEX', 'Superflex')})"
                                for slot, name in o["forecast_additions"]
                            ]
                        )
                        + ". These estimates were recorded before kickoff.</p>"
                    )
            body += details(description, content)
    for reason, weeks in report["gaps_by_reason"].items():
        body += f"<p>Weeks {positions(weeks)} · {e(reason)}</p>"
    return card("Lineup efficiency & possible swings", body)


def coaching(data, ctx, query):
    from components.decision_history import decision_link
    from src.ui.intelligence_presentation import lineup_slot_label

    rid = ctx["rid"]
    scores = season_review.season_performance(data, rid)
    playoffs = dict(scores.get("postseason", []))
    weeks = scores["expected_weeks"] + list(playoffs)
    if not weeks:
        return card("No completed regular-season report yet",
                    "<p>" + e(scores["reason"] or "Waiting for Sleeper to confirm a week.") + "</p>"
                    + link("/matchups", "Check current matchup"))
    selected = query.get("week", str(max(weeks)))
    week = next((w for w in weeks if str(w) == selected), None)
    options = "".join(f'<option value="{w}" {"selected" if w == week else ""}>{("Playoff " if w in playoffs else "")}Week {w}</option>'
                      for w in reversed(weeks))
    if week is None:
        options = '<option selected disabled value="">Choose a week</option>' + options
    choose = (f'<form class="fp-filter" method="get" action="{PATH}">'
              '<input type="hidden" name="view" value="coaching">'
              f'<label>Completed week<select name="week" data-report-period autocomplete="off">{options}</select></label>'
              '<button class="ds-action" type="submit">Show report</button></form>')
    if week is None:
        return choose + card("Choose a completed week", "Select a completed regular-season week or a confirmed playoff matchup.")
    choose += decision_link("Review this lineup decision", league=data["league"]["league_id"],
                            roster=rid, kind="lineup", week=week)
    report = season_review.review(data, rid, only_week=week)
    row = next((r for r in report["weekly"] if r["week"] == week), None)
    if not row:
        score = next((r["points"] for r in scores["weeks"] if r["week"] == week), None)
        reason = next((g["reason"] for g in scores["gaps"] if g["week"] == week), "The lineup could not be matched to one franchise.")
        result = f"{score:.2f} official points. " if score is not None else ""
        return choose + card(f"Week {week}", f"<p>{result}{e(reason)}</p>" + link(route("season"), "View available season results"))
    against, actual = row["against"], row["points"]
    title = f"Week {week} · {actual:.2f} points"
    if against is not None:
        title += " · " + ("Win" if actual > against else "Loss" if actual < against else "Tie")
        title += f" vs {team_name(ctx, row['opponent'])} ({against:.2f})"
    body = ""
    if report.get("playoff_week"):
        title = f"Playoff Week {week} · {actual:.2f} points"
        if against is not None:
            title += f" vs {team_name(ctx, row['opponent'])} ({against:.2f})"
        body += "<p>Weekly score only. Check the bracket for the round result.</p>"
    if row["retained"]:
        body += "<p>Last saved Sleeper result. The latest update was incomplete.</p>"
    if row["adjusted"]:
        body += "<p>The official score includes a commissioner adjustment.</p>"
    if against is None:
        body += "<p>Opponent score unconfirmed.</p>"
    values = [metric("Scoring starters" if report["automatic"] else "Submitted starters",
                     n(row["submitted"], "Some starter scores are missing"))]
    if row["league_average"] is not None:
        values.append(metric("League average", n(row["league_average"])))
    body += grid(values)
    if report["automatic"]:
        body += "<p>Best ball selected your scoring lineup automatically. Review roster depth for next week.</p>"
    elif report["opportunities"]:
        o = report["opportunities"][0]
        body += f"<p><b>Hindsight only</b> · Best verified lineup {o['maximum']:.2f} · {o['gain']:+.2f} points.</p>"
        if o["flip"]:
            body += "<p>This lineup would have scored more than the opponent’s recorded total. The official result stands.</p>"
        elif against is not None and actual < against == o["maximum"] and not row["adjusted"] and abs(actual - o["actual"]) <= 0.011:
            body += "<p>The alternative would have tied the weekly score. The official result stands.</p>"
        if o["moves"]:
            body += "<ul>" + "".join(f"<li>{e(lineup_slot_label(slot))} · {e(old)} → {e(new)}</li>"
                                      for slot,old,new in o["moves"]) + "</ul>"
        else:
            body += "<p>Your starters matched the best verified total.</p>"
        if o["forecast_gain"] is None:
            body += "<p>Pregame projections were incomplete. The result alone cannot tell us which choice looked better before kickoff.</p>"
        elif o["forecast_gain"] > 0:
            body += f"<p>Before kickoff, another lineup projected {o['forecast_gain']:.2f} points higher. That was an estimate.</p>"
            body += "".join(f"<p>{e(lineup_slot_label(slot))} · {e(name)}</p>" for slot,name in o["forecast_additions"])
        else:
            body += "<p>The saved pregame projections showed no better lineup.</p>"
        if o["excluded"]:
            body += details("Who was excluded", positions([f"{k} × {v}" for k,v in o["excluded"].items()]))
    else:
        body += "".join(f"<p>{e(reason)}</p>" for reason,missing in report["gaps_by_reason"].items() if week in missing)
        body += details("Why the bench comparison needs more",
                        "DTOS needs the eligible roster and reserve assignments from before kickoff. A later lineup cannot establish who was available then.")
    if row.get("partial"):
        gain, slot, old, new = row["partial"]
        body += (f"<p><b>Hindsight only</b> · {e(lineup_slot_label(slot))} · {e(season_review.label(data, new))} "
                 f"in place of {e(season_review.label(data, old))} adds {gain:.2f} starter points. "
                 "This one verified switch does not establish the maximum.</p>")
        if (against is not None and actual <= against and not row["adjusted"] and row["submitted"] is not None
                and abs(actual - row["submitted"]) <= 0.011 and round(actual + gain, 2) >= against):
            body += "<p>This would have " + ("tied" if round(actual + gain, 2) == against else "beaten") + " the other weekly score.</p>"
    listed = row.get("listed")
    if listed:
        def lines(group):
            return "<ul>" + "".join(
                "<li>Empty slot</li>" if pid is None else
                f"<li>{e(season_review.label(data, pid))} · {n(points, 'Score missing')}"
                + (" · conflicting rosters" if pid in listed["conflicts"] else "") + "</li>"
                for pid, points in group) + "</ul>"
        bench = listed["reserves"]
        body += details(f"Weekly players · {len(bench)} outside the starting lineup",
                        "<b>Scoring lineup</b>" + lines(listed["starters"])
                        + "<p>Other players listed by Sleeper can include reserves or taxi players. A score alone cannot establish a legal swap.</p>"
                        + lines(bench))
    peers = []
    for slot,(score,avg,count) in row["by_slot"].items():
        gap = f" · {score-avg:+.2f} vs the average of {count} other " + ("team" if count==1 else "teams") if avg is not None else ""
        peers.append(f"<li>{e(lineup_slot_label(slot))} · {score:.2f}{gap}</li>")
    if peers:
        body += details("Starting points by slot", "<ul>" + "".join(peers) + "</ul>")
    trend = slot_priority(report)
    if trend:
        body += details("Patterns across the season so far", trend)
    if peers and not report["automatic"]:
        paired = [(points - avg, slot) for slot,(points,avg,count) in row["by_slot"].items() if avg is not None]
        if paired and min(paired)[0] < 0:
            gap, slot = min(paired)
            body += (f"<p>Before the next game, check your {e(lineup_slot_label(slot))} options. "
                     f"That slot finished {abs(gap):.2f} points below the other teams compared this week. "
                     "One week alone cannot establish a roster weakness.</p>")
    body += link("/teams/" + str(rid), "Review roster depth" if report["automatic"] else "Check upcoming byes and availability")
    return choose + card(title, body)


def season(data, ctx, query):
    rid = ctx["rid"]
    years = season_review.archives(data)
    year = int(ctx["league"]["season"])
    links = (
        "".join(
            link(route("season", season=y, league=ctx["league"]["league_id"]), y)
            for y in [year, *years]
        )
        if years
        else ""
    )
    if query.get("season", str(year)) != str(year):
        if query["season"] not in map(str, years):
            return card(
                "Check the selected season",
                "<p>No matching franchise history is prepared for this league.</p>"
                + link(route("season"), "Current season"),
            )
        season = int(query["season"])
        old = season_review.archived_review(data, rid, season)
        team = old["team"]
        return links + card(
            f"{season} · {team.get('team_name') or 'Franchise history'}",
            summary(team, team.get("rank"), old)
            + f"<p>{counted(len(old['weeks']), 'regular-season score')}. This franchise may have changed managers. Bench eligibility verified for {counted(len(old['alternatives']), 'week')}. Other weeks need a matching roster saved before kickoff.</p>"
            + "".join(f"<p>Week {a['week']} · {n(a['actual'])} submitted · {n(a['maximum'])} possible in hindsight</p>" for a in old["alternatives"])
            + (
                f"<p>Playoff finish · {e(team['postseason_finish'])}</p>"
                if team.get("postseason_finish")
                else ""
            )
            + "".join(
                f"<p>{e(slot.replace('SUPER_FLEX', 'Superflex'))} · {n(avg)} per week over {counted(count, 'week')}.</p>"
                for slot, (avg, count) in old["slots"].items()
            )
            + link(f"/history/{season}", "See season results")
            + link("/history/team/" + quote(f"{ctx['league']['league_id']}:franchise:{rid}", safe="") + f"?season={season}", "Review roster moves that season"),
        )
    report = season_review.review(data, rid)
    report["official"] = season_review.season_totals(ctx, rid)
    points = summary(ctx["team"], ctx["ranks"].get(rid), report)
    listed = [r for r in report["weekly"] if r.get("listed") and not r["listed"]["conflicts"]]
    partial = [r for r in listed if r.get("partial")]
    if listed:
        points += f"<p>Weekly player lists · {len(listed)} of {counted(len(report['expected_weeks']), 'week')}. "
        if partial:
            points += f"Verified individual switches without a full maximum · {len(partial)}. "
        points += "Open a week to review each player’s points.</p>"
    if (report["opportunities"] and len(report["opportunities"]) == len(report["expected_weeks"])
            and report["official"].get("checked")):
        total = sum(o["maximum"] for o in report["opportunities"])
        points += (f"<p>Verified weekly maximums total {total:.2f} · {total-report['official']['maximum']:+.2f} vs Sleeper Max PF. "
                   "Reserve rules and scoring adjustments may differ. This gap cannot establish a coaching mistake.</p>")
    scoring = ctx["scoring"].get(rid)
    points += f"<p>{len(report['weeks'])} of {counted(len(report['expected_weeks']), 'regular-season week')} · {peer_line(report)}</p>"
    points += (
        f"<p>Scoring rank #{scoring} of {len(ctx['teams'])} by weekly average.</p>"
        if scoring
        else "<p>Scoring rank needs matching coverage for the league.</p>"
    )
    if report.get("observed_at"):
        points += f"<p>Results checked {e(str(report['observed_at'])[:10])}</p>"
    if report["reason"]:
        points += f"<p>{e(report['reason'])} {positions(report['missing'])}</p>"
    if report["retained"]:
        points += "<p>Includes last saved results where updates were incomplete.</p>"
    points += results(data, ctx)
    if not report["expected_weeks"] and not report["weeks"]:
        points = points.replace(
            "0 of 0 regular-season weeks", "No verified regular-season sample"
        )
    lessons = []
    flips = [o for o in report["opportunities"] if o["flip"]]
    if flips:
        lessons.append(
            f"Week {flips[0]['week']} had a possible {flips[0]['gain']:.2f}-point swing. Compare the pregame evidence before changing how you set starters."
        )
    games = ""
    for line in report["weekly"]:
        against = line["against"]
        opponent = (
            team_name(ctx, line["opponent"])
            if line["opponent"]
            else "Opponent not confirmed"
        )
        title = f"Week {line['week']} · {line['points']:.2f}"
        if against is not None:
            title += f"–{against:.2f} · " + (
                "Win"
                if line["points"] > against
                else "Loss"
                if line["points"] < against
                else "Tie"
            )
        label = "Scoring starters" if report["automatic"] else "Submitted starters"
        desc = f"<p>{e(opponent)} · {label} · {n(line['submitted'], 'individual results incomplete')}.</p>"
        if line["adjusted"]:
            desc += "<p>The official result includes a commissioner adjustment.</p>"
        games += details(title, desc)
    if games:
        points += link(route("coaching"), "Review your latest completed week")
        points += details("Weekly scores and starters", games)
    groups = ""
    for kind, title in [
        ("slots", "Starting slots"),
        ("positions", "Football positions"),
    ]:
        block = ""
        for pos, row in sorted(
            report[kind].items(), key=lambda x: x[1]["matched"] - (x[1]["peer"] or 0)
        ):
            lead = row["leader"]
            content = f"<p>{n(row['points'])} points over {counted(row['weeks'], 'week')}. Weekly spread · {n(row['deviation'], 'needs two weeks')}.</p>"
            if row["compared"]:
                content += f"<p>{n(row['matched'])} vs {n(row['peer'])} across {counted(row['compared'], 'comparable week')}. Ahead in {row['above']}, behind in {row['below']}. Other teams per week · {positions(row['sizes'])}.</p>"
            else:
                content += "<p>No other team has matching scores for these slots.</p>"
            share = f" ({row['share']:.0f}%)" if row["share"] is not None else ""
            content += f"<p>Leading contributor · {e(season_review.label(data, lead[1]))}, {n(lead[0])} points{share}.</p>"
            block += details(
                f"{pos.replace('SUPER_FLEX', 'Superflex')} · {row['average']:.2f} per week",
                content,
            )
            if (
                kind == "slots"
                and row["compared"] >= 3
                and row["below"] * 2 > row["compared"]
                and row["matched"] < row["peer"]
                and len(lessons) < 2
            ):
                lessons.append(
                    f"{pos.replace('SUPER_FLEX', 'Superflex')} trailed the other teams’ average by {row['peer'] - row['matched']:.2f} total points across {counted(row['compared'], 'week')}. Check absences and backups before spending a pick."
                )
        if block:
            groups += f"<h4>{title}</h4>" + block
    if groups:
        groups += "<p>Slots follow the season’s starting order. A player counts once in each view. Do not add the two views together. Comparisons average only teams with scores for that group in the same week.</p>"
        if not report["positions"]:
            groups += "<p>Individual football positions were not saved with every starter.</p>"
    if report["league_average"] is not None:
        gap = report["average"] - report["league_average"]
        lessons.append(
            f"{gap:+.2f} points per week versus the league average. "
            + (
                "Check whether your depth can protect that scoring edge."
                if gap > 0
                else "Review starter needs before adding more bench players."
            )
        )
    if report["missing"]:
        lessons.append(
            f"Week {report['missing'][0]} is missing. Check season history before relying on the average."
        )
    insights = (
        card(
            "What to take forward",
            "".join("<p>" + e(line) + "</p>" for line in lessons[:3])
            + link(route("plan"), "Open your plan"),
        )
        if lessons
        else ""
    )
    moves = acquisitions(data, rid, report)
    from components.manager_seasons import acquisition_lines
    from services.manager_seasons import outcomes
    actions = acquisition_lines(outcomes(data, rid, moves), report["automatic"])
    for move in moves or []:
        lines = ""
        for p in move["players"]:
            text = (
                f"{p['points']:.2f} points in {counted(p['weeks'], 'recorded roster week')} · {p['starter_points']:.2f} in {counted(p['starts'], 'start')}"
                if p["weeks"]
                else "No confirmed scoring weeks after this move"
            )
            if p["tracked"] < p["weeks"]:
                text = f"{p['points']:.2f} points in {counted(p['weeks'], 'recorded week')}. Starter records cover {p['tracked']} of those weeks."
            if p["exit"]:
                text += f" · {p['exit_reason']} in Week {p['exit']}"
            lines += f"<p>{e(p['name'])} · {text}</p>"
        if move["received"]:
            lines = "<p>Received · " + e(move["received"]) + "</p>" + lines
        if move["tid"]:
            lines += link(
                "/trades/history/" + quote(move["tid"], safe=""),
                "Trade-time prices and later moves",
            )
        title = move["players"][0]["name"] if move["players"] else "Draft capital"
        actions += details(
            f"{move['kind'].replace('_', ' ').title()} · {(move['date'] or 'Date not recorded')[:10] if move['date'] else 'Date not recorded'} · {title}",
            f"<p>Cost · {e(move['cost'])}</p>" + lines,
        )
    actions = actions or (
        "This season exceeds the quick review limit."
        if moves is None
        else "No player acquisitions confirmed in the prepared periods."
    )
    for kind in ("waiver", "rookie", "trade"):
        measured = [
            p
            for move in moves or []
            if move["kind"] == kind
            for p in move["players"]
            if p["tracked"] == p["weeks"] and p["starts"]
        ]
        if measured:
            top = max(measured, key=lambda p: p["starter_points"])
            actions = (
                f"<p>Most recorded starter points from a {kind} addition · {e(top['name'])}, {n(top['starter_points'])} in {counted(top['starts'], 'start')}. Samples can differ.</p>"
                + actions
            )
    actions += link(
        "/history/team/"
        + quote(f"{ctx['league']['league_id']}:franchise:{rid}", safe=""),
        "Trade packages & later moves",
    )
    return (
        links
        + card(f"{year} · Season results", points)
        + insights
        + efficiency_panel(ctx, report)
        + card(
            "Position production",
            groups
            or "<p>The starting slots and individual starter scores could not be matched for this season.</p>",
        )
        + card(
            "Acquisitions",
            "<p>Up to 60 recorded additions. Counts include scored weeks on this roster after arrival and before departure. A result does not grade the decision or the manager.</p>"
            + actions,
        )
    )


def window_title(assessment):
    value = assessment["window"].classification.value
    return {
        "Unavailable": assessment.get("present")
        or (
            f"{assessment['points']:.2f} projected points this week"
            if assessment.get("points") is not None
            else "Waiting for comparable scores"
        ),
        "Re-tooling": "Reload candidate",
    }.get(value, value)


def direction(ctx, own):
    title = window_title(own)
    goal = ctx["goal"]
    note = "Your goal · " + e(goal.title()) if goal else "No strategy selected"
    if goal == "WIN NOW" and title in (
        "Reload candidate",
        "Rebuilding",
        "Full Rebuild",
    ):
        note += " · Improving now is still your choice. Check the cost of losing future picks before committing."
    elif goal == "REBUILD" and title in (
        "Contender",
        "Elite Contender",
        "Playoff Team",
    ):
        note += " · Your current lineup may compete. Compare the effect on starters before moving a core player."
    return f"<p>{note}. Your settings stay unchanged.</p>"


def window(data, ctx, own, picks, portfolio, query):
    rid = ctx["rid"]
    body = direction(ctx, own)
    if own["window"].classification.value == "Unavailable":
        body += "<p>The full roster outlook still needs more evidence. Judge this season separately from next year.</p>"
    if own["points"] is not None:
        body += f"<p>Week {e(own['week'])} · {n(own['points'])} projected points from the best starting lineup under league rules. Projections can change.</p>"
    body += f"<p>{finish(ctx, rid)} · {peer_line(ctx['results'][rid])}</p>"
    comparable = [
        r["points"]
        for i, r in ctx["assessment"].items()
        if i != rid and r["points"] is not None and r["week"] == own["week"]
    ]
    if own["points"] is not None and comparable:
        body += f"<p>{own['points'] - sum(comparable) / len(comparable):+.2f} points versus the average of {len(comparable)} other projected lineups for that week.</p>"
    concentration = ctx["starting_concentration"]
    if concentration["share"] is not None:
        body += (f"<p>Top three contributors · {concentration['share']:.1f}% of recorded starter points "
                 f"over {counted(concentration['weeks'], 'covered week')}. That measures contribution, not replacement cost.</p>")
    if own["needs"]:
        body += f"<p>Starter upgrades to check · {positions(own['needs'])}. A different starter could improve the projection.</p>"
    if own["depth"]:
        body += f"<p>Check backup coverage at {positions(own['depth'])} before trading depth.</p>"
    body += slot_priority(ctx)
    body += link(route("plan"), "Choose a priority")
    factors = own["window"]
    body += details(
        "What drives the assessment",
        "<p>League-relative estimates out of 100, not odds. Saved strategy is separate.</p>"
        + "".join(
            "<p>"
            + e(
                r.replace("unavailable:", "missing ").replace(
                    " is league-relative ", " relative to this league · "
                )
            )
            + "</p>"
            for r in (*factors.reasons[:2], *factors.strengths, *factors.weaknesses)
        ),
    )
    season = int(ctx["league"]["season"])
    years = Counter(p["key"][0] for p in picks if p["owned"])
    notes = []
    if portfolio["mean_age"] is not None:
        notes.append(
            f"Average age {portfolio['mean_age']:.1f} across {len(own['ages'])} projected starters with known ages. Review succession at thin positions."
        )
    if portfolio["concentration"] is not None:
        notes.append(
            f"The three highest prices account for {portfolio['concentration']}% of the {portfolio['priced']} priced players on a roster of {portfolio['held']}. Check your alternatives if one misses time."
        )
    by_year = " · ".join(
        f"{year} × {count}"
        for year, count in sorted(years.items())
        if year <= season + 3
    )
    old_horizons = details(
        "Starter ages and priced player holdings",
        (
            "<p>" + e(" ".join(notes)) + "</p>"
            if notes
            else "<p>Starter ages and Market concentration lack enough coverage.</p>"
        )
        + (
            f"<p>{years[season + 1]} next-year picks identified in the prepared ledger.</p>"
            if any(p["key"][0] == season + 1 for p in picks)
            else "<p>Next-year ownership is not confirmed.</p>"
        ),
    )
    longer = details(
        "Recorded picks beyond this season",
        f"<p>{e(by_year or 'Future capital is not established')}</p><p>These are options to add players. Future picks, injuries and roster turnover make long-term starting points uncertain.</p>"
        + link(route("draft"), "Check draft flexibility"),
    )
    comparison = ""
    performances = [
        r["average"]
        for r in ctx["results"].values()
        if r.get("average") is not None and not r["missing"]
    ]
    if ctx["scoring"] and performances:
        from statistics import mean

        comparison += f"<p>Regular season · {n(ctx['results'][rid]['average'])} points per week vs {n(mean(performances))} league average and {n(max(performances))} for the leader.</p>"
    slots = ctx["league"].get("roster_positions") or []
    if "SUPER_FLEX" in slots or "SF" in slots:
        comparison += "<p>Superflex allows another quarterback. Check quarterback depth before giving up a starter.</p>"
    years_past = season_review.archives(data)
    if years_past:
        from services.history import season_archive_section

        prior = season_archive_section(
            str(ctx["league"]["league_id"]), years_past[0], "standings"
        )["standings"]
        old = next((t for t in prior if str(t["roster_id"]) == str(rid)), None)
        if old and old.get("rank"):
            rank = ctx["ranks"].get(rid)
            if (rank and len(prior) == len(ctx["teams"]) and type(old["rank"]) is int
                    and len([t for t in prior if str(t["roster_id"]) == str(rid)]) == 1):
                places = old["rank"] - rank
                movement = "up" if places > 0 else "down"
                comparison += (f"<p>Standings · #{old['rank']} last time and #{rank} now in a {len(prior)}-team league. "
                               + (f"Currently {movement} {abs(places)}." if places else "Same position so far.")
                               + " The current order can still change.</p>")
            comparison += f"<p>This franchise finished #{e(old['rank'])} in {years_past[0]}. Ownership and league rules may have changed.</p>"
    structures = league_structures(data, ctx["assessment"])
    model = structures.get(rid)
    active_horizon = {"next": 1, "later": 2}.get(query.get("horizon"), 0)
    lid = str(ctx["league"]["league_id"])
    comparison += '<nav class="fp-nav" aria-label="League outlook season">' + "".join(
        f'<span aria-current="page">{e(label)}</span>' if key == active_horizon else
        link(route("window", horizon=("current", "next", "later")[key], league=lid) + "#league-franchise-outlook", label)
        for key, label in enumerate(("Current season", str(season + 1), str(season + 2)))
    ) + '</nav><p>Franchises stay in official standings order. Later outlooks describe roster and draft flexibility.</p>'
    comparison += link(route("season", league=lid), "Compare recorded seasons")
    for i, row in sorted(
        ctx["assessment"].items(), key=lambda pair: ctx["ranks"].get(pair[0]) or 100
    ):
        report = ctx["results"][i]
        points = n(row["points"], "Lineup incomplete")
        evidence = f"<p>{e(record(ctx['teams'][i]))} · {finish(ctx, i)} · Weekly average {n(report['average'], 'no scores')} · {peer_line(report)}</p><p>Best projected points · {points}</p>"
        if row["needs"] or row["depth"]:
            evidence += (
                "<p>Starter needs · "
                + (positions(row["needs"]) or "None confirmed")
                + " · Backup needs · "
                + (positions(row["depth"]) or "None confirmed")
                + "</p>"
            )
        ratio = season_review.season_totals(ctx, i) if report["expected_weeks"] else {}
        if ratio.get("checked") and ratio.get("percent") is not None:
            evidence += (f"<p>{ratio['percent']:.2f}% of Sleeper Max PF across {counted(len(report['weeks']), 'week')}. "
                         "This comparison can include reserve scoring and does not measure coaching skill.</p>")
        title = f"{team_name(ctx, i)}" + (" · Your franchise" if i == rid else "")
        if not active_horizon:
            title += " · " + window_title(row)
        else:
            evidence = f"<p>{peer_outlook(structures.get(i), active_horizon)}</p>" + evidence
        comparison += details(title, evidence)
    current = dict(
        title=window_title(own),
        stage=ctx["league"].get("status"),
        observed=own["present"],
        weekly=(f"Week {own['week']} · {own['points']:.2f} projected points"
                + (" · Provisional" if own["state"] != "current" else "") if own["points"] is not None else None),
        guidance=window_guidance(own["window"].classification.value, model),
    )
    peer = ctx["results"][rid]["peer_record"]
    if (ctx["scoring"] and peer["weeks"] == ctx["results"][rid]["expected_weeks"]
            and peer["weeks"] and len(comparable) >= 2 and len(comparable) + 1 == len(ctx["teams"])
            and own["points"] is not None and all(r["state"] == "current" for r in ctx["assessment"].values())):
        baseline = median([own["points"], *comparable])
        if (peer["wins"] - peer["losses"]) * (own["points"] - baseline) < 0:
            current["divergence"] = ("Recorded all-play results run ahead of the assessed lineup for this week."
                                      if peer["wins"] > peer["losses"] else
                                      "The assessed lineup for this week is stronger against peers than the recorded all-play results.")
    return (
        outlook_horizons(model, current)
        + card("Competitive window evidence", body + outlook_positions(model) + old_horizons + longer)
        + '<div id="league-franchise-outlook">' + card("League comparison", comparison) + "</div>"
    )


def capital_cards(picks, needs, plan=False):
    owned = [p for p in picks if p["owned"]]
    if not picks:
        return card(
            "Draft capital",
            "<p>Pick ownership is not verified in the prepared league ledger.</p>",
        )
    summary = Counter((p["key"][0], p["key"][1]) for p in owned)
    body = (
        "<p>"
        + (
            " · ".join(
                f"{year} Round {r} × {count}" for (year, r), count in summary.items()
            )
            or "No owned picks identified"
        )
        + "</p>"
    )
    for p in picks:
        year, r, _ = p["key"]
        title = f"{year} Round {r} · {p['original']} · " + (
            "Yours" if p["owned"] else "Moved away"
        )
        line = f"<p>Held by {e(p['holder'])} · {e(p['tier'])}</p><p>Neutral Market · {n(p['value'], 'No compatible price')} · {e(p['basis'])}</p><p>{e(p['movement'])} A tier change alone does not change a generic round price.</p>"
        if p["owned"]:
            left = sum(1 for item in owned if item["key"][0] == year) - 1
            line += f"<p>Moving it would leave {left} other recorded picks in {year}. "
            line += (
                "Consider moving down to keep another path to a starter."
                if not left
                else "Compare the cost of moving up with keeping multiple selections."
            )
            if needs:
                line += (
                    " Compare "
                    + positions(needs[:2])
                    + " options with veterans at the same cost."
                )
            line += "</p>"
        body += details(title, line + link(p["path"], "Pick Details"))
    return card(
        "Draft capital",
        body
        if not plan
        else details("All picks and ownership", body)
        + link(route("draft"), "Open Draft War Room"),
    )


def phase(ctx, room):
    state = ctx["league"].get("status")
    if (
        state == "post_season"
        and ctx["playoffs"]["kind"] == "bracket"
        and ctx["rid"] not in ctx["playoffs"]["qualifiers"]
    ):
        return "Outside the playoffs · Plan for next season"
    if state == "post_season":
        return "Playoffs · Protect the next starting lineup"
    if state == "in_season":
        return "Regular season · Review the next lineup first"
    if room["status"] == "complete":
        return "After the draft · Recheck your depth"
    if room["status"] in ("drafting", "paused"):
        return "Draft underway · Check remaining positions"
    if room["status"] == "pre_draft":
        return "Before the draft · Compare picks with needs"
    return "Offseason planning"


def asset_row(row):
    body = (
        player_link(row["pid"], row["name"])
        + f" · {e(row['pos'])} · {e(row['owner'] or 'Owner pending')} · Neutral Market {n(row['value'], 'price missing')}"
    )
    if sample := row.get("production"):
        body += f"<p>{n(sample['total'])} actual points across {counted(sample['weeks'], 'scored roster week')}.</p>"
    if row.get("outproduced"):
        body += f"<p>Outscored the higher-priced {e(row['outproduced'])} at this position in total over the same weeks. Current price is separate from past results.</p>"
    if row.get("action"):
        title, path = row["action"]
        body += " " + link(path, title)
    return '<div class="fp-asset">' + body + "</div>"


def slot_priority(ctx):
    findings = []
    for pos, row in ctx["slots"].items():
        if row["compared"] < 3:
            continue
        delta = row["matched"] - row["peer"]
        if (
            row["below"] * 2 > row["compared"]
            and delta < 0
            or row["above"] * 2 > row["compared"]
            and delta > 0
        ):
            findings.append((delta / row["compared"], pos, row))
    result = ""
    for gap, pos, row in sorted(findings)[:2]:
        label = pos.replace("SUPER_FLEX", "Superflex")
        note = (
            "Review bye weeks and injuries before looking for a starter."
            if gap < 0
            else "Protect this advantage before spending on another starter."
        )
        result += f"<p>{e(label)} · {gap:+.2f} points per week versus other measured teams over {counted(row['compared'], 'week')}. {note}</p>"
    return result


def capital_plan(ctx):
    rows = ctx["rounds"]
    body = ""
    for year in sorted({y for y, r, c in rows})[:4]:
        group = [(r, c) for y, r, c in rows if y == year]
        count = sum(c for r, c in group)
        firsts = dict(group).get(1)
        message = (
            "Compare trading down with adding a veteran."
            if count < len(group)
            else "Compare the cost of moving up with keeping these selections."
        )
        if firsts == 0:
            message = "You have no first in this class. Consider adding one before spending later picks."
        elif firsts == 1:
            message = (
                "Moving the first would leave you without another first in this class."
            )
        body += f"<p>{year} · {count} {"pick" if count == 1 else "picks"} vs {len(group)} per team on average in verified rounds {positions(r for r, c in group)}. {message}</p>"
    return (
        body
        or "<p>A league comparison needs verified ownership for every pick in a round.</p>"
    )


def plan(ctx, own, picks, portfolio, room):
    needs = own["needs"]
    depth = own["depth"]
    surplus = own["surplus"]
    priorities = []
    if needs:
        priorities.append(
            f"Compare starters at {positions(needs)}. The projected lineup can improve there under your league rules."
        )
    if depth:
        priorities.append(
            f"Check backup options at {positions(depth)} before moving anyone. An absence could reduce scoring or leave a slot open."
        )
    if surplus:
        priorities.append(
            f"Price alternatives at {positions(surplus)} before spending there. Existing depth may help another team."
        )
    if not priorities:
        priorities.append(
            "No specific upgrade is confirmed. Review the starter and backup projections before committing future picks."
        )
    for p in dict.fromkeys(needs + depth):
        ages = [
            a["age"]
            for a in portfolio["assets"]
            if a["role"] == "Starter" and a["pos"] == p and type(a.get("age")) is int
        ]
        if ages:
            priorities.append(
                f"{e(p)} starters with recorded ages · {positions(ages)}. Check succession alongside depth. Age alone does not decide whom to trade."
            )
            break
    text = (
        direction(ctx, own)
        + f"<p>Week {n(own['week'], 'not confirmed')} · {e(window_title(own))}. Check temporary byes and injuries before treating a weekly gap as permanent.</p>"
    )
    firsts = [p for p in picks if p["owned"] and p["key"][1] == 1]
    if firsts and len(firsts) == 1:
        priorities.append(
            f"Keep the {firsts[0]['key'][0]} first in view. Spending it would leave no other first in the recorded portfolio."
        )
    elif picks and not firsts and (needs or depth):
        priorities.append(
            "No first-round pick appears among your recorded holdings. Consider asking for draft capital when discussing surplus depth."
        )
    later = (
        slot_priority(ctx)
        + "<ol>"
        + "".join(f"<li>{step}</li>" for step in priorities)
        + "</ol>"
    )
    for role, action in [
        ("Starter", "Price the cost of replacing"),
        ("Monitor", "Compare the cost of adding"),
        ("Consider moving", "Compare returns for"),
    ]:
        asset = next(
            (
                a
                for a in portfolio["assets"]
                if a["role"] == role and a["value"] is not None
            ),
            None,
        )
        if asset:
            later += f"<p>{action} {player_link(asset['pid'], asset['name'])} · {e(asset['pos'])} · {n(asset['value'])} Neutral Market points.</p>"
    long_term = capital_plan(ctx)
    if own["depth"]:
        long_term += (
            "<p>Before committing future picks, price a replacement at "
            + positions(own["depth"][:2])
            + " and check how an absence changes your starters.</p>"
        )
    if portfolio["concentration"] is not None:
        long_term += f"<p>Three players hold {portfolio['concentration']}% of the measured Market value. Check which backups could cover a starter before moving depth.</p>"
    if ctx["closed"]:
        text += "<p>" + e(ctx["closed"]) + " Use the Calculator to plan ahead.</p>"
    text += link(f"/teams/{ctx['rid']}#team-lineup", "Review the lineup")
    text += link(route("window", league=ctx["league"].get("league_id")), "See your three-season outlook")
    choices = ""
    for role, title, note in [
        (
            "Starter",
            "Build around your starters",
            "Highest-priced projected starters first. Check the cost of replacing their points.",
        ),
        (
            "Consider moving",
            "Explore a return",
            "Potential spare depth outside the best lineup. Recheck the loss before moving a player.",
        ),
        (
            "Monitor",
            "Players to monitor",
            "Other teams have depth where you may need help. No deal has been evaluated.",
        ),
        (
            "Depth",
            "Other roster options",
            "A reserve can still protect a starting slot.",
        ),
    ]:
        rows = [r for r in portfolio["assets"] if r["role"] == role]
        if rows:
            choices += details(
                title, f"<p>{note}</p>" + "".join(asset_row(r) for r in rows[:8])
            )
    options = card(
        "Player decisions", choices + link("/market", "Review Market prices")
    )
    rid = ctx["rid"]
    trade = (
        f"<p>{e(ctx['closed'])} Plan hypothetical moves only.</p>"
        if ctx["closed"]
        else "<p>Review the goal and trade window before generating offers.</p>"
        + link(f"/trades/recommended?front_office={rid}", "Recommended Trades")
    )
    trade += link(f"/trades/calculator?front_office={rid}", "Open Calculator") + link(
        "/front-offices#potential-partners", "Explore partners"
    )
    return (
        card(phase(ctx, room), text)
        + card("After the season", later)
        + grid(
            [
                card(
                    "Before the rookie draft",
                    (
                        "<p>Compare prospects at "
                        + positions(list(dict.fromkeys(needs + depth)))
                        + " with veteran options.</p>"
                        if needs or depth
                        else "<p>Compare the picks you still hold with the cost of a proven starter.</p>"
                    )
                    + link(route("draft"), "Open Draft War Room"),
                ),
                card("Longer-term flexibility", long_term),
            ]
        )
        + grid([options, card("Test a package", trade)])
        + capital_cards(picks, needs + depth, True)
    )


def draft(ctx, own, picks, portfolio, room, query, data):
    needs = list(dict.fromkeys(own["needs"] + own["depth"]))
    status = room["status"]
    progress = {
        "pre_draft": "Before the draft",
        "drafting": "Draft in progress",
        "paused": "Draft paused",
        "complete": "Draft complete",
    }.get(status, "Draft date and class pending")
    body = (
        f"<p>{e(room['season'] if status else room['class_year'])} · {e(progress)}</p>"
    )
    body += (
        "<p>Positions to review · " + positions(needs) + "</p>"
        if needs
        else "<p>No priority position confirmed by the current lineup.</p>"
    )
    if status in ("drafting", "paused", "complete"):
        lines = "".join(
            f"<p>#{r['pick_no']} · {e(season_review.label(data, r['player_id']))} · {e(team_name(ctx, r.get('roster_id')))}</p>"
            for r in room["picks"]
        )
        body += details(
            f"{len(room['picks'])} recorded selection{'s' if len(room['picks']) != 1 else ''}",
            lines or "<p>No selection confirmed.</p>",
        )
        if not room["progress"]:
            body += "<p>The selection list is incomplete. Check remaining players and picks in Sleeper.</p>"
        body += "<p>Recheck the needs above after roster updates. Selections reflect the last league update. Check Sleeper for the latest pick.</p>"
    owned = [p for p in picks if p["owned"] and str(p["key"][0]) == room["class_year"]]
    if owned:
        rounds = Counter(p["key"][1] for p in owned)
        body += (
            f"<p>Your picks for {e(room['class_year'])} · "
            + positions([f"Round {r}" + (f" × {count}" if count > 1 else "") for r, count in sorted(rounds.items())])
            + "</p>"
        )
    compare = [row for row in portfolio["assets"] if row["role"] == "Monitor"][:3]
    if compare:
        body += details(
            "Compare with a rostered option", "".join(asset_row(r) for r in compare)
        )
    body += slot_priority(ctx) + capital_plan(ctx)
    board = room["rookies"]
    content = ""
    if room["reason"]:
        content = (
            "<p>"
            + e(room["reason"])
            + " Verified names and positions will appear after a regular update. Prices and personal ranks appear separately when known.</p>"
        )
    if board:
        if status not in ("drafting", "paused", "pre_draft"):
            content += "<p>Class preparation only. A new league draft and player availability have not been confirmed.</p>"
        if (
            status in ("drafting", "paused")
            and room["progress"]
            and board[0]["value"] is not None
        ):
            content += f"<p>Highest price among unselected players on this board · {e(board[0]['name'])}, {n(board[0]['value'])} Neutral Market points. Check eligibility and ownership in Sleeper.</p>"
        pos = query.get("position", "")
        sort = query.get("sort", "market")
        content += "<p>Neutral ranks compare priced rookies on this board. Personal ranks use your full saved order. Recorded selections are removed. A remaining name does not guarantee availability at your pick.</p>"
        content += f'<form method="get" action="{PATH}"><input type="hidden" name="view" value="draft"><input type="hidden" name="league" value="{e(ctx["league"]["league_id"])}">'
        for field, caption, options, value in [
            (
                "position",
                "Position",
                [("", "All")] + [(p, p) for p in sorted({r["pos"] for r in board})],
                pos,
            ),
            (
                "sort",
                "Sort",
                [
                    ("market", "Neutral Market"),
                    ("personal", "Personal rank"),
                    ("name", "Name"),
                ],
                sort,
            ),
        ]:
            content += (
                f'<label>{caption}<select name="{field}">'
                + "".join(
                    f'<option value="{e(k)}"'
                    + (" selected" if k == value else "")
                    + ">"
                    + e(v)
                    + "</option>"
                    for k, v in options
                )
                + "</select></label>"
            )
        content += '<button type="submit" class="ds-action">Apply</button></form>'
        rows = [r for r in board if not pos or pos == r["pos"]]
        if sort == "personal":
            rows.sort(key=lambda r: r["personal"] or 10001)
        elif sort == "name":
            rows.sort(key=lambda r: r["name"].casefold())
        raw = query.get("offset", "0")
        offset = (
            int(raw)
            if raw.isascii()
            and raw.isdigit()
            and len(raw) <= 3
            and int(raw) < len(rows)
            else 0
        )
        content += f"<p>{len(rows)} matching rookies · Class list checked {e(room['observed'][:10])}</p>"
        for row in rows[offset : offset + 16]:
            line = (
                (
                    player_link(row["pid"], row["name"])
                    if row["detail"]
                    else e(row["name"])
                )
                + " · "
                + e(row["pos"])
                + " · "
                + e(row["team"] or "Team pending")
            )
            if row["pos"] in needs:
                line += " · Matches a need"
            line += f"<p>Neutral Market {n(row['value'], 'price missing')}"
            if row["neutral"]:
                line += (
                    f" · Class #{row['neutral']} · {e(row['pos'])} #{row['pos_rank']}"
                )
            line += f" · Personal {('#' + str(row['personal'])) if row['personal'] else 'not ranked'}</p>"
            content += '<div class="fp-asset">' + line + "</div>"
        for next_offset, title in [(offset - 16, "Previous"), (offset + 16, "Next")]:
            if 0 <= next_offset < len(rows):
                content += link(
                    route(
                        "draft",
                        position=pos,
                        sort=sort,
                        offset=next_offset,
                        league=ctx["league"]["league_id"],
                    ),
                    title,
                )
    return (
        card("Pick preparation", body)
        + card("Rookie board · " + room["class_year"], content)
        + capital_cards(picks, needs)
    )


def partner_history(view, rid):
    report = view.get("observed") or {}
    history = (report.get("teams") or {}).get(str(rid)) or {}
    row = history.get("franchise") or {}
    recent = (view.get("patterns") or {}).get(rid) or {}
    from src.core.gm_behavioral_intelligence.diagnostics import tendencies
    track = tendencies(history)
    parts = [track] if track else []
    if observed := (view.get("manager_trade_tendencies") or {}).get(str(rid)):
        parts.insert(0, "Current manager’s recorded trades. " + observed)
    if recent:
        dates = recent["dates"]
        period = (
            f" · {min(dates)} to {max(dates)} ({len(dates)} dated)"
            if dates
            else " · completion dates missing"
        )
        parts.append(f"This season · {counted(recent['count'], 'recorded trade')}{period}.")
        if recent["recent"] is not None:
            parts.append(f"{recent['recent']} in the last four completed weeks.")
        if recent["median"] is not None:
            parts.append(
                f"Median package size across {counted(recent['complete'], 'complete deal')} · {recent['median']:g} players and picks sent plus received."
            )
        if recent["firsts"]:
            parts.append(
                f"Firsts observed · {recent['firsts']['in']} in, {recent['firsts']['out']} out. Incomplete packages may omit picks."
            )
        if recent["sample"]:
            parts.append(
                f"Latest {counted(recent['sample'], 'dated complete deal')} · {counted(recent['recent_firsts'], 'first-round pick')} acquired."
            )
        for key, verb in [("in", "Received"), ("out", "Sent")]:
            values = recent["directions"][key]
            if values:
                parts.append(
                    verb
                    + " this season · "
                    + ", ".join(f"{k} × {v}" for k, v in values.most_common(6))
                    + ". Player positions use current Sleeper records."
                )
        names = {str(t.roster_id): t.team_name for t in view.get("reports", [])}
        for other, count in recent["partners"].most_common(2):
            if count > 1 and names.get(other):
                parts.append(f"{count} trades included {names[other]} this season.")
        if recent["ages"]:
            parts.append(
                "Known ages at acquisition · "
                + ", ".join(f"{v} {k}" for k, v in recent["ages"].items())
                + "."
            )
    if row.get("trades"):
        parts.append(f"Across prepared history · {row['trades']} franchise trades.")
        for field, title in [
            ("acquired_positions", "Positions acquired in deals"),
            ("moved_positions", "Positions sent in deals"),
            ("counterparties", "Other franchises"),
        ]:
            values = Counter(row.get(field) or {})
            names = {str(t.roster_id): t.team_name for t in view["reports"]}
            if values:
                parts.append(
                    title
                    + " · "
                    + ", ".join(
                        f"{names.get(k, 'Former team') if field == 'counterparties' else k} × {v}"
                        for k, v in values.most_common(4)
                    )
                )
        for key, title in [("incoming", "acquired"), ("outgoing", "sent")]:
            if (row.get(key) or {}).get("pick"):
                parts.append(f"Exact picks {title} · {row[key]['pick']}")
        if history.get("manager", {}).get("trades"):
            parts.append(
                f"{history['manager']['trades']} deals match the manager through season ownership evidence."
            )
    if (
        row.get("trades")
        and report.get("first_supported_completion")
        and report.get("latest_supported_completion")
    ):
        parts.append(
            f"League history with dates · {report['first_supported_completion'][:10]} to {report['latest_supported_completion'][:10]}."
        )
    if not parts:
        parts.append(
            "No confirmed sample of completed trades here. This does not establish that the manager avoids trades."
        )
    parts.append(
        "Coverage may be partial. Franchise history can span different managers. Past deals do not establish current intentions or willingness."
    )
    return details(
        "Trade history & tendencies", "".join(f"<p>{e(line)}</p>" for line in parts)
    )


def render(data, rid, goal, personal, query):
    from components.decision_history import decision_link

    key = query.get("view", "plan")
    ctx = planning.league_context(data, rid)
    ctx["goal"] = goal
    if key == "coaching":
        body = coaching(data, ctx, query)
    elif key == "season":
        body = season(data, ctx, query)
    else:
        own = planning.current_strength(data, ctx)
        picks = planning.capital(data, rid)
        portfolio = planning.portfolio(data, ctx, personal)
        if key == "window":
            body = window(data, ctx, own, picks, portfolio, query)
        else:
            room = planning.draft_room(data, personal)
            body = (
                draft(ctx, own, picks, portfolio, room, query, data)
                if key == "draft"
                else plan(ctx, own, picks, portfolio, room)
            )
    history = ""
    if key in {"season", "draft"}:
        history = decision_link("Review draft decisions" if key == "draft" else "Decision History",
                                league=ctx["league"].get("league_id"), roster=rid,
                                seasons=query.get("season"), kind="draft selection" if key == "draft" else "")
    return (
        '<link rel="stylesheet" href="/static/css/franchise-planning.css"><div class="fp" data-franchise-planning>'
        + f'<p class="fp-caption">{e(team_name(ctx, rid))} · {e(ctx["league"].get("name") or "Selected league")}</p>'
        + history + body
        + navigation(key)
        + "</div>"
    )
