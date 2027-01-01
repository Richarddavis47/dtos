"""Compact manager findings. All grade arithmetic stays in the existing evaluator."""

from html import escape
from src.ui.lineup_review import forecast_result
from components.manager_findings import assets, lineup_record, packages, trade_record
from components.manager_seasons import acquisition_lines
from services.manager_report import comparison_key, recent_finish, timeline
from services.manager_coaching import coaching_actions
from src.core.fois.category_findings import (
    CATEGORY_LABELS as SECTIONS, category_extremes, category_key, category_label, graded_categories,
)
from src.ui.customer_experience import counted, readable_time
from src.core.fois.scoring import contributing_metrics


GROUPS = {
    "trading_asset_management": ("trade",),
    "drafting_talent_evaluation": ("rookie",),
    "waivers_transactions": ("waiver", "free_agent"),
}
GAPS = {
    "trading_asset_management": "A grade needs enough deals with values and context from the time of each trade.",
    "drafting_talent_evaluation": "A grade needs selection ratings or comparable values at the time of the draft.",
    "waivers_transactions": "A grade needs measured returns or spending efficiency. Claims alone only show activity.",
    "roster_construction": "A grade needs roster comparisons tied to this manager. Current holdings alone cannot establish past skill.",
    "results": "Complete seasons with verified management are needed to assess results.",
}


def report_extremes(score):
    # Provisional grades remain visible with their own coverage. A narrow
    # sample cannot establish the most important area for a manager to review.
    rated = graded_categories(score.category_scores)
    if not rated or any(not comparison_key(score, c.category_key) for c in rated):
        return (), ()
    return category_extremes(rated)


def highlights(score, retained):
    if retained:
        return "Earlier assessment only. This grade has not been checked again."
    rated = graded_categories(score.category_scores)
    if len(rated) < 2:
        return "There are too few graded areas to identify a strength or an area to review."
    if not category_extremes(rated)[0]:
        return "The graded areas are tied."
    high, low = report_extremes(score)
    if not high:
        return "The records are too uneven to identify a lasting strength or an area to review."
    return (
        f"<b>Highest grade</b> · {', '.join(map(category_label, high))}. "
        f"<b>Review first</b> · {', '.join(map(category_label, low))}."
    )


def action_html(action, *, label):
    link = (f'<a class="ds-action" href="{escape(action.href)}">{escape(action.label)}</a>'
            if action.href else "")
    return f"<p><b>{label}</b> · {escape(action.action)} {escape(action.reason)}</p>{link}"


def latest_lineup(data, current):
    sample = current.get("sample")
    if not sample:
        return (
            "No matching season",
            "<p>Completed weeks for this franchise are needed to review starting decisions.</p>",
        )
    title = f"Week {sample['last_week']}"
    detail = current["detail"]
    html = f"<p>{sample['mean']:.2f} team points per week across {counted(sample['weeks'], 'regular-season score')}.</p>"
    totals = current["totals"]
    if totals:
        html += f"<p>Season points · {totals['actual']:.2f}. Sleeper Max PF · {totals['maximum']:.2f}."
        if totals["percent"] is not None:
            html += f" Scored {totals['percent']:.2f}% of Max PF."
        html += " The gap does not measure avoidable mistakes.</p>"
    if sample["automatic"]:
        return (
            "Best ball",
            html
            + "<p>Scoring lineups are selected automatically. No manual lineup grade applies.</p>",
        )
    if detail.get("submitted") is not None:
        html += f"<p>{title} · Submitted starters scored {detail['submitted']:.2f}.</p>"
    opportunity = current["opportunity"]
    if opportunity:
        html += f"<p>Best legal lineup · {opportunity['maximum']:.2f} ({opportunity['gain']:+.2f}).</p>"
        if opportunity["maximum"] > 0 and detail.get("submitted") is not None:
            html += f"<p>Submitted starters earned {100 * detail['submitted'] / opportunity['maximum']:.2f}% of this verified maximum.</p>"
        if opportunity.get("flip"):
            html += "<p>That total would have beaten the opponent in this matchup.</p>"
        for slot, old, new in opportunity["moves"]:
            html += f"<p>{escape(slot.replace('SUPER_FLEX', 'Superflex'))} · {escape(new)} for {escape(old)}.</p>"
        if opportunity["forecast_gain"] is not None:
            html += f"<p>Separate pregame comparison · {opportunity['forecast_gain']:+.2f} projected points.</p>"
            html += forecast_result(opportunity)
    elif detail.get("partial"):
        from services.season_review import label

        gain, slot, old, new = detail["partial"]
        html += (
            f"<p>One verified switch at {escape(slot.replace('SUPER_FLEX', 'Superflex'))} · "
            f"{escape(label(data, new))} for {escape(label(data, old))} ({gain:+.2f}). The full maximum is unknown.</p>"
        )
    else:
        html += "<p>Bench eligibility or individual scores could not be confirmed for a full comparison.</p>"
    return (
        title,
        html
        + "<p>Actual alternatives use hindsight. The record cannot show who set the lineup or what they knew.</p>",
    )


