"""Owner-only Home components over the selected league's existing observations."""
from html import escape
import re
from pathlib import Path
from urllib.parse import quote

from services.transactions import transaction_status
from src.core.team_identity import canonical_team_name
from src.ui.club import crest, portrait
from src.ui.customer_experience import readable_time
from src.ui.league_board import mark
from src.ui.lineup_review import local_check_time


CSS = (Path(__file__).resolve().parents[2] / 'static/css/home.css').read_text(encoding='utf-8')


def team_avatar_urls(data):
    """Resolve league-specific Sleeper images before generic user avatars."""
    users = {str(u['user_id']): u for u in data.get('owners') or () if isinstance(u, dict) and u.get('user_id')}
    urls = {}
    for team in data.get('teams') or ():
        rid = int(team['roster_id'])
        owner = users.get(str(team.get('owner_id')), {})
        for source in (team, owner):
            metadata = source.get('metadata') or {}
            if not isinstance(metadata, dict):
                continue
            value = str(source.get('franchise_avatar') or metadata.get('avatar') or metadata.get('team_avatar') or '')
            if re.fullmatch(r'[a-zA-Z0-9_-]{1,128}', value):
                urls[rid] = 'https://sleepercdn.com/avatars/thumbs/' + value
                break
            if re.fullmatch(r'https://sleepercdn\.com/(?:uploads|avatars)/(?:thumbs/)?[a-zA-Z0-9_-]{1,128}(?:\.(?:png|jpg|jpeg|webp))?', value):
                urls[rid] = value
                break
        else:
            avatar = str(team.get('avatar') or owner.get('avatar') or '')
            if re.fullmatch(r'[a-zA-Z0-9_-]{1,128}', avatar):
                urls[rid] = 'https://sleepercdn.com/avatars/thumbs/' + avatar
    return urls


def team_marks(data):
    urls = team_avatar_urls(data)
    return {rid: (f'<span class="lb-mark" aria-hidden="true">{crest(canonical_team_name(team))}'
                  f'<img src="{urls[rid]}" alt="" loading="lazy" decoding="async" width="38" height="38" '
                  'onerror="this.hidden=true"></span>' if rid in urls else mark(team))
            for team in data.get('teams') or () for rid in [int(team['roster_id'])]}


def playoff_lead(view):
    """All open risks from one validated checklist. Never infer a substitute."""
    if not view or not view.get('checklist_href') or view['state'] not in {'confirmed', 'pending'}:
        return ''
    check = (view.get('submitted') or {}).get('checklist') or {}
    if not check.get('valid_until'):
        return ''
    rows = []
    deadlines = []
    expiries = [check['valid_until']]
    starters = {p['player_id']: p for p in view['submitted_starters']}

    def add(pid, name, status, text, lock=None):
        if lock:
            deadlines.append(lock)
        rows.append((lock or 'z', f'<div class="hq-alert">{portrait(pid)}<div><strong>{escape(name)}</strong> '
                     f'<span>{escape(status)}</span><small>{escape(text)}</small></div></div>'))

    for action in check['actions']:
        move = (action.get('changes') or [{}])[0]
        before = move.get('out') or {}
        expiries.append(action['valid_until'])
        add(before.get('player_id'), action['subject'], 'Check now',
            action.get('reason') or 'Review all linked changes to fill the open slots.',
            action['kickoff_deadline'])
    if plan := check['fallback']:
        pid = plan['starter_id']
        starter = starters[pid]
        moves = ' + '.join(f'{incoming} at {slot.replace("_", " ").title() if "_" in slot else slot}'
                           for slot, incoming, _ in plan['moves'])
        warning = ' Backup locks first.' if plan['earlier_game'] else ''
        add(pid, plan['starter'], starter['status'].title(), f'If out → {moves}.{warning}', plan['kickoff_deadline'])
        expiries.append(plan['valid_until'])
    for issue in check['unresolved']:
        if status := issue.get('watch'):
            pid = issue['player_id']
            reason = issue.get('reason') or ''
            if 'complete submitted lineup' in reason or 'submitted slots' in reason:
                reason = 'Lineup incomplete. Verify the submitted starters before checking cover.'
            elif 'No eligible player' in reason:
                reason = 'No eligible backup or legal slot change was found.'
            elif 'projection' in reason:
                reason = 'Recheck projections before relying on cover.'
            elif 'already locked' not in reason:
                reason = 'No verified backup plan yet. Check eligibility and game times in Sleeper.'
            add(pid, starters[pid]['name'], status, reason, issue.get('slot_lock_at'))
    if not rows:
        return ''
    deadline = 'First lock · ' + local_check_time(min(deadlines)) if deadlines else 'Confirm lock times in Sleeper'
    heading = 'Check your starters' if check['actions'] else 'Watch before kickoff'
    expiry = escape(min(expiries + deadlines))
    watch = (view.get('submitted') or {}).get('open_watch') or {}
    through = escape(watch.get('watch_until') or '')
    return (f'<div data-watch-until="{through}" data-checklist-until="{expiry}" data-verified="{escape(check["verified_at"])}">'
            f'<h3>{heading}</h3><p>{deadline}</p>' + ''.join(row for _, row in sorted(rows, key=lambda pair: pair[0]))
            + f'<a class="ux-primary-action" data-dtos-action="primary" href="{escape(view["checklist_href"])}">'
            f'Review Week {view["week"]} checklist</a></div>')


