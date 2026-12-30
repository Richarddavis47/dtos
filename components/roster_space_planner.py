"""Phone-first HTML for the roster space preview."""

import json
from html import escape
from urllib.parse import quote, urlencode

from services.roster_space_planner import MAX_MOVES, PATH, space_message
from services.scenario_planner import market_key


def e(value):
    return escape(str(value))


def link(path, label):
    return f'<a class="btn" href="{e(path)}">{e(label)}</a>'


def options(rows):
    return ''.join(f'<option value="{e(key)}">{e(label)}</option>' for key, label in rows)


def address(model, moves, mode):
    return PATH + '?' + urlencode([('basis', model['basis']), ('mode', mode),
                                   *[('move', ':'.join(move)) for move in moves]])


def capacity_meter(used, limit):
    if type(used) is not int or type(limit) is not int or limit < 1 or used < 0:
        return ''
    return f'<meter aria-hidden="true" min="0" max="{limit}" value="{min(used, limit)}"></meter>'


def counts(cap):
    def count(n):
        return 'not confirmed' if n is None else str(n)
    return (
        f'<p>Active players <strong>{count(cap["active"])}</strong> of <strong>{count(cap["limit"])}</strong>'
        f' · {count(cap["starters"])} starter slots · {count(cap["bench"])} bench slots</p>'
        + capacity_meter(cap["active"], cap["limit"])
        + '<dl class="roster-space-counts">' + ''.join(
            f'<div><dt>{name}</dt><dd>' + (
                f'{used} of {limit}' if used is not None and limit is not None else
                f'{used} assigned · limit needs confirmation' if used is not None else
                f'Assignments need confirmation · {limit} slots' if limit is not None else
                'Limit and assignments need confirmation'
            ) + '</dd>' + capacity_meter(used, limit) + '</div>'
            for name, (used, limit) in cap['reserves'].items()
        ) + '</dl>'
    )


def insurance(row):
    if not row.get('insurance'):
        return ''
    lines = []
    for player, entrant, loss in row['insurance']:
        replacement = f'{e(entrant)} enters ({(-loss if round(loss, 2) else 0):+.2f} points)' if entrant else 'no full projected lineup confirmed'
        lines.append(f'<li>Without {e(player)}, {replacement}.</li>')
    return ('<details><summary>If one projected starter sits</summary>'
            '<p>Separate examples using available projections and legal slot changes.</p><ul>'
            + ''.join(lines) + '</ul></details>')


def points(result):
    first, next_row = result['before'], result['after']
    if not first or not next_row or any(r.get('points') is None for r in (first, next_row)):
        lines = []
        for heading, row in (('Before', first), ('After', next_row)):
            if not row:
                continue
            if row.get('points') is not None:
                text = f"{row['points']:.2f} projected points"
            elif row.get('count'):
                count = row['count']
                names = ', '.join(row['missing'])
                text = (f"Check projections or eligibility for {count} "
                        + ('player' if count == 1 else 'players') + (f" including {names}" if names else ''))
            else:
                text = 'A full eligible lineup could not be confirmed.'
            lines.append(f'<p>{heading} · Week {row["week"]} · {e(text)}</p>' + insurance(row))
        return '<p>Comparing projected points requires complete projections and eligible starters before and after.</p>' + ''.join(lines)
    before, after = result['depth']
    positions = sorted(before.keys() | after.keys())
    changes = [f'{e(pos)} options {before.get(pos, 0)} → {after.get(pos, 0)}' for pos in positions
               if before.get(pos, 0) != after.get(pos, 0)]
    teams = ''.join(
        f'<h3>{heading}</h3><ul>' + ''.join(f'<li>{e(slot)} · {e(name)} · {pts:.2f}</li>'
                                            for slot, name, pts in row['starters']) + '</ul>' + insurance(row)
        for heading, row in (('Before', first), ('After', next_row))
    )
    return (f'<p>Week {first["week"]} best projected lineup '
            f'{first["points"]:.2f} → {next_row["points"]:.2f} '
            f'({next_row["points"] - first["points"]:+.2f} points)</p>'
            f'<details><summary>Projected starters and backup options</summary>{teams}'
            '<p>Each projected lineup uses distinct starters. Players with multiple eligible '
            'positions may appear in more than one backup count.</p>'
            + (f'<p>{" · ".join(changes)}</p>' if changes else '<p>Backup counts by position are unchanged.</p>')
            + '<p>Your submitted lineup stays as it is.</p></details>')


