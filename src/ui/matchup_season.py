"""Season navigation and disclosure over prepared matchup evidence."""
from src.ui import customer_experience as cx
from src.ui.league_board import breakdown, closest, mark
from html import escape
from src.core.intelligence.lineup_review import timestamp
from src.core.player_value_projection.sleeper_actuals import actual_display
from urllib.parse import urlencode
from src.ui.customer_experience import readable_time
from src.ui.intelligence_presentation import lineup_slot_label


def _points(value):
    return "Unavailable" if value is None else f"{value:.2f}"


def render_desk(desk, *, sides=()):
    if not desk:
        return ''
    mode = desk['mode']
    label = {'pregame': 'Pregame', 'live': 'In progress', 'postgame': 'Postgame'}[mode]
    text = desk.get('preview_line') or (desk.get('recap') or {}).get('text') or 'Supported commentary unavailable.'
    content = f'<p>{escape(text)}</p>'
    if mode == 'pregame':
        content += '<p>Comparison uses source-listed lineup projections, separately from the optimal lineup shown above.</p>'
        content += ''.join(f'<p>{escape(angle["text"])}</p>' for angle in desk.get('angles', []))
    elif mode == 'live':
        content += f'<p>Periodically refreshed score evidence · observed {cx.exact_time(desk.get("observed_at"))}. This is retrieval time; provider update time is unavailable.</p>'
        content += '<p>Players remaining, win probability and lead-change history are unavailable.</p>'
    else:
        by_roster = {side['roster_id']: side for side in sides}
        for row in desk.get('contributors', []):
            side = by_roster.get(row['roster_id'], {})
            names = [player['name'] for player in side.get('lineup') or ()
                     if player['player_id'] in row['player_ids'] and player['identity_available']]
            caption = ' · '.join(filter(None, (side.get('team'), ', '.join(names))))
            content += f'<p>Top recorded starter score {actual_display(row["actual"])}'
            content += f' · {escape(caption)}.</p>' if caption else '.</p>'
        content += '<p>Historical legal bench alternatives are not verified. This recap does not infer lineup mistakes or projected upsets.</p>'
    banter = desk.get('smack_talk')
    if banter:
        content += f'<details><summary>Optional banter</summary><p>{escape(banter["text"])}</p></details>'
    return f'<section class="card season-matchup" data-desk-mode="{mode}"><details><summary>Matchup Desk · {label}</summary>{content}</details></section>'


def week_navigation(calendar: dict, selected: int, overview: list | None = None) -> str:
    weeks = sorted(set(calendar.get("regular_season_weeks") or []) | {
        w for group in calendar.get("playoff_rounds") or [] for w in group
    } | {selected})
    links = []
    for label, candidates in (("Previous week", [w for w in weeks if w < selected]),
                              ("Next week", [w for w in weeks if w > selected])):
        if candidates:
            target = candidates[-1] if label.startswith("Previous") else candidates[0]
            symbol = "‹" if label.startswith("Previous") else "›"
            links.append(f'<a class="button lb-step" href="/matchups?week={target}" aria-label="{label}">{symbol}</a>')
    current = calendar.get('current_week')
    if current in weeks and current != selected:
        links.append(f'<a class="button" href="/matchups?week={current}" aria-label="Current week">Now</a>')
    options = "".join(f'<option value="{w}"{" selected" if w == selected else ""}>Week {w}</option>' for w in weeks)
    week_links = "".join(f'<a href="/matchups?week={w}" aria-label="Browse Week {w}"'
                       f'{" aria-current=page" if w == selected else ""}>Week {w}</a>' for w in weeks)
    schedule = ''.join(f'<li><a href="/matchups?week={item["week"]}">Week {item["week"]}</a> '
                       f'{escape(item["summary"])}</li>' for item in overview or [])
    return ('<link rel="stylesheet" href="/static/css/matchups.css">'
            '<nav class="season-week-nav" aria-label="Matchup week navigation">'
            + "".join(links) + '<form action="/matchups" method="get">'
            f'<label for="matchup-week">Week</label><select id="matchup-week" name="week" data-report-period autocomplete="off">{options}</select>'
            '<button type="submit" aria-label="Go to week">Go</button></form></nav>'
            f'<details class="season-overview"><summary>Season schedule · browse a week</summary><div>{week_links}</div><ul>{schedule}</ul></details>')


