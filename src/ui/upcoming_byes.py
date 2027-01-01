"""Compact disclosure for the prepared two-week bye outlook."""
from html import escape
from src.ui.club import portrait
from urllib.parse import parse_qsl, quote, urlencode, urlsplit


def _slot_name(slot):
    return 'Superflex' if slot in {'SUPER_FLEX', 'SF'} else slot.replace('_', ' ')


def _slots(slots):
    return escape(', '.join(map(_slot_name, slots)))


def _indexed_slot(slots, index):
    slot = slots[index]
    name = _slot_name(slot)
    if slots.count(slot) > 1:
        name += f' {slots[:index + 1].count(slot)}'
    return escape(name)


def _status_age(row):
    minutes = row.get('availability_age_minutes')
    if minutes is None:
        return 'The time of the Sleeper status check is unavailable.'
    if minutes < 1:
        age = 'less than a minute ago'
    else:
        count, unit = ((minutes // 1440, 'day') if minutes >= 1440 else
                       (minutes // 60, 'hour') if minutes >= 60 else (minutes, 'minute'))
        age = f"{count} {unit}{'s' if count != 1 else ''} ago"
    note = ' That check is stale.' if row.get('availability_freshness') == 'Stale' else ''
    return f'Sleeper player status checked {age}.{note}'


def _status_dependency(name, status):
    labels = {'ir': 'on injured reserve', 'pup': 'on PUP', 'out': 'out', 'inactive': 'inactive',
              'suspended': 'suspended', 'retired': 'retired', 'questionable': 'questionable', 'doubtful': 'doubtful'}
    if status in labels:
        return f'Sleeper listed {name} as {labels[status]} at the status check.'
    return f'{name} has unconfirmed availability.'


def upcoming_byes_panel(weeks, players, *, active, league_id=None, season=None, roster_id=None, format_='manual'):
    if not active:
        return ''
    if weeks is None:
        return ('<section class="thq-section" id="upcoming-byes"><h2>Upcoming bye weeks</h2>'
                '<p>Bye coverage is unavailable for this lineup. DTOS needs an upcoming week and a '
                'bye plan that matches your current starters and player statuses.</p></section>')
    if not weeks:
        return ('<section class="thq-section" id="upcoming-byes"><h2>Upcoming bye weeks</h2>'
                '<p>No upcoming weeks were included in the bye plan. Check the league schedule before ruling out a conflict.</p></section>')
    order = {'shortfall': 0, 'unknown': 1, 'conditional': 2, 'covered': 3, 'no_gap': 4}
    priority = sorted(weeks, key=lambda row: (order[row['state']], row['week']))
    names = {str(player['id']): escape(player.get('name') or 'Unnamed player') for player in players}

    def finding(row):
        positions = _slots(dict.fromkeys(row['slots'][index] for index, _ in row['bye_starters']))
        if row['state'] == 'shortfall':
            return f"Bye affects {positions}. This roster cannot fill every starting spot with its current eligible slots."
        if row['state'] == 'conditional':
            return f"Legal cover for the {positions} bye depends on player availability."
        if row['state'] == 'covered':
            return (f"A legal lineup change can cover the {positions} bye." if format_ == 'manual'
                    else f"Your roster has eligible cover for the {positions} bye.")
        if row['state'] == 'unknown':
            if positions:
                return f"Bye affects {positions}. The roster and schedule do not confirm full cover."
            return "Schedule or roster coverage is incomplete."
        return "No starters on bye."

    def detail(row):
        slots = row['slots']
        week = row['week']
        absent = dict(row['bye_starters'])
        movers = {index: (pid, prior) for index, pid, prior in row['moves']}
        outgoing = {prior: (index, pid) for index, pid, prior in row['moves'] if prior is not None}
        initial = row.get('starting_slots') or ()
        rows = []
        for index in sorted(absent.keys() | movers.keys()):
            destination = _indexed_slot(slots, index)
            if index in absent:
                pid = absent[index]
                before = (f'<p data-bye-starter="{escape(pid, quote=True)}" data-slot-index="{index}">'
                          f'<b>{names.get(pid, "Unnamed player")}</b><small>On bye</small></p>')
            elif index in outgoing:
                next_index, pid = outgoing[index]
                before = f'<p><b>{names.get(pid, "Unnamed player")}</b><small>Moves to {_indexed_slot(slots, next_index)}</small></p>'
            elif index < len(initial):
                previous = initial[index]
                before = (f'<p><b>{names.get(previous, "Unnamed player")}</b>'
                          f'<small>Previously at {destination}</small></p>' if previous else
                          '<p><b>Open slot</b><small>Previous assignment</small></p>')
            else:
                before = '<p><b>Previous assignment</b><small>Not shown in this plan</small></p>'
            if index in movers:
                pid, prior = movers[index]
                source = f' · from {_indexed_slot(slots, prior)}' if prior is not None else ''
                verb = 'Start at' if format_ == 'manual' else 'Eligible cover at'
                after = (f'<p data-bye-move="{escape(pid, quote=True)}" data-slot-index="{index}">'
                         f'<b>{names.get(pid, "Unnamed player")}</b><small>{verb} {destination}{source}</small></p>')
            else:
                after = ('<p><b>No replacement shown</b></p>' if row['state'] != 'unknown' else
                         '<p><b>Cover unconfirmed</b></p>')
            rows.append(f'<div class="thq-bye-move"><span class="thq-bye-slot">{destination}</span>'
                        f'{before}<span class="thq-bye-arrow" aria-hidden="true">→</span>{after}</div>')
        instruction = (
            ('<p class="thq-bye-warning">Use this lineup only if all its players are available.</p>'
             if row['state'] == 'conditional' else '')
            + ('<p>Make these changes together.</p>' if len(movers) > 1 else '<p>Make this change.</p>')
            if movers and format_ == 'manual' else ''
        )
        dependencies = ''.join(
            f'<li>{_status_dependency(names.get(pid, "Unnamed player"), status)}</li>'
            for pid, status in row['availability_dependencies']
        )
        vacancy = _slots(row['unfilled'])
        notes = (
            instruction
            + (f'<div class="thq-bye-moves" role="group" aria-label="Before and after by starting slot">{"".join(rows)}</div>' if rows else '')
            + (f'<p>{_status_age(row)}</p>' if movers else '')
            + (f'<ul>{dependencies}</ul>' if dependencies else '')
            + (f'<p class="thq-bye-warning">One legal fit leaves {vacancy} unfilled.</p>' if vacancy else '')
            + ('<p>A complete projected lineup is unavailable for this week.</p>'
               if not row['projection_ready'] else '')
        )
        pickup = ''
        if row['state'] == 'shortfall' and league_id and season and roster_id:
            query = urlencode(dict(bye_week=week, market_league=league_id, season=season, from_team=roster_id,
                                   availability='day_traders_free_agent'))
            needs = _slots(dict.fromkeys(row['unfilled']))
            pickup = (f'<a class="thq-action" id="bye-pickup-{week}" href="/market?{escape(query)}">'
                      f'Find Week {week} {needs} cover</a>')
        description = finding(row)
        affected = ''.join(f'<span class="bye-player">{portrait(pid)}<span>{_indexed_slot(slots, index)} · {names.get(pid, "Unnamed player")}</span></span>'
                           for index, pid in row['bye_starters'])
        return (f'<details class="thq-bye-week" name="team-bye-weeks" id="bye-week-{week}" data-nav-disclosure '
                f'data-bye-week="{week}" data-bye-state="{row["state"]}">'
                f'<summary><span><b>Week {week} bye plan</b><small>{description}</small>{affected}</span></summary>'
                f'<div class="thq-bye-content">{notes}'
                + ('<p class="thq-bye-warning">Recheck availability before kickoff. Set your lineup in Sleeper.</p>' if movers and format_ == 'manual' else '')
                + f'<div class="thq-bye-actions">{pickup}'
                f'<a class="thq-action" href="/matchups?week={week}">View Week {week} Matchups</a>'
                '</div></div></details>')

    return (
        '<section id="upcoming-byes"><h2 class="thq-tab-heading">Upcoming bye weeks</h2>'
        '<div id="bye-week-details">' + ''.join(map(detail, priority)) + '</div>'
        '<details><summary>Schedule and lineup evidence</summary>'
        '<p>This plan uses the latest prepared roster and NFL schedule. It shows who fits together under your league’s rules. '
        + {'manual': 'Check player availability again before setting your Sleeper lineup.',
           'automatic': 'Sleeper selects the scoring lineup from eligible players. Use this plan to check roster depth.',
           'unknown': 'Your league’s lineup format could not be confirmed. These are eligible coverage options.'}[format_]
        + '</p></details></section>'
    )


def _pickup_ir_note(evidence, roster_space, player_name):
    def name(player_id):
        roster_name = evidence.get('names', {}).get(player_id)
        return escape(str(roster_name)) if roster_name else player_name(player_id)

    blocked = evidence['blockers']
    note = ''
    if blocked:
        subject = ', '.join(name(player_id) for player_id in blocked)
        verb = 'is' if len(blocked) == 1 else 'are'
        note = (f'<p><strong>Sleeper IR blocker</strong> · {subject} {verb} no longer eligible for IR. '
                'Sleeper blocks adds and waiver claims until this is resolved.')
        if 'capacity' in roster_space:
            open_spots = roster_space['capacity'] - roster_space['active']
            remaining = open_spots - len(blocked)
            if remaining < 0:
                note += ' You would need to make room to move everyone out of IR and add this pickup.'
            elif remaining == 0:
                note += ' Moving out of IR would use the last open active spot. You would then need to make room for this pickup.'
            else:
                spots = 'spot' if remaining == 1 else 'spots'
                note += f' If moved to the active roster, {remaining} active {spots} would remain.'
        note += '</p>'
    if evidence['limits']:
        limits = ' and '.join(escape(reason) + (f' for {name(pid)}' if pid else '')
                              for reason, pid in evidence['limits'])
        note += f'<p><strong>IR eligibility unconfirmed</strong> · {limits}. Check Sleeper before adding.</p>'
    return note


def _drop_comparison(row, comparison, origin, name, space, ir):
    pickup = comparison['pickup']
    choices = comparison.get('choices') or {}
    selected = comparison['drop']
    note = comparison.get('note')
    html = '<section id="bye-drop-comparison" aria-label="Compare a drop"><h4>Compare a drop</h4>'
    if note:
        html += f'<p>{escape(note)}</p>'
    if not choices:
        return html + '</section>'
    query = parse_qsl(urlsplit(origin).query) + [('compare_pickup', pickup)]
    inputs = ''.join(f'<input type="hidden" name="{escape(key)}" value="{escape(value)}">' for key, value in query)
    options = ''.join(
        f'<option value="{escape(pid)}"{" selected" if pid == selected else ""}>{escape(label)}</option>'
        for pid, label in sorted(choices.items(), key=lambda pair: (pair[1].casefold(), pair[0]))
    )
    html += (
        '<form method="get" action="/market#bye-drop-comparison">'
        + inputs + '<p><label for="bye-compare-drop">Player to drop</label><br>'
        '<select id="bye-compare-drop" name="compare_drop" required style="max-width:100%">'
        '<option value="">Choose a player</option>' + options + '</select></p>'
        '<button type="submit">Preview add and drop</button></form>'
    )
    result = comparison.get('result')
    if not result:
        return html + '</section>'

    slots = row['slots']
    gap = _indexed_slot(slots, result['gap'])
    html += f'<h4>Add {name(pickup)} · Drop {escape(choices[selected])}</h4>'
    if result['lost_pickup_plan_player']:
        html += '<p>This drop removes a player from the pickup-only plan. The lineup below accounts for that drop.</p>'
    if result['original_filled']:
        html += f'<p><strong>{gap} gap filled in this plan.</strong></p>'
    elif result['incomplete']:
        html += f'<p><strong>Could not confirm cover for the original {gap} gap.</strong></p>'
    else:
        html += f'<p><strong>Original {gap} gap stays open.</strong></p>'
    if result['newly_open']:
        label = 'Could not confirm cover for previously filled slots' if result['incomplete'] else 'Newly uncovered'
        html += f'<p>{label} · {", ".join(_indexed_slot(slots, slot) for slot in result["newly_open"])}.</p>'
    other_open = set(result['open_slots']) - {result['gap'], *result['newly_open']}
    if other_open:
        html += f'<p>Other slots still open · {", ".join(_indexed_slot(slots, slot) for slot in sorted(other_open))}.</p>'
    if not result['open_slots']:
        html += '<p>All starting slots covered in this plan.</p>'
    if result['incomplete']:
        html += '<p>Missing schedule or eligibility information could change which slots can be filled.</p>'
    fresh = row['availability_freshness'] == 'Fresh'
    dependencies = [(pid, status) for _, pid, status in result['lineup'] if status != 'active']
    if dependencies or not fresh:
        html += '<p><strong>Conditional lineup.</strong> Recheck the players below before acting.</p>'
    if dependencies:
        html += '<ul>' + ''.join(f'<li>{_status_dependency(name(pid), status)}</li>' for pid, status in dependencies) + '</ul>'
    if not fresh:
        html += f'<p>{_status_age(row)}</p>'
    lineup = ''.join(f'<li>{_indexed_slot(slots, slot)} · {name(pid)}</li>' for slot, pid, _ in result['lineup'])
    html += f'<details><summary>See the proposed Week {row["week"]} lineup</summary><ul>{lineup}</ul></details>'

    limit = space['capacity']
    remaining = space['active'] + len(ir['blockers']) - limit
    html += f'<p><strong>After the swap</strong> · {space["active"]} of {limit} active spots used.</p>'
    if ir['blockers']:
        html += '<p>The IR blocker still needs to be resolved in Sleeper.</p>'
    if remaining > 0:
        spots = 'spot' if remaining == 1 else 'spots'
        subject = 'Returning the ineligible IR players to active spots' if ir['blockers'] else 'The active roster limit'
        html += f'<p>{subject} would still require {remaining} more active {spots}.</p>'
    value = comparison.get('market_value')
    price = f'{value:,.0f} / 1,000' if value is not None else 'A compatible prepared price is unavailable.'
    html += f'<p><strong>Outgoing player’s Market value</strong> · {price}</p>'
    return html + '</section>'


def bye_pickup_panel(row, ownership, *, origin, league_id, roster_id, roster_space, ir_evidence, comparison, format_='manual'):
    cards = []
    shortage = len(row['unfilled'])
    fresh = row['availability_freshness'] == 'Fresh'
    slots = row['slots']
    recorded = row['pickups']['candidates']
    space_detail = roster_space.get('reason')
    if space_detail:
        space = 'Could not confirm an open spot.'
    else:
        active, capacity = roster_space['active'], roster_space['capacity']
        space = ('Open active spot' if active < capacity else 'Make room before adding')
        space += f' · {active} of {capacity} active spots used.'
        space_detail = 'Roster space reflects this Sleeper snapshot. IR and taxi vacancies do not count as active spots.'

    def player_name(player_id):
        catalog = ownership.players.get(player_id) or {}
        return escape(str(catalog.get('full_name') or catalog.get('name') or player_id))

    ir_note = _pickup_ir_note(ir_evidence, roster_space, player_name)
    for candidate in recorded:
        pid = candidate['player_id']
        if 'dependencies' not in candidate or ownership.resolve(pid)['state'] != 'FREE_AGENT':
            continue
        name = player_name(pid)
        positions = _slots(candidate['positions'])
        slot, gap = _slot_name(candidate['slot']), _slot_name(candidate['gap'])
        fit = (f'Can fill one {gap} opening by starting at {slot} and moving eligible roster players.'
               if slot != gap else f'Can fill one {gap} opening.')
        points = candidate['points']
        projection = 'Sleeper projection unavailable.' if points is None else f'Sleeper projection: {points:.2f} pts.'
        if points is not None and candidate['projection_freshness'] in {'Aging', 'Stale'}:
            projection += f" Projection freshness: {candidate['projection_freshness'].lower()}."
        dependencies = candidate['dependencies']
        conditional = bool(dependencies) or not fresh
        moves = []
        for destination, player, prior in candidate['moves']:
            label = player_name(player)
            target = _indexed_slot(slots, destination)
            instruction = (f'Start {label} at {target}.' if prior is None else
                           f'Move {label} from {_indexed_slot(slots, prior)} to {target}.')
            if format_ != 'manual':
                instruction = f'{label} provides eligible cover at {target}.'
            moves.append(f'<li>{instruction}</li>')
        moved_players = {player for _, player, _ in candidate['moves']}
        notes = ''
        for destination, player, status in dependencies:
            label = player_name(player)
            stays = f'{label} stays at {_indexed_slot(slots, destination)}. ' if player not in moved_players else ''
            notes += f'<li>{stays}{_status_dependency(label, status)}</li>'
        if conditional:
            fit = f'Conditional cover for one {gap} opening. This plan depends on player availability.'
        if not fresh:
            status_limit = row['availability_freshness'].lower()
            moved = ', '.join(player_name(player) for _, player, _ in candidate['moves'])
            notes += f'<li>Player status check is {status_limit}. Recheck the lineup, including {moved}.</li>'
        href = '/players/' + quote(pid, safe='') + '?' + urlencode(
            dict(from_market=origin, market_league=league_id, front_office=roster_id))
        compare = ''
        if comparison.get('pickup') == pid:
            compare = _drop_comparison(row, comparison, origin, player_name, roster_space, ir_evidence)
        elif comparison.get('enabled'):
            url = origin + '&' + urlencode({'compare_pickup': pid}) + '#bye-drop-comparison'
            compare = f'<p><a class="ds-action" href="{escape(url)}">Compare a drop</a></p>'
        cards.append(f'<article class="card"><h3><a href="{escape(href)}">{name}</a></h3>'
                     f'<p>{positions} · Unrostered in this league</p><p>{fit} {projection}</p>'
                     + f'<p><strong>Roster space</strong> · {escape(space)}</p>'
                     + ir_note
                     + f'<details{" open" if conditional else ""}><summary>Lineup moves and availability</summary>'
                     + f'<ul>{"".join(moves)}{notes}</ul></details>' + compare + '</article>')
    has_cards = bool(cards)
    if not has_cards:
        reason = ('Lineup availability has not been prepared for this snapshot.'
                  if recorded and all('dependencies' not in candidate for candidate in recorded)
                  else 'No confirmed unrostered player has a supported lineup fit in the prepared evidence.')
        cards.append(f'<p>{reason}</p>')
    coverage = (f'This roster has {shortage} openings, so one pickup cannot fill them all.'
                if shortage > 1 else 'Each plan addresses one opening.')
    action_note = ('Verify who can play and whether waivers or locks apply in Sleeper. '
                   'Use Sleeper for all lineup changes, adds, drops, and claims.' if format_ == 'manual'
                   else 'Check player availability and waiver deadlines in Sleeper before adding or dropping a player.')
    return (f'<section id="bye-pickup-results" class="ux-section"><h2>Week {row["week"]} bye cover</h2>'
            f'<p>Unfilled slots: {_slots(row["unfilled"])}.</p>'
            + (f'<p>{coverage} {escape(space_detail)}</p>' if has_cards else '')
            + f'<p>These fits use the saved roster and NFL schedule. {action_note}</p>'
            + (f'<p>{escape(comparison["note"])}</p>' if comparison.get('note') and not comparison.get('pickup') else '')
            + f'<p>{_status_age(row)}</p><div class="market-grid">{"".join(cards)}</div>'
            '<p><a href="/market?availability=day_traders_free_agent">Browse all Market free agents</a></p></section>')