def render(model, team, season, goal, window, picks, moves, mode, custom_ready, result,
           warning, reserve, shop, peers, add_target=None, *, trade_picks=None, binding=None):
    cap = model['slots']
    rid = team['roster_id']
    heading = (f'<p>{e(team.get("team_name") or "Your franchise")} · {season}'
               f'{(" · " + e(goal.title())) if goal else ""}</p>')
    pending = model['pending']
    if pending:
        pid = str(model['pending_row']['player_id'])
        arrival = f'<p>One confirmed draft selection is newer than the last roster update. Allow one active spot until Sleeper shows the assignment. <a href="/players/{quote(pid, safe="")}">See the player</a>.</p>'
    elif pending == 0:
        arrival = '<p>The latest selection has no outstanding arrival for this roster.</p>'
    else:
        arrival = '<p>No recent draft arrival could be confirmed.</p>'
    body = (
        '<section class="card"><h2>' + e(space_message(cap['room'])) + '</h2>'
        + counts(cap) + arrival +
        '<p>Future picks use space only in a preview. IR and taxi players stay in their current spots until you model an activation.</p>'
        '<details><summary>Other roster rules</summary><p>Check Sleeper for commissioner exceptions, changes to the '
        'roster limit and any additional roster designations. Those changes are outside this preview.</p></details></section>'
    )
    if warning:
        body += f'<p class="card" role="alert">{e(warning)} {link(PATH, "Start with the current roster")}</p>'
    needed = (pending or 0) - (cap['room'] or 0)
    if result:
        proposed = result['capacity']
        unnamed = result['retained'] + (pending or 0)
        projected = proposed['room'] - unnamed if proposed['room'] is not None else None
        listing = ''
        if projected is None:
            note = 'Check active assignments in Sleeper before relying on this preview.'
        elif projected < 0:
            note = 'The plan still needs room. Check eligible reserve moves or preview a consolidation.'
        else:
            note = 'Your planned players fit. Check the lineup and backup options before acting.'
    elif reserve:
        note = 'Check these eligible moves first. Each uses an available reserve spot, so preview them one at a time.'
        listing = ''.join(f'<li>{e(p["name"])} → {e(role)}</li>' for p, role in reserve)
    elif shop:
        note = ('Consider shopping one of these bench players. The current projection uses other starters '
                'and there are multiple backups at each eligible position. Check both teams before making an offer.')
        listing = ''.join(f'<li>{link("/trades/shop?"+urlencode(dict(front_office=rid, asset_id=p["id"])), "Shop " + p["name"])}</li>' for p in shop)
    else:
        listing = ''
        note = ('Check eligibility in Sleeper or compare a consolidation trade. There is no release suggestion supported by this evidence.'
                if needed > 0 else 'Preview a draft or reserve move before committing an active spot.')
    body += f'<section class="card"><h2>What to do next</h2><p>{e(note)}</p>'
    body += f'<ul>{listing}</ul>' if listing else ''
    body += f'<p>{e(window[1])}</p>{link(f"/trades/calculator?front_office={rid}", "Evaluate a consolidation")}</section>'
    if result:
        arrivals = 'draft arrival' if unnamed == 1 else 'draft arrivals'
        later = (f'<p>Includes {unnamed} {arrivals} in the active count. '
                 f'Before arrivals · {e(space_message(proposed["room"]))}.</p>' if unnamed else '')
        projected_counts = dict(proposed, active=proposed['active'] + unnamed) if projected is not None else proposed
        movement = ' · '.join(label + ' ' + e(', '.join(names)) for label, names in
                              [('Added', result['added']), ('Removed', result['removed'])] if names)
        partners = ''.join(f'<li>{e(team_name)} · {before} → {after["active"]} active · {e(space_message(after["room"]))}'
                           + (f' · {delta:+.2f} projected starter points</li>' if delta is not None
                              else ' · Their projected lineup change needs complete evidence.</li>')
                           for team_name, before, after, delta in result['partners'])
        labels = ''.join(f'<li>{e(step)}</li>' for step in result['steps'])
        prices = ''.join(f'<p>{label} change · {value:+g}</p>' if value is not None
                         else f'<p>Some {label} prices could not be confirmed.</p>'
                         for label, value in [('Neutral Market', result['market'])]
                         + ([('Custom DTOS', result['custom'])] if mode == 'custom' else []))
        handoff = ''
        if result['offer'] and binding:
            terms = e(json.dumps(result['offer'] | {'roster_plan_binding': binding, 'valuation_mode': mode, 'goal': goal}))
            handoff = (f'<p>Loading this offer replaces your editable Trade draft in this tab.</p>'
                       f'<button type="button" class="btn" data-trade-destination="calculator" '
                       f'data-trade-proposal="{terms}">Load this offer into Calculator</button>'
                       '<script src="/static/js/eastern-time.js" defer></script><script defer src="/static/js/trade_workspace.js"></script>')
        current = body
        body = (
            '<section class="card" id="roster-preview"><h2>Preview · ' + e(space_message(projected)) + '</h2>'
            + counts(projected_counts) + later
            + (f'<p>{movement}</p>' if movement else '')
            + ('<ul>' + partners + '</ul>' if partners else '')
            + prices + points(result) + handoff
            + '<details><summary>Planned moves</summary><ol>' + labels + '</ol></details>'
            + '<div class="space-actions">' + link(address(model, moves[:-1], mode), 'Undo last move')
            + link(PATH, 'Reset preview') + '</div>'
            + '</section>'
        )
        body += current
    if model['can_move'] and len(moves) < MAX_MOVES:
        planned = result['planned_picks'] if result else ()
        spent = result['spent'] if result else ()
        slots = result['capacity'] if result else cap
        roles = (result['roles'] if result else
                 {pid: (p.get('name'), p['roster_slot']) for pid, p in model['roster'].items()})
        move_options = [('pick:' + key, 'Plan for ' + label) for key, label in picks.items()
                        if key not in planned and market_key(key) not in spent]
        own = []
        for pid, (label, slot) in roles.items():
            name = label or 'Player name missing'
            if slot in ('IR', 'Taxi'):
                move_options.append(('activate:' + pid, 'Activate ' + name))
            for role, op in [('IR', 'ir'), ('Taxi', 'taxi')]:
                used, limit = slots['reserves'][role]
                if (slot != role and None not in (used, limit) and used < limit
                        and model['eligibility'].get(pid, {}).get(role, ('unknown',))[0] == 'eligible'):
                    move_options.append((op + ':' + pid, 'Move ' + name + ' to ' + role))
            if not model['roster'].get(pid, {}).get('space_protected'):
                move_options.append(('drop:' + pid, 'Preview without ' + name))
                own.append((pid, name))
        if add_target and add_target[0] not in roles:
            move_options.insert(0, ('add:' + add_target[0], 'Add ' + add_target[1]))
        hidden = f'<input type="hidden" name="basis" value="{model["basis"]}">' + ''.join(
            f'<input type="hidden" name="move" value="{e(":".join(m))}">' for m in moves)
        own.extend((key, label) for key, label in (trade_picks or {}).items() if market_key(key) not in spent)
        if result:
            peers = [(key, label) for key, label in peers if key not in roles and market_key(key) not in result['received']]
        mode_setting = ('<label>Prices <select name="mode">'
                        '<option value="neutral">Neutral Market</option>'
                        f'<option value="custom" {"selected" if mode == "custom" else ""}>Custom DTOS</option>'
                        '</select></label>') if custom_ready else ''
        body += '<section class="card"><h2>Try a move</h2><p>Preview only. You can undo each move or reset the plan.</p>'
        body += (f'<p>Plan rookie spots for the <strong>{e(model["class_year"])} draft</strong> only. '
                 'Later picks can be traded in a preview without taking up roster space.</p>')
        if move_options:
            body += (f'<form action="{PATH}" class="space-form">{hidden}<label>Move or selection '
                     f'<select name="append" required>{options(move_options)}</select></label>{mode_setting}'
                     '<button type="submit" class="btn">Preview move</button></form>')
        if own and peers:
            body += (f'<details><summary>Model a trade for space</summary><form action="{PATH}" class="space-form">{hidden}'
                     f'<label>Send <select name="give" required><option value="">Choose asset</option>{options(own)}</select></label>'
                     f'<label>Also send <select name="give"><option value="">No second asset</option>{options(own)}</select></label>'
                     f'<label>Receive <select name="get" required><option value="">Choose asset</option>{options(peers)}</select></label>'
                     f'{mode_setting}<button type="submit" class="btn">Preview roster effects</button>'
                     '<p>This preview counts roster spots. Evaluate both teams in Trade Center before offering a package.</p>'
                     '</form></details>')
        body += '</section>'
    body += '<details class="card"><summary>Check reserve eligibility and protected players</summary><ul>'
    for pid, p in model['roster'].items():
        lines = [f'{role} · {reason}' for role, (_, reason) in model['eligibility'][pid].items()
                 if cap['reserves'][role][1]]
        if p.get('space_protected'):
            lines.append('Protected in your saved preferences.')
        if lines:
            body += f'<li>{e(p.get("name") or "Player name missing")} · {e(" ".join(lines))}</li>'
    body += f'</ul>{link("/front-offices/planning?view=plan#offseason-roster", "Review saved protections")}</details>'
    return ('<style>.roster-space{max-width:56rem;margin:0 auto;overflow-wrap:anywhere}'
            '.roster-space-counts{display:flex;flex-wrap:wrap;gap:1rem}.roster-space dd{margin:0}'
            '.space-actions{display:flex;flex-wrap:wrap;gap:8px}'
            '.roster-space .card{margin-block:12px}.space-form{display:grid;gap:10px;margin-block:12px}'
            '.space-form output:not([hidden]){display:block;min-width:0;white-space:normal;overflow-wrap:anywhere;font-size:.95rem}'
            '.roster-space :is(select,summary,.btn){scroll-margin-block:72px 104px}'
            '.roster-space :focus-visible{outline:2px solid currentColor;outline-offset:3px}'
            '.space-form label{min-width:0}.space-form select{display:block;width:100%;min-height:44px;white-space:normal}'
            '.roster-space .btn,.roster-space summary{min-height:44px;align-content:center;white-space:normal}'
            '</style><div class="roster-space">' + heading + body + '</div>' + _SELECTIONS)


_SELECTIONS = """<script>
/* Native pickers truncate selected text on phones. Keep the full choice
   beside the control, including after the browser restores form state. */
(() => {
  const refresh = [];
  document.querySelectorAll('.space-form select:not([name="mode"])').forEach((select, index) => {
    const output = document.createElement('output');
    output.id = 'space-choice-' + index;
    select.setAttribute('aria-describedby', output.id);
    select.closest('label').after(output);
    const show = () => {
      const choice = select.value ? select.selectedOptions[0].textContent : '';
      if (output.textContent !== choice) output.textContent = choice;
      output.hidden = !choice;
    };
    select.addEventListener('change', show);
    refresh.push(show);
    show();
  });
  window.addEventListener('pageshow', () => requestAnimationFrame(() => refresh.forEach(show => show())));
})();
</script>"""