def recheck_lead(view):
    if not view or view.get('state') not in {'confirmed', 'pending'} or not view.get('checklist_href'):
        return ''
    watch = (view.get('submitted') or {}).get('open_watch')
    if not watch:
        return ''
    return (f'<div data-needs-recheck data-watch-until="{escape(watch.get("watch_until") or "")}" '
            f'data-verified="{escape(watch["verified_at"])}"><h3>{escape(watch["title"])}</h3>'
            f'<p>{escape(watch["reason"])}</p><a class="ux-primary-action" data-dtos-action="primary" '
            f'href="{escape(view["checklist_href"])}">Review Week {view["week"]} checklist</a></div>')


def value_panel(data, rid):
    from services.value_archive import history, measure, comparable

    league = data.get('league') or {}
    at = data.get('value_observed_at')
    rows = history(league['league_id'], league['season'], limit=7) if at and league.get('season') else []
    last = rows[-1] if rows and rows[-1]['at'] == at else None
    if last and last.get('generation') != (data.get('market_data') or {}).get('generation'):
        last = None
    total = measure(last, rid)
    body = '<small>A complete Neutral Market total isn’t verified yet. Check price coverage.</small>'
    if total is not None:
        body = f'<strong>{total:,}</strong> Neutral Market'
        series = [total]
        for a, b in reversed(list(zip(rows, rows[1:]))):
            if not comparable(a, b, rid):
                break
            series.insert(0, measure(a, rid))
        if len(series) > 1:
            delta = total - series[-2]
            direction = 'up' if delta > 0 else 'down' if delta < 0 else 'flat'
            body += f'<b class="hq-{direction}">{delta:+,} since last update</b>'
            if len(series) >= 3:
                low = min(series)
                spread = max(1, max(series) - low)
                points = ' '.join(f'{i*98/(len(series)-1):.1f},{22-20*(n-low)/spread:.1f}' for i, n in enumerate(series))
                numbers = ', '.join(map(str, series))
                body += (f'<svg role="img" aria-label="Consecutive observations, oldest first: {numbers}" viewBox="-2 0 102 25">'
                         f'<polyline points="{points}" fill="none" stroke="currentColor" stroke-width="2"/></svg>')
        for key in ('Players', 'Picks'):
            amount = measure(last, rid, key)
            if amount is not None:
                body += f'<small>{key} <b>{amount:,}</b></small>'
        body += f'<small>As of {escape(readable_time(at))}</small>'
    return ('<a class="hq-value" href="/front-offices/planning?view=value"><h2>Franchise Value ›</h2>'
            + body + '</a>')