def _team_identity(side, *, linked=False):
    name = escape(str(side['team']))
    image = mark(side)
    title = f'<a href="/teams/{side["roster_id"]}">{name}</a>' if linked else name
    own = '<span class="ds-badge ds-you">You</span>' if side.get('is_viewer') else ''
    return f'<div class="matchup-team">{image}<div><b>{title}</b>{own}<small>{escape(str(side.get("owner") or ""))}</small></div></div>'


def lineup_projection_summary(side, period, *, pregame=False, automatic=False):
    """Label full and partial projections separately, with actionable coverage."""
    total, known = side['projection'], side['known_subtotal']
    label = 'Pregame projection' if period == 'historical' else 'Submitted-lineup projection · Sleeper'
    if period == 'future':
        label = 'Source-listed lineup projection · Sleeper'
    elif pregame:
        label = 'Pregame projection · Sleeper submitted lineup'
    if automatic and period != 'historical':
        label = 'Source lineup projection · Best Ball'
    parts = []
    if total is not None:
        parts.append(f'<small>{label}</small><b>{total:.2f}</b>')
    elif known is not None:
        subtotal_label = 'Known source-listed starter subtotal' if period == 'future' else 'Known submitted-starter subtotal'
        parts.append(f'<small>{subtotal_label}</small><b>{known:.2f}</b>')
    else:
        parts.append(f'<small>{label}</small>')
    if side.get('projection_reason'):
        parts.append(f'<small>{escape(side["projection_reason"])}</small>')
    if total is None and not (period == 'historical' and side.get('projection_reason')):
        counts = side.get('projection_gaps') or {}
        coverage = f'{side["supported_slots"]}/{side["expected_slots"]} slots projected' if side['expected_slots'] else 'Starting slot rules are not verified'
        gaps = [f'{counts[key]} {text}' for key, text in (
            ('empty', 'empty'), ('bye', 'on bye'), ('absent', 'with confirmed absences'),
            ('missing', 'missing a player projection'), ('unprepared', 'without prepared evidence'),
            ('conflict', 'with conflicting evidence'),
            ('unrecorded', 'without a recorded assignment')) if counts.get(key)]
        note = ' · '.join([coverage, *gaps])
        parts.append(f'<small>No full projection · {escape(note)}.</small>')
    observed = timestamp(side.get('pregame_observed_at'))
    if observed:
        parts.append(f'<small>Recorded <time datetime="{observed.isoformat()}">{observed.astimezone(cx.EASTERN):%b %d, %Y} {cx.wall_clock(observed.astimezone(cx.EASTERN))}</time></small>')
    return '<span class="matchup-projected">' + ''.join(parts) + '</span>'


def _player_cell(player, week, identity, state, *, starter=False, team_label=''):
    from src.ui import player_summary
    if player is None:
        return '<div class="matchup-player empty">No player in this row</div>'
    pid = player['player_id']
    known = player.get('identity_available', True) and pid and pid != '0' and all(c.isalnum() or c in {'-', '_'} for c in pid)
    content = player_summary(player_id=pid if known else '', name=player['name'], position=player.get('position'),
                             nfl_team=player.get('nfl_team'), context=player.get('participation_label')
                             or (str(player['status']).capitalize() if player.get('status') else None))
    if known:
        query = urlencode({'week': week, 'matchup': identity})
        content = f'<a class="matchup-player-link" href="/players/{escape(pid)}?{escape(query)}" aria-label="Open {escape(player["name"])} player dossier">{content}</a>'
    else:
        content += '<small>Dossier unavailable</small>' if pid != '0' else ''
    value = player['projection']
    projected = escape(str(player.get('projection_display') or _points(value))) if value is not None else ''
    qualification = ''.join(f'<small>{escape(player[key])}</small>' for key in ('projection_display_reason', 'participation_note') if player.get(key))
    actual = '' if state == 'pregame' else f'<span><small>Actual</small><b>{actual_display(player["actual"])}</b></span>'
    projection = ''
    if player.get('show_projection', True):
        label = 'Pregame projection · Sleeper' if state in ('pregame', 'final') else 'Sleeper projection'
        if value is not None and player.get('participation_gap'):
            label = 'Recorded Sleeper projection · excluded from subtotal' if starter else 'Recorded Sleeper projection'
        projection = (f'<span data-dtos-semantic-field="pregame_projection" data-dtos-availability="{"available" if value is not None else "unavailable"}" '
                      f'data-dtos-value="{projected}" data-canonical-value="{value if value is not None else ""}">'
                      f'<small>{label}</small>{f"<b>{projected}</b>" if projected else ""}{qualification}</span>')
    side_label = f'<small class="matchup-side-label">{escape(team_label)}</small>' if team_label else ''
    return (f'<div class="matchup-player{" battle-side" if starter else ""}">{side_label}{content}<div class="matchup-player-points">'
            f'{actual}{projection}</div></div>')


