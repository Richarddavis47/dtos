"""Server-rendered Front Office Intelligence dossier components."""
from __future__ import annotations
from src.ui import customer_experience as cx

from html import escape
from collections import Counter
from urllib.parse import urlencode

from src.ui import recommendation_panel
from src.ui.customer_experience import plain_reason, source_details


CSS = """<style>
.foi-hero{display:flex;justify-content:space-between;align-items:center;gap:20px;flex-wrap:wrap;margin-bottom:20px}.foi-hero h2{font-size:30px;margin:8px 0}.foi-hero p{max-width:720px;color:var(--text-secondary)}.foi-hero form{display:grid;gap:8px}.foi-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin:20px 0}.foi-card{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius-lg);padding:18px}.foi-card h3{font-size:20px;margin:8px 0}.foi-card p{font-size:14px;color:var(--text-secondary)}.foi-score{font-size:32px;color:var(--blue);font-weight:700}.foi-evidence summary{color:var(--accent);cursor:pointer;min-height:44px;display:flex;align-items:center}.foi-evidence li{overflow-wrap:anywhere;word-break:normal;margin:8px 0;color:var(--text-secondary);line-height:1.6}@media(max-width:760px){.foi-grid{grid-template-columns:1fr}.foi-hero h2{font-size:26px}}
</style>"""


def _evidence(items) -> str:
    return "".join(f"<li><b>{escape(item.factor)}:</b> {escape(item.observed_value)} — {escape(item.explanation)} <small>Source: {escape(item.source)}</small></li>" for item in items)


def _profile_summary(active) -> str:
    """Describe admitted facts without turning an unknown outlook into a label."""
    if active.competitive_window.classification.value != "Unavailable":
        return plain_reason(active.executive_summary)
    return f"{active.team_name}: roster and completed-trade observations are shown separately."


def _lineup_evidence(coverage):
    if not coverage or not coverage['weeks']:
        return '<p>Compatible lineup and backup evidence is not prepared. <a href="/matchups">Review Matchups</a>.</p>'
    from services.lineup_coverage import coverage_reason
    from services.trade_lineup_evidence import number
    from src.ui.intelligence_presentation import manager_points

    records = []
    incomplete = []
    for row in coverage['weeks']:
        week = row['week']
        if not row['complete']:
            incomplete.append(str(week))
        facts = []
        if not row['compatible']:
            facts.append('No compatible weekly lineup and backup publication was verified.')
        if number(row['known_subtotal']):
            label = 'Projected backup points' if row['complete'] else 'Known backup subtotal'
            facts.append(f"{label}: {manager_points(row['known_subtotal'])} across {row['covered']} covered slots.")
        if row['starting_slots']:
            facts.append('Starting slots without projected cover: ' + ', '.join(row['starting_slots']) + '.')
        if row['reserve_slots']:
            qualifier = 'Open backup slots' if row['complete'] else 'Backup cover not confirmed'
            facts.append(qualifier + ': ' + ', '.join(row['reserve_slots']) + '.')
        facts.extend(coverage_reason(gap) for gap in row['gaps'])
        if row['state'] == 'provisional':
            facts.append('Availability or projection freshness is provisional.')
        dates = sorted({cx.eastern_day(clock) for clock in row['observed']})
        if dates:
            facts.append('Recorded Sleeper projection dates: ' + ' to '.join(dict.fromkeys([dates[0], dates[-1]])) + '.')
        records.append(f'<li><b>Week {week}</b><ul>' + ''.join(f'<li>{escape(fact)}</li>' for fact in facts) + '</ul></li>')
    notice = ('Full backup cover is unconfirmed in weeks ' + ', '.join(incomplete) + '. The known points are still shown.'
              if incomplete else f"Backup projection coverage is supported for {len(records)} prepared weeks.")
    return (f'<p>{escape(notice)}</p>' + source_details('<ul>' + ''.join(records) + '</ul>',
            summary='Lineup and backup evidence'))


def _partner_evidence_gap(report, positions=()):
    diagnostic = report.decision.diagnostics or {}
    evidence = diagnostic.get('evidence') or {}
    if not evidence.get('calculation_supported'):
        return 'Compatible weekly lineup and backup projections are not prepared.'
    if not positions and (slots := diagnostic.get('unsupported_slots')):
        names = ('Superflex' if slot in {'SUPER_FLEX', 'SUPERFLEX'} else slot for slot in dict.fromkeys(slots))
        return 'Projected starting cover is missing at ' + ', '.join(names) + '.'
    from src.core.trade_intelligence.lineup import eligible_positions

    def affected(ids):
        ids = set(ids)
        return sorted({pos for row in diagnostic.get('eligibility') or () if row['player_id'] in ids
                       for pos in eligible_positions(row) if not positions or pos in positions})

    if missing := affected(diagnostic.get('missing_projection_ids') or ()):
        return 'Sleeper projections are missing for some eligible ' + ', '.join(missing) + ' players.'
    if uncertain := affected(diagnostic.get('uncertain_player_ids') or ()):
        return 'Player availability is uncertain at ' + ', '.join(uncertain) + '.'
    return ''