def grade_details(score, category, peer):
    key = category_key(category)
    details = category.details or {}
    text = ""
    if category.normalized_score is None:
        text += f"<p>{GAPS[key]}</p>"
    else:
        text += f"<p>Grade · {category.normalized_score:g} out of 100. {category.completeness:.0f}% evidence coverage.</p>"
    if peer:
        text += f"<p>Median for {counted(peer['size'] - 1, 'other comparable manager')} · {peer['median']:.2f}.</p>"
    elif category.normalized_score is not None:
        text += (
            "<p>No other grade has a verified matching sample for this comparison.</p>"
        )
    if key == "results":
        seasons = timeline(score)
        if seasons and all(
            None not in (r.get("wins"), r.get("losses")) for r in seasons
        ):
            wins = sum(r["wins"] for r in seasons)
            decisions = wins + sum(r["losses"] for r in seasons)
            if decisions:
                text += f"<p>Won {wins} of {decisions} recorded decisions ({100 * wins / decisions:.1f}%). Excludes ties. League records may include median games.</p>"
        for row in reversed(seasons):
            record = (
                f"{row['wins']}–{row['losses']}"
                if None not in (row.get("wins"), row.get("losses"))
                else "Record incomplete"
            )
            text += f"<p>{row['season']} · {record}"
            if row.get("finish"):
                text += f" · Finished #{row['finish']}"
            if row.get("championship"):
                text += " · Champion"
            elif row.get("championship_game"):
                text += " · Championship game"
            elif row.get("final_four"):
                text += " · Final four"
            elif row.get("playoff"):
                text += " · Playoffs"
            text += "</p>"
        return (
            text
            + "<p>Finishes and playoff results reflect the whole franchise. They cannot isolate individual choices.</p>"
        )
    if details.get("activity"):
        n = details["activity"]
        text += f"<p>{counted(n, 'recorded decision')} in this assessment.</p>"
        for side, title in (("process", "At the time"), ("outcome", "Later results")):
            values = details.get(side) or {}
            if (
                values.get("supported_magnitudes")
                and values.get("mean_magnitude") is not None
            ):
                text += (
                    f"<p>{title} · {values['supported_magnitudes']} of {n} rated. "
                    f"Mean rating {values['mean_magnitude']:g} out of 100.</p>"
                )
        if key == "trading_asset_management":
            text += "<p>Later results do not change the original decision grade. A single deal can move a small sample sharply.</p>"
        faab = details.get("faab") or {}
        if faab.get("known"):
            text += f"<p>Waiver bids recorded · {faab['known']}. Zero bids · {faab['genuine_zero']}.</p>"
    if key == "trading_asset_management" and score.trade_partner_count:
        text += f"<p>{counted(score.trade_partner_count, 'recorded trade partner')}. See completed trades and patterns below.</p>"
    for metric in contributing_metrics(category.metric_scores):
        text += f"<p>{escape(metric.metric_name)} · {metric.normalized_score:g}/100"
        if key in GROUPS:
            text += f" across {counted(metric.sample_size, 'decision')}"
        text += " before conversion to a letter grade.</p>"
    return text


