"""Phone-first fragments for pinned league evidence. No acquisition or persistence."""

from html import escape
from services.player_statistics import game_samples
from pathlib import Path
from urllib.parse import quote

from src.ui.intelligence_presentation import lineup_slot_label

ROOT = Path(__file__).resolve().parents[2] / "static"
SHELL = (ROOT / "css" / "club.css").read_text(encoding="utf-8")
LEAGUE = (ROOT / "css" / "league_board.css").read_text(encoding="utf-8")
WORDMARK = '<svg class="mark" viewBox="0 0 141 26" aria-label="DTOS" role="img"><g transform="skewX(-22) translate(11 1)"><path fill="#29ff55" d="M11 2h10v3H10ZM5 10h16v3H4ZM0 18h21v3H-1Z"/><path fill="#fff" fill-rule="evenodd" d="M24 1h17q9 0 9 10v2q0 10-9 10H24Zm8 6v10h7q3 0 3-5t-3-5ZM51 1h25v6h-8v16h-8V7h-9ZM87 1h9q8 0 8 10v2q0 10-9 10h-9q-9 0-9-10v-2Q77 1 87 1Zm2 6q-4 0-4 5t4 5h3q4 0 4-5t-4-5ZM131 1h-17q-8 0-8 7t7 7h8q3 0 1 2h-16v6h17q8 0 8-7t-7-7h-8q-3 0-1-2h16Z"/></g></svg>'
ACCOUNT = ('<a class="club-account" href="/account" aria-label="Open account">'
           '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8">'
           '<circle cx="12" cy="7" r="4"/><path d="M4 21v-2a8 6 0 0 1 16 0v2Z"/></svg></a>')


def crest(name):
    initials = ''.join(word[0] for word in str(name).split()[:2]).upper()
    return ('<svg class="club-crest" aria-hidden="true" viewBox="0 0 54 59">'
            '<path fill="#03120c" stroke="currentColor" stroke-width="3" d="M3 11 27 2 51 11v19Q49 45 27 56 5 45 3 30Z"/>'
            '<path fill="none" stroke="currentColor" d="M8 14 27 7 46 14v15Q45 41 27 50 9 41 8 29Z"/>'
            f'<text x="27" y="35" font-size="18" font-weight="800" fill="white" text-anchor="middle">{escape(initials)}</text></svg>')


def matchup(view, roster_id, week, *, marks=None):
    """Same pinned preview and score authority as League. Only show our pairing."""
    from src.core.player_value_projection.sleeper_actuals import actual_display

    if view.get('availability') != 'available' or view.get('period') != 'current':
        return ''
    for match, sides in view.get('groups', {}).items():
        if len(sides) != 2 or sum(side['roster_id'] == roster_id for side in sides) != 1:
            continue
        from src.ui.round_score import round_headline
        state = view['states'].get(match)
        if state not in ('pregame', 'in-game', 'final'):
            continue
        before = state == 'pregame'
        cards, points = [], []
        ordered = sorted(sides, key=lambda s: s['roster_id'] != roster_id)
        board = round_headline(view, ordered, state)
        for side in ordered:
            name = str(side['team'])
            value = side[board[0]] if board else side['projection'] if before else side['actual']
            points.append(value)
            if value is None:
                label = f'Partial · {side["supported_slots"]}/{side["expected_slots"]}' if before else 'No score'
                display = f'<small>{label}</small>'
            else:
                display = '<strong>' + (f'{value:.2f}' if before else actual_display(value)) + '</strong>'
            cards.append(f'<div>{(marks or {}).get(side["roster_id"]) or crest(name)}<span><b>{escape(name)}</b>{display}</span></div>')
        label = {'pregame': 'Projected points', 'in-game': 'Live score', 'final': 'Final score'}[state]
        if before and None not in points:
            margin = round(points[0] - points[1], 2)
            label = (f'Projected lead · +{margin:.2f}' if margin > 0 else
                     f'Projected deficit · {margin:.2f}' if margin < 0 else 'Projected tie')
        title = f'Week {int(week)} matchup'
        if board:
            title, label = board[1], board[2] + '<br>' + board[3]
            if marks and (view.get('bracket_labels') or {}).get(match):
                title = escape(view['bracket_labels'][match]) + ' · ' + title
        elif len(view.get('round_weeks') or []) > 1:
            label += ' · Week only'
        href = f'/matchups/{quote(str(match), safe="")}?week={int(week)}'
        return (f'<a class="club-match" href="{href}"><b>{title}</b>'
                f'<div>{cards[0]}<small>vs</small>{cards[1]}</div><em>{label} ›</em></a>')
    return ''


