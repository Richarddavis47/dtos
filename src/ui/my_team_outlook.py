"""Accessible, conclusion-first presentation of an existing prepared assessment."""
from html import escape
import json

from services.my_team_outlook import goal_options


def roster_shortcuts(*, has_targets=False, planner_href=None):
    planner = (f'<a class="thq-action" href="{escape(planner_href)}" aria-label="Roster Space Planner">Space</a>'
               if planner_href else '')
    targets_link = ('<a class="thq-action" href="#win-now-targets" aria-label="Win-now targets">Targets</a>'
                    if has_targets else '')
    return f'''<nav class="thq-actions" aria-label="Roster sections">
<a class="thq-action" href="#full-roster" aria-label="View full roster">Players</a>
<a class="thq-action" href="#my-team-outlook" aria-label="Roster outlook and next step">Outlook</a>
<a class="thq-action" href="#positional-depth">Depth</a>
{targets_link}{planner}</nav>'''


def outlook_panel(outlook, *, editable, roster_id, headline="", basis=""):
    rows = [('Current position', outlook['brief']), ('Main strength', outlook['strength']),
            ('Depth and uncertainty', outlook['concern']), ('Future flexibility', outlook['future'])]
    unprepared = outlook.get('comparison_prepared') is False
    action = (f'<a id="my-team-outlook-action" class="thq-action" href="{escape(outlook["href"], quote=True)}">{escape(outlook["action"])}</a>'
              if editable else '')
    need = outlook.get('trade_need') if editable else None
    if need:
        action += (f'<p>{escape(need["reason"])}</p><a id="my-team-trade-need" class="thq-action" '
                   f'href="{escape(need["href"], quote=True)}">Explore {escape(need["position"])} trades</a>')
    trade = (f'<a class="thq-action" href="/trades/calculator?front_office={roster_id}">Evaluate a trade</a>'
             f'<a class="thq-action" href="/trades/recommended?front_office={roster_id}">Recommended Trades</a>') if editable else ''
    choices = escape(json.dumps(goal_options(roster_id), separators=(',', ':')), quote=True) if editable else '{}'
    heading = '<h2 id="my-team-outlook-title">Your roster at a glance</h2>'
    if unprepared:
        lead = f'<p id="my-team-outlook-lead">Comparison pending: lineup and depth. {escape(outlook["future_summary"])}</p>'
    else:
        summaries = []
        if not headline:
            summaries.append(('Lineup', outlook['brief']))
        strength = outlook['strength']
        if 'selected starters contribute' in strength:
            summaries.append(('Main strength:', 'No verified edge. ' + strength.split(' This observation')[0]))
        else:
            summaries.append(('Main strength:', strength))
        concern = outlook['concern']
        if concern.startswith('Some starter projections'):
            concern = 'Backup comparisons incomplete. Unknown depth is not a weakness.'
        summaries.append(('Depth watch', concern.split(';')[0]))
        summaries.append(('Future flexibility:', outlook['future'].split('. This is future')[0]))
        lead = ('<div id="my-team-outlook-lead">' + ''.join(
            f'<div class="team-read"><strong>{escape(label)}</strong><span>{escape(text)}</span></div>'
            for label, text in summaries) + '</div>')
    groups = {}
    for text in dict.fromkeys(outlook['details']):
        if text in (outlook['position'], outlook['strength'], outlook['future'], outlook['concern']):
            continue
        pos, _, evidence = text.partition(': ')
        if pos in ('QB', 'WR', 'RB', 'TE') and evidence:
            groups.setdefault(evidence, []).append(pos)
        else:
            groups.setdefault(text, [])
    details = ('<details id="my-team-outlook-evidence" class="thq-strength-detail">'
               '<summary aria-label="Why this outlook? Expand the assessment and evidence" aria-describedby="my-team-outlook-lead">'
               + (heading + lead if unprepared else '<span>Why this outlook?</span>') + '</summary>'
               + (f'<p>{escape(basis)}</p>' if basis else '')
               + f'<p>{escape(outlook["position"])}</p>'
               + (f'<p>{escape(outlook["brief"])}</p>' if unprepared else '')
               + ''.join(f'<p><b>{label}:</b> {escape(text)}</p>' for label, text in rows[1:])
               + '<p>Standing and record are separate from this projected lineup comparison.</p>'
               + (f'<p><b>Your goal:</b> <span id="my-team-outlook-goal">{escape(outlook["guidance"])}</span></p>'
                  if editable else '<p>Read-only franchise view. Manager intent is not inferred.</p>')
                + '<ul>' + ''.join(f'<li>{escape(" · ".join(pos)) + ": " if pos else ""}{escape(text)}</li>' for text, pos in groups.items()) + '</ul>'
               + ('<nav class="thq-actions" aria-label="Franchise planning shortcuts">'
                  '<a class="thq-action" href="/front-offices/planning?view=window">Three-season outlook</a>'
                  + trade + '</nav>' if trade else '')
               + '</details>')
    return (f'<section id="my-team-outlook" class="thq-outlook" data-outlook-goals="{choices}" data-dtos-component="recommendation" aria-labelledby="my-team-outlook-title">'
            + headline + (details if unprepared else heading + lead + details)
            + '<div class="thq-outlook-next">' + action + '</div></section>')
