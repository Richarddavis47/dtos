"""Decision context over admitted Trade results only. Never changes prices or qualification."""
from src.core.intelligence.decision_depth import cover
from src.core.intelligence import prepared_capacity
from services.trade_lineup_evidence import number


def phase_depth(context, side, week, phase, validated, raw):
    if validated['state'] != 'complete':
        return None
    entries = validated['entries']
    starters = {e['asset_id'] for e in entries}
    roster = context['rosters'][side][phase]
    if len(roster) != len(set(roster)) or len(roster) > 96:
        return None
    coverage = raw.get('coverage') or {}
    excluded = set(coverage.get('excluded_player_ids') or ()) | set(raw.get('known_bye_player_ids') or ())
    rows = context['weeks'][str(week)]['players']
    admitted = []
    uncertain_bench, unverified_bench = set(), set()
    for pid in roster:
        row = rows.get(pid) or {}
        if pid in excluded:
            continue
        if (pid not in starters and row.get('position') == 'QB' and
                (not row.get('compatible') or not number(row.get('canonical_projection'))
                 or row.get('availability') not in ('active', 'questionable', 'doubtful'))):
            unverified_bench.add(pid)
        if not row.get('compatible') or not number(row.get('canonical_projection')):
            continue
        # Projected starters may depend on a return. Bench insurance
        # requires active status even when the forecast includes points.
        if pid not in starters and row.get('availability') != 'active':
            if row.get('position') == 'QB' and row.get('availability') in ('questionable', 'doubtful'):
                uncertain_bench.add(pid)
            continue
        admitted.append(dict(id=pid, position=row.get('position'), fantasy_positions=row.get('fantasy_positions'),
                             projected_points=row['canonical_projection']))
    if not starters.issubset({p['id'] for p in admitted}):
        return None
    depth = cover(entries, admitted)
    if depth:
        # Private to this comparison. Keep projected roles separate from
        # active insurance and never give a conditional reserve points.
        pending = frozenset(pid for pid in starters if rows[pid].get('availability') != 'active')
        depth.update(conditional=bool(pending), conditional_starters=pending,
                     conditional_bench=frozenset(uncertain_bench),
                     unverified_bench=frozenset(unverified_bench))
    return depth


def _capacity_note(data, result, side, protected, context):
    cap = result['multi_horizon_impact']['sides'][side].get('roster_capacity') or {}
    shortage = cap.get('additional_spots_to_resolve')
    if not shortage:
        return None
    if side == 'partner':
        return f"They need {shortage} more active {'spot' if shortage == 1 else 'spots'}. Only they can decide how to make room."
    fallback = 'Make room first or test a different package. No release is assumed.'
    if not data or protected is None or not isinstance(data.get('players'), dict):
        return fallback
    from services.roster_space_planner import reserve_eligibility
    from src.core.intelligence import roster_capacity
    roster = context['rosters'][side]
    team = next((t for t in data['teams'] if str(t['roster_id']) == roster['roster_id']), None)
    if not team:
        return fallback
    capacity = prepared_capacity(data['league'], team)
    if (capacity['room'] is None or capacity['active'] != cap.get('pre_active_players')
            or capacity['limit'] != cap.get('configured_active_slots')):
        return fallback
    for role, (occupied, limit) in capacity['reserves'].items():
        if None in (occupied, limit) or occupied >= limit:
            continue
        for player in team['players']:
            pid = str(player['id'])
            if (player['roster_slot'] != 'Bench' or pid not in roster['post'] or
                    pid in protected or 'player:' + pid in protected or not player.get('name')):
                continue
            if any(pid == entry.get('asset_id')
                   for week in result['multi_horizon_impact']['sides'][side].get('weekly', {}).values()
                   for entry in ((week.get('post') or {}).get('optimal') or {}).get('entries', ())):
                continue
            if reserve_eligibility(data, pid, role)[0] == 'eligible':
                assignments = {str(p['id']): p['roster_slot'] for p in team['players']}
                assignments[pid] = role
                revised = roster_capacity(data['league'], (
                    (key, assignments.get(key, 'Bench')) for key in roster['post']))
                if (revised['room'] != 1 - shortage or revised['reserves'][role][0] is None
                        or revised['reserves'][role][0] > limit):
                    continue
                remaining = shortage - 1
                status = f'{remaining} more needed' if remaining else 'active limit met'
                return (f"Preview {player['name']} to {role} first. That frees one spot ({status}) "
                        "but removes a bench option. Recheck depth and evaluate again before trading.")
    return fallback


def _impact_lines(entries, depth, names, before):
    """One independent sensitivity per position. Never add these changes."""
    risks = {}
    for entry in entries:
        pid, pos = entry['asset_id'], entry['position']
        row = depth['effects'][pid]
        loss = row['loss']
        priority = (loss is None, loss or 0)
        if not names.get(pid) or (pos in risks and risks[pos][0] >= priority):
            continue
        add = names.get(row['entrant'])
        if loss is None:
            impact = 'no full projected lineup confirmed'
        elif not add:
            continue
        else:
            impact = f'{add} enters ({(-loss if round(loss, 2) else 0):+.2f} points)'
        original = before['effects'].get(pid)
        if original and original['loss'] != loss:
            impact += (f" vs {(-original['loss'] if round(original['loss'], 2) else 0):+.2f} before"
                       if original['loss'] is not None else " vs no full projected lineup before")
        risks[pos] = priority, f"Without {names[pid]}, {impact}."
    return [risks[pos][1] for pos in sorted(risks, key=lambda p: (p != 'QB', p))]


