"""Read-only planning over the currently prepared Sleeper league."""

from collections import Counter
from math import isfinite

from services.franchise_planning import draft_room
from services.franchise_value import signature
from services.offseason_plan import pending_draft_arrival
from services.scenario_planner import Preview, market_key, price
from src.core.accounts.scenarios import Conflict
from src.core.intelligence.league_clock import saved_week
from src.core.intelligence.scenario_impact import reserve_check
from src.core.intelligence.trade_window import planning_window
from src.core.projection_intelligence.sleeper_provider import freshness_state
from src.core.intelligence import lineup_eligible_positions, prepared_capacity, roster_capacity
from src.core.valuation.calibration import cached_market_facts

PATH = '/front-offices/roster-space'
MAX_MOVES = 12


def reserve_eligibility(data, player_id, role):
    league = data['league']
    rules = league.get('settings') or {}
    player = (data.get('players') or {}).get(player_id) or {}
    if saved_week(data) or freshness_state(data.get('players_fetched_at')) != 'Fresh':
        return 'unknown', 'Update the league before counting on a reserve move.'
    if role == 'IR':
        problem = reserve_check(league, 'player:' + player_id, player, data.get('players_fetched_at'))
        return ('ineligible' if problem == 'This player does not qualify for injured reserve.' else 'unknown',
                problem) if problem else ('eligible', 'Sleeper lists an injury designation your league allows.')
    if str(player.get('player_id', player_id)) != player_id:
        return 'unknown', 'The player’s Sleeper record could not be matched.'
    years, allowed, deadline = (rules.get(name)
                                for name in ('taxi_years', 'taxi_allow_vets', 'taxi_deadline'))
    experience = player.get('years_exp')
    if type(experience) is not int or experience < 0 or type(years) is not int or years < 0:
        return 'unknown', 'Sleeper has not confirmed the experience limit or this player’s experience.'
    if experience and (type(allowed) not in (int, bool) or allowed not in (0, 1)):
        return 'unknown', 'Check whether this league allows veterans on taxi.'
    if experience > years or (experience and not allowed):
        return 'ineligible', 'The player exceeds this league’s taxi experience rules.'
    week = data.get('week')
    if type(deadline) is not int or not 1 <= deadline <= 18 or type(week) is not int or not 1 <= week <= 18:
        return 'unknown', 'Check the taxi deadline in Sleeper before relying on this move.'
    if league.get('status') not in ('in_season', 'post_season'):
        return 'unknown', 'Confirm when taxi assignments open for this season in Sleeper.'
    if week >= deadline:
        return 'expired', f'The taxi cutoff is Week {deadline}.'
    return 'eligible', f'The player is within the taxi experience limit and before Week {deadline}.'


def own_picks(team, year):
    """Only exact, unique picks held by this team in the selected upcoming class."""
    found = {}
    duplicate = set()
    for row in (team.get('picks_owned') or ())[:1024]:
        if (str(row.get('year', row.get('season'))) != str(year)
                or str(row.get('season', year)) != str(year)
                or str(row.get('current_owner_id')) != str(team['roster_id'])):
            continue
        rnd, original = row.get('round'), row.get('original_roster_id')
        if type(rnd) is not int or type(original) is not int or min(rnd, original) < 1:
            continue
        key = f'{year}-R{rnd}-{original}'
        if key in found:
            duplicate.add(key)
        found[key] = f'{year} Round {rnd} · {row.get("original_team") or "Original franchise #" + str(original)}'
    return {key: label for key, label in found.items() if key not in duplicate}


def current(data, team, protected, binding):
    league = data['league']
    slots = prepared_capacity(league, team)
    roster = {str(p['id']): p for p in team['players']} if slots['active'] is not None else {}
    draft = draft_room(data, None, include_rookies=False)
    pending = pending_draft_arrival(data, team['roster_id'], draft,
                                    {'player:' + pid for pid in roster}) if slots['active'] is not None else None
    future = own_picks(team, draft['class_year'])
    can_move = slots['room'] is not None and not saved_week(data)
    eligibility = {
        pid: {role: reserve_eligibility(data, pid, role) for role in ('IR', 'Taxi')}
        for pid in roster
    }
    basis = signature([binding, league.get('season'), slots, data.get('week'),
                       data.get('roster_observed_ms'), data.get('players_fetched_at'),
                       roster, future, pending, can_move, eligibility, sorted(protected),
                       planning_window(league, data.get('week'))])
    return dict(slots=slots, roster=roster, class_year=draft['class_year'], future=future, pending=pending, eligibility=eligibility,
                pending_row=draft['picks'][-1] if pending else None, basis=basis, can_move=can_move)