def card(data, score, comparisons, current, retained, *, own_team=False):
    from components.decision_history import decision_link

    sample = current.get("sample") or current.get("activity") or {}
    year = escape(str(sample.get("season") or ""))
    span = (
        f"{score.evaluation_start_season}–{score.evaluation_end_season}"
        if score.seasons_evaluated
        else "No completed season verified"
    )
    body = (
        f'<section class="card manager-report" aria-label="Manager Report Card"><h3>Manager Report Card</h3>'
        "<p>Grades summarize recorded decisions, roster management and season results during this manager’s time with the franchise.</p>"
        f"<p>{span} · {counted(score.seasons_evaluated, 'completed season')}. "
        f"Last calculated · {escape(readable_time(score.generated_at))}.</p>"
        f"<p>{highlights(score, retained)}</p>"
    )
    lid = str((data.get("league") or {}).get("league_id") or "")
    slot = score.franchise_id.removeprefix(f"{lid}:franchise:")
    if lid and slot.isdecimal() and any(str(t.get("roster_id")) == slot for t in data.get("teams") or []):
        body += decision_link("Review franchise decisions", league=lid, roster=slot)
    actions = coaching_actions(current, own_team=own_team)
    _, low = report_extremes(score) if not retained else ((), ())
    priority = next((actions[category_key(row)] for row in low if category_key(row) in actions), None)
    if priority is None:
        priority = next((actions[key] for key in (
            "lineup", "trading_asset_management", "waivers_transactions",
            "drafting_talent_evaluation", "roster_construction", "results",
        ) if key in actions), None)
    if priority:
        body += action_html(priority, label="Next team review")
    recent = recent_finish(score)
    if recent:
        old, new = recent
        body += (
            f"<p>Recent finishes · #{old['finish']} in {old['season']} → #{new['finish']} in {new['season']} "
            f"among {new['league_size']} teams.</p>"
        )
    if current.get("sample"):
        peer = current["peer"]
        body += f"<p><b>{year} franchise</b> · {escape(current['strength'])}."
        if peer["weeks"]:
            body += f" All-play (wins–losses–ties) · {peer['wins']}–{peer['losses']}–{peer['ties']} across {counted(len(peer['weeks']), 'week')}."
        if current["retained"]:
            body += " Includes saved weekly results."
        body += " These team results are separate from the manager grade.</p>"
    else:
        body += "<p>Current direction needs matching franchise and season results.</p>"
    if retained:
        body += "<p>These are earlier grades. They haven’t been checked against the latest league information.</p>"
    categories = {category_key(c): c for c in score.category_scores}
    for key, title in SECTIONS.items():
        c = categories.get(key)
        groups = {
            k: sample["groups"][k]
            for k in GROUPS.get(key, ())
            if k in sample.get("groups", {})
        }
        if key == "lineup":
            value, content = latest_lineup(data, current)
            content += lineup_record(current)
        else:
            value = "No grade yet"
            if c and c.normalized_score is not None:
                value = f"{escape(c.letter_grade or '')} · {c.normalized_score:g}"
            elif groups:
                value = counted(sum(v["deals"] for v in groups.values()), "move")
            elif c and (c.details or {}).get("activity"):
                value = counted(c.details["activity"], "decision")
            content = (
                grade_details(score, c, comparisons.get(key))
                if c
                else f"<p>{GAPS[key]}</p>"
            )
            if key == "trading_asset_management":
                content += trade_record(score, current)
            if key == "roster_construction":
                content += assets(current)
            if groups:
                content += f"<h4>{year} franchise additions</h4>" + acquisition_lines(
                    groups, sample["automatic"]
                )
                content += packages(current.get("study", {}), GROUPS[key])
            if key == "drafting_talent_evaluation" and sample.get("rookies"):
                content += "<p>Class results follow the player across teams over the same weeks. Same-round picks can differ in slot and opportunity.</p>"
                for rookie in sample["rookies"][:6]:
                    content += (
                        f"<p>{escape(rookie['name'])} scored {rookie['points']:.2f} over {counted(rookie['weeks'], 'week')}. "
                        f"Same round median · {rookie['median']:.2f} across {counted(rookie['peers'], 'other selection')}."
                    )
                    if rookie.get("position_n"):
                        content += f" Same position median · {rookie['position_median']:.2f} across {counted(rookie['position_n'], 'other selection')}."
                    content += "</p>"
        if key in actions and actions[key] != priority:
            content = action_html(actions[key], label="What to review") + content
        if c:
            content += "".join(f"<p>{escape(observation)}</p>" for observation in (
                *c.strengths, *c.weaknesses,
            ))
        note = ""
        covered = [v for v in groups.values() if v["points"] is not None]
        if covered:
            note = f"{year} franchise · {sum(v['points'] for v in covered):.2f} points from {counted(sum(v['appearances'] for v in covered), 'scoring appearance' if sample['automatic'] else 'start')}."
        elif key == "results" and recent:
            note = f"Most recent finish · #{recent[1]['finish']}."
        elif (
            key == "roster_construction"
            and current.get("portfolio", {}).get("total") is not None
        ):
            note = f"Team value · {current['portfolio']['total']:,} Market points."
        elif key == "lineup" and current.get("detail", {}).get("submitted") is not None:
            note = f"{current['detail']['submitted']:.2f} points from starters."
        line = (
            f'<span style="display:block;font-weight:400">{note}</span>' if note else ""
        )
        bar = ""
        if key != "lineup" and c and c.normalized_score is not None and 0 <= c.normalized_score <= 100:
            bar = (f'<span class="lb-meter" aria-hidden="true">'
                   f'<i style="width:{c.normalized_score:.2f}%"></i></span>')
        body += f'<details class="cx-evidence"><summary>{title} · {value}{bar}{line}</summary>{content}</details>'
    return body + (
        "<p>Lineup results are shown separately. The five graded areas keep their original weights. "
        "Missing grades are left out. Ranks require matching seasons and measurements.</p></section>"
    )