def decision_depth(result, view, data=None, protected=None, *, observations=None, profiles=None):
    context = result.get('lineup_detail_context')
    if not context or not result.get('multi_horizon_impact') or not (result.get('legality') or {}).get('ownership_and_identity_valid'):
        return {}
    names = context['identities']
    output = {}
    for side in ('active', 'partner'):
        subject = (result['multi_horizon_impact'].get('sides') or {}).get(side)
        if not subject:
            continue
        roster = context['rosters'][side]
        details = []
        alert = _capacity_note(data, result, side, protected, context)
        lost, uncertain, forced, byes = [], [], [], []
        qb_format = any(s in ('QB', 'SUPER_FLEX', 'SF') for s in context['required_slots'])
        periods = subject.get('horizons') or {}
        opening = (periods.get('current_week') or {}).get('weeks_requested') or []
        opening_qbs = set()
        for w, row in sorted(view['sides'][side].items()):
            weekly = subject['weekly'].get(w) or subject['weekly'].get(str(w))
            pre, post = (phase_depth(context, side, w, phase, row['phases'][phase], weekly[phase])
                         for phase in ('pre', 'post'))
            if not post or not pre:
                uncertain.append(w)
                if w in opening:
                    details.append(f"Week {w} · Check both starting lineups before relying on backup projections.")
                continue
            if profiles is not None:
                from services.trade_efficiency import record_week
                profiles.setdefault(side, {})[w] = record_week(
                    pre, post, weekly.get('delta'), context['weeks'][str(w)]['players'])
            if observations is not None and side == 'active':
                observations[w] = (pre, post, weekly.get('delta'))
            if pre['conditional'] or post['conditional']:
                uncertain.append(w)
            if qb_format:
                if w in opening:
                    opening_qbs.update(post['starting_qbs'])
                if len(pre['starting_qbs']) > len(post['starting_qbs']):
                    forced.append(w)
                for pid in weekly['post'].get('known_bye_player_ids', []):
                    if pid in roster['post'] and names.get(pid) and pid in opening_qbs:
                        byes.append(f"{names[pid]} (Week {w})")
            if qb_format and pre['quarterbacks'] and not post['quarterbacks'] and pre['starting_qbs'] and post['starting_qbs']:
                lost.append(w)
            if w not in opening:
                continue
            entries = row['phases']['post']['entries']
            rows = context['weeks'][str(w)]['players']
            for pid in sorted(set(roster['post']) - set(roster['pre'])):
                player = rows.get(pid) or {}
                if (names.get(pid) and player.get('compatible') and
                        (player.get('availability') != 'active' or not number(player.get('canonical_projection'))
                         or pid in weekly['post'].get('known_bye_player_ids', []))):
                    if pid in weekly['post'].get('known_bye_player_ids', []):
                        reason = 'on bye'
                    elif pid in {e['asset_id'] for e in entries}:
                        reason = 'lineup assumes participation'
                    else:
                        reason = 'listed out' if player.get('availability') == 'out' else 'no confirmed weekly cover'
                    details.append(f"Week {w} · {names[pid]} — {reason}. Future value is separate.")
            changes = [names[pid] for pid in row['entered'] if names.get(pid)]
            if changes:
                details.append(f"Week {w} · Entering the projected lineup: {', '.join(changes)}.")
            if qb_format:
                backups = post['quarterbacks']
                options = [f"{names[p]} ({rows[p]['canonical_projection']:.2f})" for p in backups[:2] if names.get(p)]
                details.append(f"Week {w} · QBs starting: {len(post['starting_qbs'])}. "
                               f"Projected QB backups: {len(pre['quarterbacks'])} → {len(backups)}."
                               + (' Next up: ' + ', '.join(options) + '.' if options else ''))
                if backups and rows[backups[0]]['canonical_projection'] <= 0:
                    details.append('No projected bench QB adds positive points. Check roles before relying on one.')
            details.extend(_impact_lines(entries, post, names, pre))
        if forced:
            details.insert(0, 'Fewer QBs in the best projected lineup for ' + ', '.join(f'Week {w}' for w in forced) + '.')
        if byes:
            details.append('Projected starters with upcoming byes: ' + ', '.join(byes) + '.')
        if lost:
            warning = 'Last projected bench QB lost in Week' + ('s ' if len(lost) > 1 else ' ') + ', '.join(map(str, lost)) + '.'
            if alert:
                details.insert(0, warning)
            else:
                alert = warning
        playoffs = periods.get('playoff_window') or {}
        if details and playoffs.get('availability') == 'complete' and number(playoffs.get('delta')) and playoffs['delta'] < 0:
            details.append(f"Projected playoff window: {playoffs['delta']:+.2f} points if competing.")
        if details and uncertain:
            details.append('Check availability and projection gaps for ' + ', '.join(f'Week {w}' for w in uncertain) + '.')
        if details or alert:
            output[side] = dict(alert=alert, lines=details)
            if lost:
                output[side]['lost_qb_weeks'] = lost
    return output