def space_message(room):
    if room is None:
        return 'Sleeper’s active limit or player assignments could not be confirmed.'
    if room < 0:
        return f'{-room} over the configured active limit'
    if room == 0:
        return 'Full roster · no active overflow'
    return f'{room} open active ' + ('spot' if room == 1 else 'spots')


def roster_counts(assets, league):
    return roster_capacity(league, ((key, row['role']) for key, row in assets.items()
                                    if key.startswith('player:')))


def prepared_preview(data, rid, reader, custom=None):
    try:
        return Preview(data, rid, reader, custom, include_pool=True)
    except ValueError as exc:
        if isinstance(exc, Conflict):
            raise
        raise Conflict('Sleeper’s prepared rosters could not be reconciled for this preview.') from exc


def preview(data, rid, model, protected, moves, reader, custom=None):
    if not model['can_move'] or not 0 < len(moves) <= MAX_MOVES:
        raise Conflict('Update your league before previewing moves, or remove an earlier move.')
    sim = prepared_preview(data, rid, reader, custom)
    original = sim.teams[sim.rid]['assets'].copy()
    before = sim.projection(sim.rid, sim.week)
    picks = set()
    spent = set()
    steps = []
    partners = {}
    offer = None
    for move in moves:
        action, *ids = move
        assets = sim.teams[sim.rid]['assets']
        if action == 'pick' and len(ids) == 1:
            pid = ids[0]
            if pid not in model['future'] or pid in picks or market_key(pid) in spent:
                raise Conflict('Choose a different exact pick your team still holds.')
            picks.add(pid)
            steps.append('Plan an active spot for ' + model['future'][pid])
            continue
        if action == 'trade' and len(ids) == 2:
            give, get = [side.split(',') for side in ids]
            other = {sim.held.get(market_key(pid)) for pid in get}
            if len(other) != 1 or None in other:
                raise Conflict('Choose incoming players from a single franchise.')
            change = dict(kind=action, give=list(map(market_key, give)),
                          get=list(map(market_key, get)), other=other.pop())
            if len(moves) == 1 and set(give).isdisjoint(get):
                offer = dict(active_roster_id=int(rid), partner_roster_id=int(change['other']),
                             assets_sent=give, assets_received=get)
            peer = next(row for row in data['teams'] if str(row['roster_id']) == change['other'])
            initial = prepared_capacity(sim.league, peer)
            if initial['room'] is None:
                raise Conflict('Check both teams’ assignments before modeling a trade.')
            if change['other'] not in partners:
                partners[change['other']] = (peer.get('team_name') or 'Trade partner', initial,
                                             sim.projection(change['other'], sim.week))
        elif len(ids) == 1 and action in {'add', 'drop', 'activate', 'ir', 'taxi'}:
            if action == 'add' and ids[0] == str((model.get('pending_row') or {}).get('player_id')):
                raise Conflict('This drafted player is already included in the planned arrivals.')
            key = 'player:' + ids[0]
            change = dict(kind=action, give=[] if action == 'add' else [key],
                          get=[key] if action == 'add' else [])
        else:
            raise Conflict('Choose a listed planning action.')
        if action in {'drop', 'trade'} and set(change['give']) & protected:
            raise Conflict('A protected player cannot be removed from this plan.')
        if action in {'ir', 'taxi'}:
            role = 'IR' if action == 'ir' else 'Taxi'
            status, reason = reserve_eligibility(data, ids[0], role)
            if status != 'eligible':
                raise Conflict(reason)
            steps.append(sim.apply(change, verified_taxi=role == 'Taxi')['label'])
        else:
            steps.append(sim.apply(change)['label'])
            if action == 'trade':
                spent.update(change['give'])
                spent.difference_update(change['get'])
                picks = {pick for pick in picks if market_key(pick) not in spent}
    assets = sim.teams[sim.rid]['assets']
    after = sim.projection(sim.rid, sim.week)
    capacity = roster_counts(assets, sim.league)
    gone, joined = original.keys() - assets.keys(), assets.keys() - original.keys()
    lost = price([original[key] for key in sorted(gone)])
    gained = price([assets[key] for key in sorted(joined)])
    custom_lost = [custom.get(key) for key in gone] if custom is not None else [None]
    custom_gained = [custom.get(key) for key in joined] if custom is not None else [None]
    custom_change = (sum(custom_gained) - sum(custom_lost)
                     if None not in custom_lost + custom_gained else None)
    changed_teams = []
    for team_id, (name, previous, earlier_lineup) in partners.items():
        updated = roster_counts(sim.teams[team_id]['assets'], sim.league)
        later_lineup = sim.projection(team_id, sim.week)
        prior_points = (earlier_lineup or {}).get('points')
        next_points = (later_lineup or {}).get('points')
        changed_teams.append((name, previous['active'], updated,
                              next_points - prior_points if None not in (prior_points, next_points) else None))
    # Render subsequent choices from the same simulated assignments as the totals.
    roles = {key[7:]: (a['name'], a['role']) for key, a in assets.items() if key.startswith('player:')}
    return dict(capacity=capacity, retained=len(picks), steps=steps, before=before, after=after,
                roles=roles, planned_picks=sorted(picks), spent=sorted(spent), received=sorted(joined),
                removed=[original[k]['name'] for k in sorted(gone)],
                added=[assets[k]['name'] for k in sorted(joined)],
                depth=(depth(sim, original, before), depth(sim, assets, after)),
                market=None if None in (lost, gained) else gained - lost,
                custom=custom_change, partners=changed_teams, offer=offer)