def front_office_center(view: dict) -> str:
    active = view["active"]
    unified = view["unified_recommendation"]
    preferences = "".join(f"<li>{escape(item.label)} <span class=\"pill\">{escape(item.strength)}</span></li>" for item in active.asset_preferences)
    from src.core.gm_behavioral_intelligence.activity import activity_text
    activity = activity_text(active.activity.observed_activity)
    summary = _profile_summary(active)
    window = active.competitive_window
    window_label = window.classification.value if window.classification.value != "Unavailable" else "Outlook not established"
    reasons = "".join(f"<li>{escape(plain_reason(item))}</li>" for item in dict.fromkeys(window.reasons))
    outlook_limit = ('<p>Current evidence does not establish a competitive outlook. Profile confidence describes how well your records are covered. It measures neither team strength nor your chances of winning.</p>'
                     if window.classification.value == "Unavailable" else '')
    strengths = ", ".join(escape(plain_reason(item)) for item in active.strengths)
    constraints = ", ".join(escape(plain_reason(item)) for item in active.constraints)
    from components.front_office_planning import partner_history
    compatibility = []
    partners = view["compatibilities"]
    ties = Counter(item.discovery_score for item in partners if item.discovery_score is not None)
    any_match = any(item.first_matches or item.second_matches or item.first_leads or item.second_leads for item in partners)
    for item in partners:
        first_active = item.first_roster_id == active.roster_id
        partner_id = item.second_roster_id if first_active else item.first_roster_id
        partner = next(report for report in view["reports"] if report.roster_id == partner_id)
        own_matches, own_needs = (item.first_matches, item.first_needs) if first_active else (item.second_matches, item.second_needs)
        other_matches, other_needs = (item.second_matches, item.second_needs) if first_active else (item.first_matches, item.first_needs)
        own_leads, other_leads = (item.first_leads, item.second_leads) if first_active else (item.second_leads, item.first_leads)
        two_way = bool((own_matches or own_leads) and (other_matches or other_leads))
        if item.discovery_score is not None and own_matches and other_matches:
            status = f'Roster-context fit: {item.discovery_score}/100'
            if ties[item.discovery_score] > 1:
                status += ' · tied'
        elif two_way:
            status = 'Two-way roster lead'
        elif own_matches or other_matches or own_leads or other_leads:
            status = 'One-sided lead'
        elif item.roster_coverage_complete:
            status = 'No complementary depth established'
        else:
            status = 'Roster fit unconfirmed'
        sides = []
        for recipient, supplier, matches, leads, needs in (
            (active, partner, own_matches, own_leads, own_needs),
            (partner, active, other_matches, other_leads, other_needs),
        ):
            donor = supplier.team_name
            if matches:
                fact = f'{donor} has modeled {", ".join(matches)} depth that could help.'
            elif leads:
                positions = ", ".join(leads)
                fact = f'Projected {positions} need. {donor} has projected backups there. Check what they can spare.'
            elif needs:
                fact = f'Projected {", ".join(needs)} need. Matching depth is unconfirmed.'
                if gap := _partner_evidence_gap(supplier, needs):
                    fact += f' {donor}: {gap}'
            elif not item.roster_coverage_complete:
                fact = _partner_evidence_gap(recipient) or 'Available evidence has not established a position to target.'
            else:
                fact = 'No matching lineup need and depth established.'
            sides.append(f'<p><b>{escape(recipient.team_name)}</b> · {escape(fact)}</p>')
        search = ''
        if league := view.get('partner_search_league'):
            query = urlencode({'front_office': active.roster_id, 'partner': partner_id, 'partner_league': league,
                               'partner_context': view['partner_search_binding']})
            search = f'<a class="ds-action" href="/trades/recommended?{escape(query, quote=True)}">Set up trade search</a>'
        complementary_needs = ", ".join(dict.fromkeys((*own_matches, *other_matches, *own_leads, *other_leads)))
        repeated = (view.get("manager_trade_tendencies") or {}).get(str(partner_id))
        opening = (
            'Start with the verified roster need. Review the recent packages below for a possible structure.'
            if complementary_needs and repeated else
            'Review the positions above and evaluate the exact package.'
            if complementary_needs else 'No specific need-based negotiation angle is established.'
        )
        detail = (f'<p>Possible approach (inference): {opening}</p>'
                  f'<p><b>Complementary position needs:</b> {escape(complementary_needs or "None confirmed")}</p>'
                  f'<p>{escape(item.forecast.expected_counter)}</p>'
                  '<p>Current-week Sleeper lineup and reserve scenarios. Verify player availability and evaluate both sides before acting.</p>'
                  f'<ul>{_evidence(item.evidence[-2:])}</ul>')
        compatibility.append(f'<article class="foi-card" data-partner-id="{partner_id}"><h3>{escape(partner.team_name)}</h3>'
                             f'<p><b>{escape(status)}</b></p>' + ''.join(sides) + search
                             + partner_history(view, partner_id) + source_details(detail, summary="Why this partner may fit") + '</article>')
    window = view.get('closed_trade_window')
    trade_status = (f'<p role="status">{escape(window)} <a href="/trades/calculator?front_office={active.roster_id}">'
                    'Analyze a package</a></p>') if window else ''
    goal = view.get('partner_search_strategy')
    goal_context = f'<p>Team strategy for this search · {escape(goal.title())}</p>' if goal else ''
    week = view.get('week')
    summary_note = (f'Week {week} roster evidence. ' if week else '') + 'Fit is an inference from roster context, not a qualified offer or a prediction of acceptance.'
    if partners and not any_match:
        summary_note += (' Current lineup or depth evidence is incomplete, so DTOS cannot distinguish partners by roster fit.'
                         if any(not item.roster_coverage_complete for item in partners)
                         else ' No complementary lineup need and verified depth were found.')
    primary = recommendation_panel(title=unified.title, recommendation=unified.recommendation, confidence=unified.confidence.score, primary_reason=plain_reason(unified.why[0]) if unified.why else summary, evidence=unified.why, expected_impact=f"Current: {unified.current_outlook} Future: {unified.future_outlook}", action_label="Open My Team", action_href=f"/teams/{active.roster_id}", limitations=unified.why_not,
                                   confidence_details="Based on source coverage, agreement, Market data and sample size. A missing input can still prevent a team outlook.")
    weekly = ''
    if action := view.get('weekly_action'):
        link = (f'<a class="ds-action" href="{escape(action["href"], quote=True)}">'
                f'{escape(action["action"])}</a>')
        reason = f'<p>{escape(action["reason"])}</p>'
        expiry = ''
        if action.get('valid_until'):
            expiry = (f' data-review-until="{escape(action["valid_until"], quote=True)}"'
                      f' data-review-checked-at="{escape(action["verified_at"], quote=True)}"')
            reason = ('<div data-review-current>' + reason + '</div>'
                      '<p data-review-expired role="status" hidden>This lineup check expired. Open My Team to recheck.</p>')
        weekly = (f'<section class="foi-card" id="foi-weekly-action"{expiry}><h3>{escape(action["title"])}</h3>'
                  + reason + link + '</section>')
        if context := action.get('context'):
            weekly += f'<p>{escape(context)}</p>'
        if expiry:
            weekly += '<script src="/static/lineup-review.js" defer></script>'
    if view.get('weekly_action'):
        primary = source_details(primary, summary='Broader team recommendation')
    if gap := view.get('weekly_gap'):
        weekly += f'<p>{escape(gap)}</p>'
    profile_details = (f'<p>Original assessment: {escape(active.executive_summary)}</p>'
                       f'<p>Profile evidence confidence: {active.confidence}%.</p>'
                       '<p>This describes support from roster, pick and activity records. It is not an acceptance probability.</p>'
                       f'<h3>Current roster composition</h3><ul>{preferences}</ul><ul>{_evidence(active.evidence)}</ul>'
                       '<p>DTOS describes observed fantasy-football activity, not personality or private intent.</p>')
    return (CSS + f'<section class="card foi-hero"><div><div class="identity-kicker">Franchise Management Profile</div>'
            f'<h2><a href="/teams/{active.roster_id}">{escape(active.team_name)}</a></h2><p>{escape(summary)}</p></div>'
            '<a class="secondary" href="/fois">Manager grades</a></section>' + weekly + primary
            + f'<section class="foi-grid"><article class="foi-card"><h3>{escape(window_label)}</h3>'
            + outlook_limit + source_details(f'<ul>{reasons}</ul>', summary="Outlook evidence") + '</article>'
            + f'<article class="foi-card"><h3>Observed franchise activity</h3><p>{escape(activity)}</p>{partner_history(view, active.roster_id)}</article>'
            + f'<article class="foi-card"><h3>Roster strengths and needs</h3><p><b>Strengths:</b> {strengths}</p><p><b>Needs:</b> {constraints}</p>'
            + _lineup_evidence(view.get('lineup_coverage')) + '</article></section>'
            + source_details(profile_details, summary="Profile calculations and sources")
            + f'<h2 id="potential-partners">Potential trade partners</h2>{trade_status}{goal_context}<p>{escape(summary_note)}</p>'
            + '<section class="foi-grid">' + ''.join(compatibility) + '</section>')
