"""Compact owner Home card over prepared postseason and lineup evidence."""

from html import escape

from src.ui.intelligence_presentation import lineup_slot_label
from src.ui.lineup_review import local_check_time


def _list_starters(starters, *, submitted=False):
    rows = []
    for player in starters:
        points = player.get('projection' if submitted else 'projected_points')
        reason = (player.get('participation_label') or player.get('availability_reason')) if submitted else None
        value = reason or (f'{points:.2f} pts' if points is not None else 'No verified projection')
        rows.append(f'<li><b>{escape(lineup_slot_label(player["slot"]))}</b> {escape(player["name"])}'
                    f'<small>{escape(value)}</small></li>')
    return '<ul class="home-playoff-starters">' + ''.join(rows) + '</ul>'


def render_playoff_readiness(view):
    if not view:
        return ''
    week, state = view['week'], view['state']
    format_ = view.get('lineup_format', 'manual')
    labels = {
        'confirmed': f'Championship bracket vs. {view["opponent"]}',
        'pending': 'Opponent pending',
        'unconfirmed': 'Bracket or qualification pending',
        'bye': 'Confirmed playoff bye',
        'eliminated': 'Out of the championship bracket',
    }
    notes = {
        'bye': 'There’s no championship matchup to set a lineup for this week.',
        'eliminated': 'Sleeper’s bracket confirms there’s no championship matchup for your team this week.',
        'pending': ('Review your own lineup while Sleeper confirms the opponent.' if format_ == 'manual'
                    else 'Review your eligible roster depth while Sleeper confirms the opponent.'),
        'unconfirmed': 'You can review your roster plan while Sleeper confirms who plays.',
    }
    risk = ''
    details = ''
    action = f'View Week {week} matchups'
    if state not in {'bye', 'eliminated'}:
        optimal = view['optimal'] or {}
        starters = view['starters']
        submitted = view['submitted_starters']
        absence = view['absence']
        if absence:
            risk = f'<p class="home-playoff-risk">{escape(absence["reason"])}</p>'
            if absence['actionable']:
                action = f'Review Week {week} lineup'
                risk += '<p>First game lock ' + local_check_time(absence['kickoff_deadline']) + '.</p>'
        watch = view.get('conditional_watch')
        if watch and not (absence or {}).get('actionable'):
            risk += (f'<p class="home-playoff-risk"><b>Conditional watch</b> · {escape(watch["name"])} '
                     f'at {escape(lineup_slot_label(watch["slot"]))}. Open the checklist to review the backup plan.</p>')
        check = (view.get('submitted') or {}).get('checklist') or {}
        if check.get('reason'):
            risk += f'<p>{escape(check["reason"])}</p>'
        if others := check.get('unresolved'):
            evidence = ''.join(f'<li><b>{escape(row["subject"])}</b> · {escape(row["reason"])}</li>' for row in others)
            risk += (f'<details class="hq-unresolved"><summary>Needs a recheck · {len(others)}</summary>'
                     f'<ul>{evidence}</ul></details>')
        if risk:
            risk = '<div data-live-watch>' + risk + '</div>'
        missing = list(dict.fromkeys(lineup_slot_label(slot) for slot in optimal.get('unsupported_slots') or ()))
        if missing:
            risk += '<p>No supported projected starter for ' + escape(', '.join(missing)) + '.</p>'
        elif not starters:
            reason = view['projection_reason'] or 'No projected starter assignments are prepared for this week.'
            risk += f'<p>{escape(reason)}</p>'
        if submitted and not absence and format_ == 'manual':
            unprojected = list(dict.fromkeys(lineup_slot_label(player['slot']) for player in submitted
                                              if player['projection'] is None or player['participation_gap']))
            if unprojected:
                risk += '<p>Submitted lineup needs a check at ' + escape(', '.join(unprojected)) + '.</p>'
        if starters or submitted:
            contents = ''
            if starters:
                coverage = 'Projected best lineup' if optimal.get('available') else 'Projected starters with supported points'
                contents += f'<h3>{coverage}</h3><p>Based on your roster and Week {week} Sleeper projections.</p>'
                contents += _list_starters(starters)
            if submitted:
                label = 'Submitted Sleeper lineup' if format_ == 'manual' else 'Sleeper scoring slots'
                contents += f'<h3>{label}</h3>' + _list_starters(submitted, submitted=True)
            if optimal.get('missing_player_ids'):
                contents += '<p>Some rostered players lack usable projections. The best lineup uses the players with supported projections.</p>'
            details = '<details class="ds-home-detail"><summary>View starter details</summary>' + contents + '</details>'
    note = f'<p>{escape(notes[state])}</p>' if state in notes else ''
    if format_ == 'automatic':
        note += '<p>Sleeper selects your scoring lineup automatically. Review depth and injury exposure.</p>'
    elif format_ == 'unknown':
        note += '<p>Your league’s lineup format could not be confirmed.</p>'
    href = view.get('checklist_href') or view['href']
    if view.get('checklist_href') and action.startswith('View'):
        action = f'Open Week {week} lineup checklist'
    return (f'<section class="home-playoff" aria-labelledby="home-playoff-title" data-playoff-state="{state}">'
            '<h2 id="home-playoff-title">Playoff Readiness</h2>'
            f'<p class="home-playoff-status"><b>Week {week}</b> · {escape(labels[state])}</p>'
            f'{risk}{note}{details}<a class="ux-primary-action" href="{escape(href, quote=True)}">{action}</a></section>')