def activity(rows, marks, highlighted):
    groups = []
    seen = set(highlighted)
    for row in sorted(rows, key=lambda r: -r['created_ms']):
        key = row['id']
        if key and key in seen:
            continue
        if key:
            seen.add(key)
        status = transaction_status(row['status'])
        done = status == 'complete'
        trade = row['type'] == 'trade'
        link = '/transactions'
        if key:
            link += '?q=' + quote(key, safe='')
            if trade and done:
                link = '/trades/history/' + quote(key, safe='')
        teams = ' ↔ '.join(marks.get(int(t['roster_id']), '') + escape(t['team_name']) for t in row['teams'])
        assets = []
        for asset in row['assets']:
            pid = asset['player_id']
            name = asset['label']
            if pid:
                icon = portrait(pid)
                info = ' · '.join(filter(None, (asset['position'], asset['nfl_team'])))
                if name == pid:
                    name, info = 'Player identity pending', ''
            else:
                icon = '<span class="hq-ticket">Pick</span>'
                info = 'Original · ' + (asset['original'] or 'Unconfirmed')
            src, dest = asset['source'], asset['destination']
            symbol, label, kind = '', '', ''
            if done:
                if src and dest:
                    symbol, label = '→', f'{src} → {dest}'
                elif dest:
                    symbol, kind, label = '+', 'up', 'Added' if len(row['teams']) == 1 else f'To {dest}'
                elif src:
                    symbol, kind, label = '−', 'down', 'Dropped' if len(row['teams']) == 1 else f'From {src}'
            info = ' · '.join(filter(None, (info, label)))
            assets.append(f'<span class="hq-asset"><b class="hq-{kind}">{symbol}</b>{icon}'
                          f'<span>{escape(name)}<small>{escape(info)}</small></span></span>')
        groups.append(f'<a class="hq-move" href="{link}"><strong>{teams}</strong>'
                      f'<small>{escape(row["type_label"])} · {escape(status.title() or "Status unknown")} · '
                      f'{escape(readable_time(row["timestamp"]))} ›</small>' + ''.join(assets) + '</a>')
        if len(groups) == 5:
            break
    more = ('<details><summary>More activity</summary>' + ''.join(groups[2:]) + '</details>') if len(groups) > 2 else ''
    if not rows:
        more = '<p>No moves in this feed. Check transaction coverage for missing weeks.</p>'
    return ('<section class="hq-feed"><h2>League Activity</h2>' + ''.join(groups[:2]) + more
            + '<a class="hq-all" href="/transactions">View league activity →</a></section>')


def comparisons(teams, directory, owner, marks):
    rows = []
    pending = 'This week’s lineup comparison is not ready. Current projections and player availability are needed.'
    common = {view.get('weekly_comparison') or pending for view in directory.values()} or {pending}
    if len(directory) < len(teams):
        common.add(pending)
    shared = next(iter(common)) if len(common) == 1 else ''
    if 'legal lineup is incomplete' in shared or any(view.get('weekly') for view in directory.values()):
        shared = ''
    recurring = {}
    for view in directory.values():
        if view.get('weekly'):
            _, _, qualification = (view.get('weekly_comparison') or '').partition('overall franchise quality.')
            if qualification:
                recurring[qualification] = recurring.get(qualification, 0) + 1
    maximum = max([1] + [view['weekly']['points'] for view in directory.values() if view.get('weekly')])
    for team in teams:
        rid = int(team['roster_id'])
        view = directory.get(rid) or {}
        facts = view.get('weekly')
        note = view.get('weekly_comparison') or pending
        score = '<small>Incomplete' if 'legal lineup is incomplete' in note else '<small>Pending'
        bar = ''
        if facts:
            points = facts['points']
            qualifier = 'Provisional · ' if facts['provisional'] else ''
            score = f'<small>{qualifier}#{facts["rank"]} of {facts["count"]} comparable · {facts["covered"]}/{facts["expected"]} slots'
            bar = (f'<b>{points:.2f}</b><meter min="0" max="{maximum}" value="{points}" aria-label="Projected points"></meter>'
                   if points >= 0 else f'<b>{points:.2f}</b>')
            for qualification, count in recurring.items():
                if count > 1 and note.endswith(qualification):
                    note = note.removesuffix(qualification) + ' See shared limits below.'
            note = note.replace('This compares analytical lineups, not submitted Sleeper starters or overall franchise quality.', '')
        name = escape(canonical_team_name(team))
        you = ' · You' if rid == owner else ''
        if shared:
            rows.append(f'<a class="hq-team" data-own="{int(bool(you))}" href="/teams/{rid}">'
                        f'{marks.get(rid, "")}{name}{you} <small>View team ›</small></a>')
            continue
        rows.append(f'<details class="hq-compare" data-own="{int(bool(you))}"><summary>{marks.get(rid, "")}'
                    f'<span>{name}{you}{score} · Details</small></span>{bar}</summary>'
                    f'<p><a href="/teams/{rid}">{name}</a>: {escape(note)}</p></details>')
    rows.extend(f'<p>Shared limit · {count} teams · {escape(note)}</p>' for note, count in recurring.items() if count > 1)
    if shared:
        rows.insert(0, f'<p>{escape(shared)}</p>')
    return (''.join(rows) + '<p>These are optimized weekly projections, separate from submitted Sleeper starters, '
            'standings and manager grades. Individual strengths are shown separately; DTOS does not yet calculate a validated overall team grade.</p>')