def _aligned_roster(sides, week, identity, state, *, format_='manual'):
    starter_label = 'Submitted starters' if format_ == 'manual' else 'Scoring slots'
    sections = [('lineup', starter_label), ('bench', 'Bench · non-scoring'), ('reserve', 'Injured Reserve · non-scoring'), ('taxi', 'Taxi squad · non-scoring')]
    body = '<p class="muted">Actual and Sleeper projected points are separate. Only the scoring lineup contributes to the official matchup score.</p>'
    for key, label in sections:
        groups = [side.get(key) or [] for side in sides]
        if key in {'reserve', 'taxi'} and not any(groups):
            continue
        body += f'<section class="matchup-roster" data-roster-section="{key}"><h3>{label}</h3>'
        if key == 'bench' and not all(side.get('roster_sections_available') for side in sides):
            body += '<small>Weekly source non-starters shown. Historical/upcoming IR and taxi assignments are unavailable; current assignments are not substituted.</small>'
        if not any(groups):
            body += '<p>No players listed in this source section.</p>'
        for index in range(max(map(len, groups), default=0)):
            rows = [group[index] if index < len(group) else None for group in groups]
            slots = [lineup_slot_label(p['slot']) if p else '—' for p in rows] if key == 'lineup' else []
            slot = ' / '.join(dict.fromkeys(slots))
            cells = ''.join(_player_cell(p, week, identity, state, starter=key == 'lineup', team_label=side['team'])
                            for p, side in zip(rows, sides))
            body += f'<div class="matchup-roster-row"><div class="matchup-slot">{escape(slot)}</div><div class="matchup-pair">{cells}</div></div>'
        body += '</section>'
    return body


def render_playoff_watch(sides, state):
    from itertools import groupby
    from src.ui.customer_experience import readable_time

    def kickoff_time(value):
        return f'<time data-local-kickoff datetime="{escape(value, quote=True)}">{escape(readable_time(value))}</time>'

    cards = []
    label = {'in-game': 'Sleeper score so far', 'final': 'Final Sleeper score'}.get(state, 'Recorded Sleeper score')
    for side in sides:
        watch = side.get('playoff_watch')
        if watch is None:
            continue
        upcoming = watch['upcoming']
        groups = []
        for kickoff, players in groupby(upcoming, key=lambda row: row['kickoff']):
            starts = ', '.join(escape(row['name']) for row in players)
            prefix = 'Next verified kickoff · ' if not groups else ''
            groups.append(f'<li>{prefix}{kickoff_time(kickoff)}<br>{starts}</li>')
        remaining = ('<ul>' + ''.join(groups) + '</ul>' if groups else
                     '<p>No remaining starter kickoff could be verified.</p>' if watch['unverified'] else
                     '<p>No submitted starters are still waiting to play.</p>')
        complete = ', '.join(escape(row['name']) for row in watch['completed'])
        finished = f'<p>Completed games · {complete}</p>' if complete else ''
        notes = ''.join(f'<li>{escape(row["name"])} · {escape(row["reason"])}</li>' for row in watch['gaps'])
        if watch['missing_slots']:
            count = watch['missing_slots']
            notes += f'<li>Sleeper’s submitted lineup is missing {count} {"slot" if count == 1 else "slots"}.</li>'
        count = watch['unverified']
        limits = (f'<details><summary>Game evidence gaps · {count} {"slot" if count == 1 else "slots"}</summary><ul>{notes}</ul></details>'
                  if notes else '')
        score = _points(side['actual']) if side['actual'] is not None else 'Score not recorded'
        cards.append(f'<h4>{escape(side["team"])}</h4><p>{label} · <b>{score}</b></p>'
                     + remaining + finished + limits)
    return ('<section aria-label="Playoff Matchup Watch"><h3>Playoff Matchup Watch</h3>'
            '<p>Game times and published NFL results from nflverse. Kickoffs use Eastern time.</p>'
            + ''.join(cards) + '</section><script src="/static/js/local-kickoff.js" defer></script>') if cards else ''


