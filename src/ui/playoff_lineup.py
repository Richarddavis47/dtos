"""Phone-first read-only playoff checklist with the existing lineup expiry UI."""

from html import escape

from src.ui.intelligence_presentation import lineup_slot_label
from src.ui.lineup_review import fallback_panel, local_check_time


def _current(title, contents, evidence, state):
    return (f'<article class="lineup-review playoff-checklist-card" data-lineup-review="{state}" '
            f'data-review-until="{escape(evidence["valid_until"])}" '
            f'data-review-checked-at="{escape(evidence["verified_at"])}">'
            f'<h3>{escape(title)}</h3><div data-review-current>{contents}</div>'
            '<p data-review-expired role="status" hidden>This check has expired. Confirm your current lineup and locks in Sleeper.</p>'
            '<p><a class="ds-action" href="https://sleeper.com/" rel="noopener noreferrer">Review in Sleeper</a></p></article>')


def _action(issue):
    moves = issue['changes']
    rows = []
    for move in moves:
        outgoing = move['out']['name']
        replace = f' in place of {escape(outgoing)}' if outgoing != 'Empty slot' else ''
        rows.append(f'<li><b>{escape(lineup_slot_label(move["slot"]))}</b> Start {escape(move["in"]["name"])}{replace}.</li>')
    change_list = ''.join(rows)
    summary = (f'<ul>{change_list}</ul>' if moves else '')
    if len(moves) > 1:
        summary = '<p>Make these moves together.</p>' + summary
    reason = issue['reason'] if not moves else ''
    if issue['state'] == 'absence_action':
        reason = issue['starter']['participation_label']
    explanation = f'<p>{escape(reason)}</p>' if reason else ''
    body = (explanation + summary + '<p>First affected lock ' + local_check_time(issue['kickoff_deadline'])
            + '. Recheck by ' + local_check_time(issue['valid_until']) + '.</p>')
    return _current(issue['subject'], body, issue, 'checklist-action')


def _notes(title, rows):
    if not rows:
        return ''
    items = ''.join(f'<li><b>{escape(row["subject"])}</b> · {escape(row["reason"])}</li>' for row in rows)
    return f'<section class="playoff-checklist-card"><h3>{title}</h3><ul>{items}</ul></section>'


def render_playoff_lineup(view, roster_id):
    body = '<link rel="stylesheet" href="/static/css/my-team.css">'
    body += '<script src="/static/lineup-review.js" defer></script>'
    body += '<div class="playoff-checklist">'
    back = f'<a class="ds-action" href="/teams/{roster_id}#team-lineup">My Team lineup</a>'
    if not view:
        return body + '<p>DTOS could not verify a current playoff week for this league.</p>' + back + '</div>'
    week = view['week']
    labels = {'confirmed': f'Championship bracket vs. {view["opponent"]}', 'pending': 'Opponent pending',
              'unconfirmed': 'Bracket or qualification pending', 'bye': 'Confirmed playoff bye',
              'eliminated': 'Out of the championship bracket'}
    body += f'<h2>Week {week}</h2><p>{escape(labels[view["state"]])}</p>'
    facts = view.get('checklist') or {}
    if facts.get('actions'):
        body += '<h3>Open slots to review</h3>' + ''.join(_action(action) for action in facts['actions'])
    if facts.get('fallback'):
        if facts.get('actions'):
            body += '<p>Recheck the conditional plan in Sleeper if you make any changes first.</p>'
        body += fallback_panel(facts['fallback'], heading='Conditional backup plan')
    if facts.get('ready'):
        body += _current('No open slots need attention', '<p>The submitted starters checked out against the available game times and player status.</p>', facts, 'checklist-ready')
    if facts.get('reason'):
        body += '<h3>Lineup check incomplete</h3><p>' + escape(facts['reason']) + '</p>'
    elif not facts:
        body += '<p>The checklist covers your current playoff matchup. Any changes take place in Sleeper.</p>'
    body += _notes('Could not finish checking', facts.get('unresolved') or [])
    body += _notes('Locked slots · for context', facts.get('locked') or [])
    starters = view.get('submitted_starters') or []
    if starters:
        roster = ''.join(f'<li><b>{escape(lineup_slot_label(player["slot"]))}</b> {escape(player["name"])}</li>' for player in starters)
        checked = '<p>Lineup last checked ' + local_check_time(facts['observed_at']) + '.</p>' if facts.get('observed_at') else ''
        body += f'<details class="playoff-checklist-card"><summary>Submitted Sleeper lineup</summary>{checked}<ul>{roster}</ul></details>'
    body += '<p>Make lineup changes in Sleeper. The link opens the Sleeper homepage. From there, open your league and go to your team’s lineup.</p>'
    return (body + '<nav class="playoff-checklist-links" aria-label="Lineup and Matchups">'
            f'{back}<a class="ds-action" href="{escape(view["href"], quote=True)}">View Week {week} matchups</a></nav></div>')