def game_averages(data, players):
    samples = game_samples(data, (str(p.get('id') or '') for p in players))
    return {pid: (sample.ppg, sample.detail) for pid, sample in samples.items()}


def stat_head():
    return '<div class="club-stathead"><span>Player</span><span>PPG</span><span>PROJ</span></div>'


def stats(sample, projection):
    average, detail = sample or (None, 'Complete league-scored games unavailable')
    from src.core.player_value_projection.sleeper_actuals import actual_display
    ppg = '—' if average is None else actual_display(average)
    value = (projection or {}).get('value')
    projected = str(projection.get('display') or value) if value is not None else '—'
    status = f'Week {projection.get("week")} projection' if value is not None else 'No supported projection'
    return (f'<span class="club-stat" title="{escape(detail)}"><span class="club-reader">PPG · {escape(detail)} </span>{ppg}</span>'
            f'<span class="club-stat"><span class="club-reader">{escape(status)} </span>{escape(projected)}</span>')


def stat_notes(players, averages, week, ranks=None):
    lines = ''.join(f'<li>{escape(str(p.get("name") or "Unknown player"))} · {escape(averages[str(p["id"])][1])}</li>'
                    for p in players if str(p.get('id')) in averages)
    measured = ''.join(f'<li>{escape(str(p.get("name") or "Unknown player"))} · {escape(rank.detail)}</li>'
                       for p in players if (rank := (ranks or {}).get(str(p.get('id')))))
    period = f'Week {int(week)}' if week else 'weekly'
    return ('<details class="club-notes"><summary>About PPG and PROJ</summary>'
            '<p>* Season points by primary position in this league’s measured sample. Players on other teams count. '
            'The sample can miss free agents and players with missing scores. One completed game qualifies if all recorded appearances have scores. '
            'Equal totals at two decimals share a place. The next rank skips tied places.</p>'
            + (f'<ul>{measured}</ul>' if measured else '<p>No comparable season totals for these players.</p>')
            + '<p>PPG averages available completed NFL games scored under this league’s rules this season. '
            'Sleeper scores are matched to recorded NFL games. Missing scores are excluded. It can cover fewer games than a full season. '
            'Byes and missing weeks add no games. A submitted roster spot alone does not establish a game played.</p>'
            f'<p>PROJ shows the {period} Sleeper projection. A dash means we cannot verify the figure. Zero is a score.</p>'
            + ('<ul>' + lines + '</ul>' if lines else '<p>No complete game samples are available here.</p>') + '</details>')


def portrait(pid):
    pid = str(pid or '')
    image = (f'<img alt="" loading="lazy" decoding="async" width="44" height="44" '
             f'src="https://sleepercdn.com/content/nfl/players/{pid}.jpg" onerror="this.hidden=true">'
             if pid.isascii() and pid.isdigit() and pid != '0' else '')
    return f'<span class="club-photo player-portrait" aria-hidden="true"><span class="player-headshot-fallback"></span>{image}</span>'


def substitution_board(review, board=''):
    """One slot row per validated move. All advice lives inside the expiry boundary."""
    changes = review.get('changes') or []
    if not review.get('actionable') or not changes or review.get('state') != 'actionable':
        return ''
    totals = ''
    submitted, suggested = review.get('baseline'), review.get('suggested_projection')
    if submitted is not None and suggested is not None and not review.get('empty_slots'):
        totals = (f'<div class="club-totals"><div>Submitted<b>{submitted:.2f}</b></div>'
                  f'<div>Suggested<b>{suggested:.2f}</b></div></div>')
    rows = []
    for move in changes:
        before, after = move['out'], move['in']
        status = move.get('availability')
        risk = (f'<small class="club-risk">{escape(status.title())} · Only if cleared</small>'
                if status in ('questionable', 'doubtful') else '')
        rows.append(f'<div class="club-change"><b>{escape(lineup_slot_label(move["slot"]))}</b>'
                    f'<div>{portrait(before.get("player_id"))}<span>{escape(before["name"])}</span></div>'
                    f'<span aria-label="to">→</span><div>{portrait(after.get("player_id"))}'
                    f'<span>{escape(after["name"])}{risk}</span></div></div>')
    note = ('<p>One lineup change set. The gain applies to the whole lineup. '
            'The slot moves haven’t been verified separately.</p>' if len(rows) > 1 else '')
    if any(move.get('availability') in ('questionable', 'doubtful') for move in changes):
        note += '<p class="club-risk">If unavailable, recheck before making these moves.</p>'
    if len(rows) > 3:
        from src.ui.lineup_review import lineup_change_text
        people = lineup_change_text(review)
        if people:
            # Set differences, never zip entrants to departures. The solver
            # verified the entire assignment, not individual gains.
            personnel = []
            for key, other, label in [('out', 'in', 'Leaving'), ('in', 'out', 'Entering')]:
                retained = {move[other].get('player_id') for move in changes}
                for move in changes:
                    player = move[key]
                    if player.get('player_id') and player['player_id'] not in retained:
                        personnel.append(f'<span class="team-move">{portrait(player["player_id"])}'
                                         f'<span><small>{label}</small>{escape(player["name"])}</span></span>')
            return (totals + '<div class="team-personnel">' + ''.join(personnel) + '</div>'
                    + f'<p class="club-personnel">{escape(people)}</p>' + note
                    + f'<details><summary>Review all {len(rows)} linked slots</summary>'
                    + ''.join(rows) + '</details>' + board)
    return totals + ''.join(rows) + note + board