def depth(sim, assets, lineup):
    """Count unique eligible alternatives by position outside the projected starters."""
    if not lineup or lineup.get('points') is None:
        return None
    starters = set(lineup['starter_ids'])
    pool = set(lineup.get('eligible_ids', ()))
    counts = Counter()
    for key, a in assets.items():
        if not key.startswith('player:') or a['role'] in ('IR', 'Taxi') or key[7:] in starters or key[7:] not in pool:
            continue
        row = sim.lookup(key[7:])
        for pos in lineup_eligible_positions(row):
            counts[pos] += 1
    return dict(counts)


def advice(data, model, protected, reader, rid, custom=None):
    """Find one confirmed reserve move first, or options to investigate in Trade."""
    needed = (model['pending'] or 0) - (model['slots']['room'] or 0)
    if not model['can_move'] or needed <= 0:
        return [], []
    reserve = []
    for pid, p in model['roster'].items():
        if p['roster_slot'] != 'Bench' or pid in protected or 'player:' + pid in protected:
            continue
        for role, (count, limit) in model['slots']['reserves'].items():
            if (role == 'IR' and None not in (count, limit) and count < limit
                    and model['eligibility'][pid][role][0] == 'eligible'):
                reserve.append((p, role))
    if reserve or reader is None:
        return reserve[:3], []
    sim = prepared_preview(data, rid, reader)
    first = sim.projection(sim.rid, sim.week)
    if not first or first.get('points') is None:
        return [], []
    assets = sim.teams[sim.rid]['assets']
    coverage = depth(sim, assets, first)
    eligible = [p for pid, p in model['roster'].items() if p['roster_slot'] == 'Bench'
                and 'player:' + pid not in protected and pid not in first['starter_ids']
                and pid in first.get('eligible_ids', ())
                and 'QB' not in lineup_eligible_positions(sim.lookup(pid))
                and type(sim.lookup(pid).get('years_exp')) is int and sim.lookup(pid)['years_exp'] >= 2
                and lineup_eligible_positions(sim.lookup(pid))
                and all(coverage.get(pos, 0) > 1 for pos in lineup_eligible_positions(sim.lookup(pid)))]
    # Depth has particular scoring value in Best Ball. Avoid universal rank/cut
    # claims and keep the explicit preview available with the full lineup.
    if (data['league'].get('settings') or {}).get('best_ball') == 1:
        return [], []
    facts = cached_market_facts(data.get('market_data') or {}, [str(p['id']) for p in eligible])
    priced = [p for p in eligible if facts.get(str(p['id'])) and facts[str(p['id'])].value is not None]
    values = custom if custom is not None else {'player:' + pid: f.value for pid, f in facts.items()}
    candidates = [p for p in priced if type(values.get('player:' + str(p['id']))) in (int, float)
                  and isfinite(values['player:' + str(p['id'])])]
    candidates.sort(key=lambda p: (values['player:' + str(p['id'])], str(p['id'])))
    return [], candidates[:2]
