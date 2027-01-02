"""Read-only franchise summaries over the same pinned lineup and roster."""
from html import escape

from src.ui.club import portrait
from src.ui.customer_experience import plain_reason


def rank_key(players, ranks):
    rank = next((ranks[str(p['id'])] for p in players if str(p['id']) in ranks), None)
    if not rank:
        return '<small>Season ranks need comparable completed scores.</small>'
    return (f'<small>* Season points · partial player pool · {escape(rank.season)} through Week {rank.through}</small>')


def availability(player, status, projection, projected):
    evidence = projection or {}
    note = evidence.get('participation_note')
    label = evidence.get('participation_label')
    raw = str(status or '').casefold()
    absent = raw in {'ir', 'pup', 'out', 'inactive', 'injured reserve', 'nfi', 'suspended', 'retired'}
    if label == 'On bye':
        status = f'{status} · Bye' if absent or raw in {'questionable', 'doubtful'} else 'Bye'
        note = None
    elif label and absent and note and note.lower().startswith(f'listed {raw} at preparation'):
        note = None
    elif label:
        note = note or label
    elif not projected and raw == 'active':
        note = evidence.get('gap_label') or 'No projection this week'
    if player.get('roster_slot') == 'Starter' and (absent or label):
        note = 'Check submitted starter' + (f' · {note}' if note else '')
    return status, (f'<p class="player-participation-note">{escape(plain_reason(note))}</p>' if note else '')


def outlook(week, stats, total):
    qualifier = ' · Provisional' if stats['provisional'] else ''
    return (f'<section class="thq-lineup-headline"><h2>Starting lineup outlook</h2>'
            f'<p>Week {int(week)} · DTOS optimal lineup{qualifier}</p>'
            f'<div class="team-facts"><span><b>{stats["points"]:.2f}</b>projected points</span>'
            f'<span><b>{stats["covered"]}/{stats["expected"]}</b>slots</span>'
            f'<span><b>#{stats["rank"]}</b>team rank</span></div>'
            f'<small>{stats["count"]} comparable teams ({total} total) · <a href="#team-lineup">Submitted lineup ›</a></small>'
            '</section>')


def replacements(diagnostic, players, locked):
    """Show who enters the modeled lineup, not necessarily the same slot."""
    from src.ui.intelligence_presentation import lineup_slot_label
    people = {str(p.get('id') or p.get('player_id')): p for p in players}
    if not (diagnostic.get('evidence') or {}).get('calculation_supported'):
        return ''

    def identity(pid, name):
        p = people.get(pid) or {}
        status = str(p.get('availability_status') or p.get('injury_status') or p.get('status') or '')
        fields = [p.get('position'), status if status.lower() != 'active' else '', 'Locked' if pid in locked else '']
        return (f'<span>{portrait(pid)}<strong>{escape(str(name))}</strong>'
                f'<small>{escape(" · ".join(filter(None, fields)))}</small></span>')

    rows = []
    for pid in diagnostic.get('starting_ids') or ():
        scenario = (diagnostic.get('remove_one') or {}).get(pid) or {}
        if pid not in people:
            continue
        loss = scenario.get('lineup_loss')
        who = people[pid].get('name') or people[pid].get('full_name') or 'Unnamed starter'
        ids = scenario.get('replacement_ids') or ()
        incoming = ''.join(identity(ids[i] if i < len(ids) else '', name)
                           for i, name in enumerate(scenario.get('replacement_names') or ()))
        if not incoming:
            incoming = '<span>No verified replacement</span>'
        change = f'{-loss if round(loss, 2) else 0:+.2f} projected' if loss is not None else 'Impact unknown'
        moves = ''.join(f'<li>{escape(str((people.get(key) or {}).get("name") or "Player"))} · '
                        f'{escape(lineup_slot_label(before))} → {escape(lineup_slot_label(after))}</li>'
                        for key, before, after in scenario.get('linked_moves') or ())
        link = f'<details><summary>Linked slots · {len(scenario["linked_moves"])}</summary><ul>{moves}</ul></details>' if moves else ''
        if 'replacement_ids' not in scenario:
            link = '<small>Slot changes unverified</small>'
        warnings = []
        if pid in locked or any(pid in locked for pid in ids):
            warnings.append('Locked player · hypothetical only')
        if not scenario.get('preserves_disjoint_reserve'):
            warnings.append('Check reserve cover')
        warning = ' · '.join(warnings)
        rows.append((loss if loss is not None else float('inf'),
                     f'<div class="absence"><div>{identity(pid, who)}<b>→</b>{incoming}</div>'
                     f'<strong>{change}</strong><small>{warning}</small>{link}</div>'))
    return ('<div class="team-depth"><div><span>If absent</span><span>Modeled replacement</span></div>'
            + '<p class="muted">Tests depth in a hypothetical lineup. Use the lineup review for available moves.</p>'
            + ''.join(t for _, t in sorted(rows, key=lambda r: -r[0])) + '</div>') if rows else ''


def moves(event, view):
    rid = str(view['team']['roster_id'])
    parties = ''.join((view.get('marks') or {}).get(int(t['roster_id']), '') + escape(t.get('team_name') or '')
                      for t in event.get('teams', ()) if str(t.get('roster_id')) != rid)
    rows = []
    for asset in event['assets']:
        direction = ''
        if event.get('status') == 'complete':
            src, dst = (str(asset.get(key)) == rid for key in ('source_id', 'destination_id'))
            if src != dst:
                direction = '<b class="take">+</b>' if dst else '<b class="give">−</b>'
        image = portrait(asset['player_id']) if asset.get('player_id') else ''
        label = str(asset['label'])
        if asset.get('original'):
            label += ' · From ' + str(asset['original'])
        if asset.get('player_id'):
            label += ' · ' + ' '.join(str(asset[k]) for k in ('position', 'nfl_team') if asset.get(k))
        rows.append(f'<span class="team-move">{direction}{image}{escape(label)}</span>')
    return (f'<span class="team-move">↔ {parties}</span>' if parties else '') + (''.join(rows) or ' · No asset detail available')