def replacement(diagnostic, names):
    """Largest supported starter removal in this position, never added across scenarios."""
    scenarios = diagnostic.get('remove_one') or {}
    candidates = [(scenarios[pid]['lineup_loss'], pid) for pid in diagnostic.get('starting_ids') or ()
                  if pid in scenarios and scenarios[pid].get('lineup_loss') is not None
                  and scenarios[pid].get('replacement_names') and pid in names]
    if not candidates or not (diagnostic.get('evidence') or {}).get('calculation_supported'):
        return ''
    loss, pid = max(candidates)
    replacements = ', '.join(scenarios[pid]['replacement_names'])
    return (f'<div class="club-cover">{portrait(pid)}<span>If <b>{escape(names[pid])}</b> sits<br>'
            f'Joins lineup · {escape(replacements)}</span><b>{-loss if loss else 0:+.2f}<small> projected</small></b></div>')



def lineup_list(title, rows, projections, averages, ranks=None):
    """Read-only identities in a short disclosure, separate from submitted slots."""
    if not rows:
        return ''
    board = []
    for slot, pid, label in rows:
        display = escape(str(label))
        if rank := (ranks or {}).get(str(pid)):
            display += f' <span class="ds-position" title="{escape(rank.detail)}">{escape(rank.position)}{rank.rank}*</span>'
        metrics = stats(averages.get(str(pid)), projections.get(str(pid)))
        board.append(f'<div class="club-line"><div>{portrait(pid)}<span>{display}<small>{escape(slot)}</small></span></div>{metrics}</div>')
    return (f'<details class="club-list"><summary>{escape(title)} · {len(board)}</summary>'
            + stat_head() + ''.join(board) + '</details>')


def suggested_slots(side, projections, averages, ranks=None):
    """Bind the reviewed permutation to actual slot occurrences, including repeats."""
    review = side.get('lineup_review') or {}
    if not review.get('actionable') or review.get('absence') or review.get('empty_slots'):
        return ''
    changes = list(review.get('changes') or [])
    slots = []
    for source in side.get('lineup') or ():
        move = next((c for c in changes if c['slot'] == source['slot']
                     and c['out'].get('player_id') == source['player_id']), None)
        if move:
            changes.remove(move)
        player = move['in'] if move else source
        pid = player.get('player_id')
        if not pid or not player.get('name') or any(row[1] == pid for row in slots):
            return ''
        slots.append((lineup_slot_label(source['slot']), pid, player['name']))
    return '' if changes else lineup_list('Suggested lineup', slots, projections, averages, ranks)


def locked_starters(data, side, profile, snapshot, now):
    """Only label a recorded kickoff that has passed in this prepared week."""
    from src.core.intelligence.lineup_review import METHOD, player_game, timestamp
    schedule = profile.get('lineup_review_schedule') or {}
    week = data.get('week')
    if (schedule.get('method') != METHOD or not snapshot or snapshot.get('week') != week
            or schedule.get('season') != snapshot.get('season')):
        return set()
    locked = set()
    for row in side.get('lineup') or ():
        pid = row['player_id']
        projection = (snapshot.get('players') or {}).get(pid) or {}
        game, reason = player_game(data, schedule, week, pid, projection, row)
        if not reason and timestamp(game['kickoff']) <= now:
            locked.add(pid)
    return locked