def games_waiting_for_result(sides, state):
    return (state == "in-game" and len(sides) == 2
            and all(s.get("roster_id") and s.get("games_finished") for s in sides)
            and sides[0]["roster_id"] != sides[1]["roster_id"])


def render_season_week(view: dict, *, matchup_id: str | None = None) -> str:
    week = view['week']
    format_ = view.get('lineup_format', 'manual')
    nav = week_navigation(view['calendar'], week, view.get('overview'))
    heading = f'Week {week} · {view["period"].title()}'
    description = ('Historical source lineups and scores. Current projections are never used as historical pregame evidence.'
                   if view['period'] == 'historical' else 'Official scores and Sleeper submitted-lineup projections, kept separate.')
    if format_ == 'automatic':
        if view['period'] != 'historical':
            description = 'Official scores and source lineup projections, kept separate.'
        description += ' Sleeper selects the scoring lineup automatically.'
    elif format_ == 'unknown' and view['period'] != 'historical':
        description += ' Your league’s lineup format could not be confirmed.'
    if view['round_weeks']:
        heading += ' · Playoff round'
        description += ' Component weeks: ' + ', '.join(map(str, view['round_weeks'])) + '.'
        description += ' Round complete.' if view['round_complete'] else ' Round unresolved until all component weeks finish.'
    from src.ui.lineup_review import lineup_recheck_panel, review_panel
    recheck = view.get('lineup_recheck')
    own_reviews = ''.join(review_panel(side.get('lineup_review'), recheck=recheck) for identity, sides in view['groups'].items()
                          for side in sides if side.get('is_viewer') and view['period'] != 'historical'
                          and (matchup_id is None or identity == matchup_id))
    if recheck and not own_reviews and matchup_id is None:
        own_reviews = lineup_recheck_panel(recheck, None)
    body = nav + f'<section class="card matchup-heading"><h2>{escape(heading)}</h2><p>{escape(description)}</p></section>'
    if own_reviews:
        body += '<script src="/static/lineup-review.js" defer></script>'
        if matchup_id is None and any(
            (s.get('lineup_review') or {}).get('actionable') or (s.get('lineup_review') or {}).get('absence')
            for group in view['groups'].values() for s in group if s.get('is_viewer')
        ):
            body += own_reviews
            own_reviews = ''
    if not view['opponents_locked']:
        return body + own_reviews + '<section class="card"><h3>Playoff opponents not established</h3><p>Projected seeding is not a locked matchup. Playoff-window strength remains opponent-independent.</p><a href="/teams">View team strength</a></section>'
    byes = ''.join(f'<section class="card"><h3><a href="/teams/{side["roster_id"]}">{escape(side["team"])}</a></h3><p>First-round bye · qualified for the playoffs. No opponent or game score is assigned.</p></section>' for side in view.get('byes') or [])
    if view['availability'] != 'available':
        return body + own_reviews + byes + '<section class="card"><h3>This week is not ready</h3><p>Choose a week with available results, or retry the normal league refresh when it is available.</p></section>'
    featured = closest(view)
    cards = []
    ordered = sorted(view['groups'].items(), key=lambda item: (not any(s.get('is_viewer') for s in item[1]), item[0]))
    for identity, sides in ordered:
        if matchup_id is not None and matchup_id != identity:
            continue
        from src.ui.round_score import round_headline
        state = view['states'].get(identity, 'pregame')
        feature = ('<div class="lb-lights">Matchup of the week</div>'
                   '<small>Closest projected margin among fully projected pregame pairs. '
                   'Ties favor more combined points, then matchup ID.</small>') if featured == identity else ''
        status = {'final': 'Final', 'in-game': 'In progress', 'pregame': 'Pregame'}[state]
        if view['round_weeks'] and not view['round_complete'] and state == 'final':
            status = 'Component week final · round unresolved'
        comparison = 'No projected edge established' if state == 'pregame' else 'Score unavailable'
        if len(sides) == 2:
            values = [s.get('round_actual') if view['round_complete'] and view['round_weeks'] else s['projection'] if state == 'pregame' else s['actual'] for s in sides]
            if all(v is not None for v in values):
                if values[0] == values[1]:
                    comparison = 'Even projected matchup' if state == 'pregame' else 'Final tie' if state == 'final' else 'Scores level'
                else:
                    leader = sides[0 if values[0] > values[1] else 1]['team']
                    comparison = leader + (' wins the round' if view['round_complete'] and view['round_weeks'] else ' leads this component week' if view['round_weeks'] and state == 'final' else ' has the projected edge' if state == 'pregame' else ' wins' if state == 'final' else ' leads')
        if len(sides) == 2 and None not in values and values[0] != values[1]:
            comparison += f" · {abs(values[0] - values[1]):.2f} pts"
        board = round_headline(view, sides, state)
        multi = len(view.get('round_weeks') or ()) > 1
        if board and not view['round_complete']:
            a, b = sides
            gap = a[board[0]] - b[board[0]]
            comparison = 'Round level' if not gap else f"{(a if gap > 0 else b)['team']} leads the round by {abs(gap):.2f}"
        elif multi and not board:
            comparison = f'Week {week} only · ' + comparison
        blocks = []
        weekly = []
        for side in sides:
            actual = f'<span class="matchup-score"><small>{"Final score" if state == "final" else "Actual score"}</small><b>{actual_display(side["actual"])}</b></span>' if state != 'pregame' else ''
            if len(view.get('round_weeks') or ()) > 1 and state != 'pregame':
                component = f'<small>Week {week} · {actual_display(side["actual"])}</small>'
                if view['round_complete'] and side.get('round_actual') is not None:
                    actual = (f'<span class="matchup-score"><small>Final round score</small>'
                              f'<b>{actual_display(side["round_actual"])}</b>{component}</span>')
                else:
                    actual = (f'<span class="matchup-score"><small>Week {week} score</small>'
                              f'<b>{actual_display(side["actual"])}</b><small>Round pending</small></span>')
            if board and not view['round_complete']:
                actual = (f'<span class="matchup-score"><small>Combined round so far</small>'
                          f'<b>{side[board[0]]:.2f}</b></span>')
            projected = lineup_projection_summary(side, view['period'], pregame=state == 'pregame', automatic=format_ == 'automatic')
            if view['period'] == 'future':
                projected = f'<div>{projected}<small>Source-listed lineup projection · future submission not established.</small></div>'
            if board:
                weekly.append(f'<section><strong>{escape(side["team"])}</strong>{projected}</section>')
                projected = ''
            blocks.append('<section class="matchup-card-side">' + _team_identity(side, linked=matchup_id is not None) + actual + projected + '</section>')
        coverage = ' · '.join(f'{s["team"]}: {s["supported_slots"]}/{s["expected_slots"]} projected slots' for s in sides)
        if any(s.get('empty_slots') for s in sides):
            coverage += ' · Explicit empty submitted slots contribute no points; no player projection was replaced with zero.'
        if games_waiting_for_result(sides, state):
            status = "All submitted starters’ games have finished. Waiting for Sleeper to confirm the final result"
        unassigned = '<p>Opponent unassigned. This alone does not establish a playoff bye or elimination.</p>' if len(sides) < 2 else ''
        bracket = (view.get('bracket_labels') or {}).get(identity, '')
        bracket_label = f'<small>{escape(bracket)}</small>' if bracket else ''
        content = f'{feature}<div class="matchup-status">{status} · {escape(comparison)}</div>{bracket_label}<div class="season-sides">{"".join(blocks)}</div>{unassigned}'
        if board:
            content += f'<p class="lb-note">{board[1]}<br>{board[3]}</p>'
            if not view['round_complete']:
                content += '<small>Provisional · lineup projections cover a full week. Remaining points are not established.</small>'
            content += f'<details><summary>Week {week} projections and coverage</summary>{"".join(weekly)}</details>'
        if matchup_id is None:
            label = 'Open Week ' + str(week) + ' matchup: ' + ' versus '.join(s['team'] for s in sides)
            content = f'<a class="matchup-card-link" aria-label="{escape(label)}" href="/matchups/{escape(identity)}?week={week}">{content}</a>'
        else:
            rounds = ""
            if not board and view.get("round_weeks") and len(view["round_weeks"]) > 1:
                for side in sides:
                    parts = " · ".join(f'Week {r["week"]} · {_points(r["actual"])}' for r in side.get("round_scores") or ())
                    if parts:
                        total = _points(side.get("round_actual")) if view["round_complete"] else "Pending"
                        rounds += f'<p>{escape(side["team"])} · {parts} · Round {total}</p>'
            content += rounds + breakdown(sides, state, component=week if len(view.get("round_weeks") or ()) > 1 else None) + render_playoff_watch(sides, state) + own_reviews + f'<p><a class="ds-action" href="/matchups?week={week}">All Week {week} matchups</a></p>' + _aligned_roster(sides, week, identity, state, format_=format_)
        technical = '<details class="matchup-evidence"><summary>Lineup and projection evidence</summary><p>' + escape(coverage) + '</p>'
        if view['period'] == 'historical':
            for side in sides:
                lineup_clock = timestamp(side.get('pregame_lineup_observed_at'))
                if lineup_clock:
                    technical += f'<p>{escape(side["team"])} · Sleeper starting slots observed {lineup_clock.astimezone(cx.EASTERN):%b %d, %Y} {cx.wall_clock(lineup_clock.astimezone(cx.EASTERN))} before kickoff.</p>'
        if view['period'] != 'historical':
            for side in sides:
                optimal = side.get('optimal') or {}
                optimum = optimal.get('projected_points') if optimal.get('available') else None
                technical += (f'<h4>{escape(side["team"])}</h4>'
                              + (f'<p>Best projected lineup: <b>{_points(optimum)}</b>. The submitted Sleeper lineup appears above.</p>'
                                 if optimum is not None else '<p>No complete optimal lineup projection is prepared for this week. The optimal lineup is a separate comparison and is not the submitted lineup.</p>'))
                if optimal.get('entries'):
                    technical += '<p>Optimal projected starters · not the submitted lineup</p><ul>' + ''.join(f'<li>{escape(lineup_slot_label(e["slot"]))} · {escape(e["name"])}'
                        + (f' ({escape(e["position"])})' if e.get('position') else '') + '</li>' for e in side.get('optimal_display_entries') or []) + '</ul>'
        for side in sides:
            if side.get('round_scores'):
                technical += '<h4>' + escape(side['team']) + '</h4><p>Complete round score: <b>' + _points(side.get('round_actual')) + '</b></p>'
                technical += '<p>' + ' · '.join(f'Week {r["week"]}: {_points(r["actual"])}' for r in side['round_scores']) + '</p>'
        technical += '<p>No supported win probability or remaining-game estimate is available. Projected points are not odds.</p></details>'
        cards.append('<article class="card season-matchup">' + content + technical + '</article>')
    if not cards and not byes:
        cards.append('<section class="card"><h3>No matchups are available for this week</h3><p>Choose another available week. No opponents or results are assumed.</p></section>')
    if view.get('viewer_roster_id') and not any(s.get('is_viewer') for sides in view['groups'].values() for s in sides) and not any(s['roster_id'] == view['viewer_roster_id'] for s in view.get('byes') or []):
        body += '<p class="matchup-warning">Your franchise has no published matchup in this week.</p>'
    observed = readable_time(view.get('week_observed_at'))
    recorded = ('Sleeper matchup retrieval time was not recorded for this week.' if observed == 'Time not recorded'
                else f'DTOS retrieved this week’s matchup records from Sleeper on {observed}.')
    if view['period'] == 'historical':
        projection_timing = 'Any verified pregame projection and its recorded date appear with the matched lineup.'
    elif view.get('projection_generation'):
        prepared = readable_time(view.get('week_projection_prepared_at'))
        projection_timing = ('This week has prepared Sleeper projections. The preparation time was not recorded.'
                             if prepared == 'Time not recorded' else f'DTOS prepared this week’s Sleeper projections on {prepared}.')
    else:
        projection_timing = 'The lineup projection section explains any missing data for this week.'
    return (body + byes + ''.join(cards) + (own_reviews if matchup_id is None else '') + '<details class="matchup-evidence"><summary>Source and coverage</summary>'
            + f'<p>{escape(recorded)}</p><p>{escape(projection_timing)}</p></details>')
