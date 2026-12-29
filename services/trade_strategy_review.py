"""Decision guidance for displayed Trade offers. No valuation or second lineup solve."""
from collections import Counter
from decimal import Decimal
import json
import logging

from services.trade_lineup_evidence import number

_LOG = logging.getLogger(__name__)


def _map(value):
    return value if isinstance(value, dict) else {}


def _pick(key):
    return (isinstance(key, (list, tuple)) and len(key) == 3
            and all(type(n) is int and n > 0 for n in key))


def portfolio(record, league_id, roster_id, season, *, capacity=None, rookie_class=None, facts=None):
    """Only infer absence from the complete, reconciled, same-team inventory."""
    parts = _map(record).get('parts')
    if not isinstance(parts, (list, tuple)) or not 1 <= len(parts) <= 8:
        return []
    if not all(isinstance(part, str) and len(part) <= 1400 for part in parts):
        return []
    try:
        row = _map(json.loads(''.join(parts)))
    except (ValueError, RecursionError):
        return []
    if (row.get('complete') is not True or row.get('invalid') or not row.get('generation')
            or row.get('league') != league_id or row.get('roster') != roster_id
            or row.get('assessment_season') != season or type(season) is not int):
        return []
    years = row.get('seasons')
    if not isinstance(years, list) or not years or not all(type(y) is int for y in years):
        return []
    inventory = []
    for field in ('before', 'sent', 'received'):
        values = row.get(field)
        if not isinstance(values, list) or not all(_pick(k) and k[0] in years for k in values):
            return []
        keys = set(map(tuple, values))
        if len(keys) != len(values):
            return []
        inventory.append(keys)
    before, sent, received = inventory
    if not sent <= before or received & before or not (sent or received):
        return []
    after = (before - sent) | received
    notes = []
    for year in sorted({k[0] for k in sent | received}):
        old = [k for k in before if k[0] == year]
        new = [k for k in after if k[0] == year]
        firsts = sum(k[1] == 1 for k in old), sum(k[1] == 1 for k in new)
        if not new:
            notes.append(f'You would have no {year} picks left. Compare the return with keeping a way into that draft.')
        elif firsts[0] and not firsts[1]:
            notes.append(f'You give up your last {year} first. Check whether a later round would work instead.')
        else:
            notes.append(f'{year} picks: {len(old)} → {len(new)}. First round: {firsts[0]} → {firsts[1]}.')
    if len(after) > 1 and len({k[0] for k in after}) == 1:
        if facts is not None:
            facts['concentrated'] = True
        notes.append(f'All {len(after)} remaining picks in the recorded drafts fall in {min(after)[0]}.')
    if any(k[0] == rookie_class for k in received):
        limit = _map(capacity).get('configured_active_slots')
        used = _map(capacity).get('post_active_players')
        arrivals = sum(k[0] == rookie_class for k in after)
        if type(limit) is int and type(used) is int and 0 <= used <= limit:
            notes.append(f'{rookie_class} class · Picks held: {arrivals}. Open active spots after this deal: {limit - used}. '
                         'Picks use no space yet. Model the rookies you expect to keep in Roster Space Planner.')
    origins = Counter(k[2] for k in after)
    if len(origins) == 1 and len(after) > 1:
        origin = next(iter(origins))
        notes.append(f'All remaining picks trace to franchise #{origin}. Their future slots are uncertain.')
    return notes


def _class_year(data):
    from services.franchise_planning import draft_room
    try:
        return int(draft_room(data, None, include_rookies=False)['class_year'])
    except (KeyError, ValueError, TypeError, AttributeError, OverflowError) as exc:
        _LOG.warning('Trade rookie class omitted (%s)', type(exc).__name__)
        return None


def _schedule(data, active, partner):
    """Use admitted schedules only. Never match a team by display name."""
    from services.matchup_season import remaining_regular_opponents
    from services.playoff_readiness import playoff_week
    from src.core.intelligence.league_clock import saved_week
    from src.core.intelligence.season_calendar import ACTIVE_LEAGUE_STATES

    if (not _map(data.get('season_matchups')) or type(data.get('week')) is not int
            or _map(data.get('league')).get('status') not in ACTIVE_LEAGUE_STATES):
        return {}, set()
    teams = data.get('teams')
    if not isinstance(teams, (list, tuple)) or any(type(_map(t).get('roster_id')) is not int for t in teams):
        return {}, set()
    ids = {t['roster_id'] for t in teams}
    if len(ids) != len(teams) or not {active, partner} <= ids:
        return {}, set()
    try:
        if saved_week(data):
            return {}, set()
        matches = {w: 'scheduled' for w, rid in remaining_regular_opponents(data, active)['matches'].items()
                   if rid == partner and w >= data['week']}
        states = {r: playoff_week(data, r) or {} for r in (active, partner)}
    except (KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
        # Isolate only the optional schedule adapter. No roster or account data in logs.
        _LOG.warning('Trade schedule comparison omitted (%s)', type(exc).__name__)
        return {}, set()
    eliminated = {rid for rid, row in states.items() if row.get('state') == 'eliminated'}
    if (all(row.get('state') == 'confirmed' for row in states.values())
            and states[active]['week'] == states[partner]['week']
            and states[active].get('opponent_roster_id') == partner
            and states[partner].get('opponent_roster_id') == active):
        matches[states[active]['week']] = 'playoff'
    return matches, eliminated


def matchup(view, week, kind):
    totals = []
    for side in ('active', 'partner'):
        row = _map(_map(_map(view.get('sides')).get(side)).get(week))
        if row.get('state') not in ('supported', 'provisional'):
            return None
        phases = _map(row.get('phases'))
        for key in ('pre', 'post'):
            phase = _map(phases.get(key))
            if phase.get('state') != 'complete' or not number(phase.get('total')):
                return None
            totals.append(Decimal(str(phase['total'])))
    own, revised, other, theirs = totals
    before, after = own - other, revised - theirs
    change = after - before
    text = (f'Week {week} {kind} opponent · projected lineup margin {before:+.2f} → {after:+.2f}. '
            f'You {revised - own:+.2f}, they {theirs - other:+.2f}.')
    if before > 0 >= after:
        text += ' Your projected lead disappears. Compare keeping your lineup.'
    elif change < 0 and theirs > other:
        text += ' They gain more in this matchup. Check the longer-term return.'
    elif revised > own and theirs > other and after > 0:
        text += ' Both improve and you keep a projected edge.'
    if any(view['sides'][side][week].get('state') == 'provisional' for side in ('active', 'partner')):
        text += ' This assumes projected starters can play.'
    return text, before > 0 >= after


def _season_context(data, active, goal):
    """Compare completed record with scoring, never infer seeding or future wins."""
    from services.standings import standings_order
    league, teams = _map(data.get('league')), data.get('teams')
    settings = _map(league.get('settings'))
    games = settings.get('last_scored_leg')
    total = league.get('total_rosters', settings.get('num_teams'))
    if (goal not in ('REBUILD', 'WIN NOW') or league.get('status') != 'in_season' or type(games) is not int or not 0 < games < 19
            or type(data.get('week')) is not int or games >= data['week']
            or type(total) is not int or not 2 <= total <= 96
            or not isinstance(teams, (list, tuple)) or len(teams) != total
            or any(not number(_map(t).get('points_for')) for t in teams)):
        return
    order = standings_order(data)
    if active not in order['placements']:
        return
    team = next(t for t in teams if t['roster_id'] == active)
    wins, losses, ties = (team[k] for k in ('wins', 'losses', 'ties'))
    if wins + losses + ties != games:
        return
    points = team['points_for']
    above = sum(t['points_for'] > points for t in teams)
    below = sum(t['points_for'] < points for t in teams)
    if goal == 'REBUILD' and below > above:
        advice = 'Weigh the scoring you give up before selling a starter.'
    elif goal == 'WIN NOW' and above > below:
        advice = 'Look for a starting upgrade before spending picks.'
    else:
        return
    record = f'{wins}–{losses}' + (f'–{ties}' if ties else '')
    rank = ('tied for ' if above + below < total - 1 else '') + f'#{above + 1}'
    return f'You’re {record} and {rank} in points scored. {advice}'


def review(result, view, data, depth, admissions, *, facts=None):
    """Offer-specific trade-offs. Use the already qualified weekly and capital facts."""
    result, view, depth = _map(result), _map(view), _map(depth)
    inputs = _map(_map(result.get('provenance')).get('inputs'))
    active, partner = (inputs.get(k + '_roster_id') for k in ('active', 'partner'))
    league = _map(_map(data).get('league'))
    season = str(league.get('season') or '')
    if (not inputs.get('league_id') or inputs['league_id'] != str(league.get('league_id'))
            or not season.isascii() or not season.isdigit() or len(season) != 4
            or str(view.get('season')) != season or not view.get('projection_generation')
            or type(active) is not int or type(partner) is not int or active == partner
            or _map(result.get('legality')).get('ownership_and_identity_valid') is not True):
        return {}
    bound = _map(result.get('lineup_detail_context'))
    if view.get('league_id') != inputs['league_id']:
        return {}
    if not all(view.get(k) is not None and str(bound.get(k)) == str(view[k])
               for k in ('league_id', 'season', 'projection_generation', 'scoring_profile_id')):
        return {}
    fits = _map(_map(result.get('dimensions')).get('strategic_fit'))
    ours, theirs = _map(fits.get('active')), _map(fits.get('partner'))
    intent = _map(ours.get('manager_strategy'))
    goal = intent.get('strategy')
    window = _map(ours.get('competitive_window')).get('classification')
    contenders = ('Elite Contender', 'Contender', 'Playoff Team')
    notes, cautions = [], []
    from src.core.intelligence.trade_window import trade_window_reason
    closed = (league.get('status') == 'complete' or
              isinstance(league.get('settings'), dict) and trade_window_reason(league, data.get('week')))
    matches, eliminated = ({}, set()) if closed else _schedule(data, active, partner)
    if facts is not None:
        facts.update(current=not closed, eliminated=active in eliminated, contender=window in contenders)
    if closed:
        notes.append('Planning only. These lineup effects assume a hypothetical trade.')
    if active in eliminated:
        cautions.append('Your playoff run is over. Judge this for next season, even with a Win Now goal.'
                        if goal == 'WIN NOW' else 'Your playoff run is over. Weigh future value separately.')
    if not closed and intent.get('source') == 'explicit_manager' and active not in eliminated:
        season_context = _season_context(data, active, goal)
        if season_context:
            notes.append(season_context)
        if goal == 'REBUILD' and window in contenders:
            notes.append('Your roster projects as competitive. Rebuilding may cost a chance to compete now.')
        elif goal == 'WIN NOW' and window in ('Rebuilding', 'Full Rebuild'):
            notes.append('Your goal is to win now, but the roster assessment favors rebuilding. Protect future options.')
    for week, kind in sorted(matches.items()):
        comparison = matchup(view, week, kind)
        if comparison:
            text, reversal = comparison
            if facts is not None and reversal and week == data.get('week'):
                facts['reversal'] = text
            (cautions if reversal else notes).append(text)
    if _map(ours.get('future_capital')).get('sent'):
        notes.append('The picks you send cost future choices. Only players can change this week’s projected lineup.')
    for side, team in [('active', ours), ('partner', theirs)]:
        admitted = _map(_map(admissions).get(side))
        if (closed or team.get('projection_coverage_complete') is not True
                or admitted.get('identity_state') != 'compatible' or admitted.get('invalid_comparison') is not False):
            continue
        production = _map(team.get('production_evidence'))
        mean = admitted.get('mean_weekly_delta')
        capital = _map(team.get('future_capital'))
        gain = _map(capital.get('assessment')).get('meaningful_gain') is True
        playoff = _map(_map(admitted.get('horizons')).get('playoff_window'))
        delta = playoff.get('delta') if playoff.get('state') in ('supported', 'provisional') else None
        if side == 'partner':
            if partner not in eliminated and number(delta) and delta < 0:
                line = f'They lose {abs(delta):.2f} projected playoff points if competing.'
                if gain:
                    line += ' They gain draft value, but a pick cannot replace those points.'
                elif _map(theirs.get('competitive_window')).get('classification') in contenders:
                    line += ' Their roster looks competitive. Consider a playable replacement.'
                exposed = (_map(theirs.get('competitive_window')).get('classification') in contenders
                           or production.get('material_loss') is True)
                if facts is not None and not gain and _map(theirs.get('competitive_window')).get('classification') in contenders:
                    facts['partner_exposed'] = True
                (cautions if exposed else notes).append(line)
            elif gain and number(mean) and mean < 0:
                notes.append(f'They gain draft value at a cost of {abs(mean):.2f} points per week. Their priorities are unconfirmed.')
            continue
        if not number(mean):
            continue
        lost = _map(depth.get('active')).get('lost_qb_weeks')
        if lost and goal in ('RETOOL', 'WIN NOW'):
            cautions.append('Check a playable QB replacement before giving up your last projected backup.')
        if goal == 'RETOOL' and gain:
            if mean < 0:
                line = f'Retool · You gain draft value but give up {abs(mean):.2f} projected points per week.'
                if production.get('material_loss'):
                    line += ' Ask for a starter back if you want to compete this season.'
                notes.append(line)
            else:
                notes.append(f'Retool · You gain draft value and keep projected weekly scoring level or better ({mean:+.2f}).')
        if goal == 'REBUILD' and gain and mean < 0:
            line = f'Rebuild trade-off · draft value costs {abs(mean):.2f} projected points per week.'
            if lost:
                line += ' Negotiate for QB cover if you still need it.'
            elif production.get('material_loss'):
                line += ' Compare a return with a proven player before committing.'
            (cautions if lost or production.get('material_loss') else notes).append(line)
        if capital.get('sent') and goal in ('WIN NOW', 'RETOOL') and active not in eliminated:
            if number(delta) and delta > 0:
                notes.append(f'For the draft cost, your lineup gains {delta:.2f} projected playoff points if competing.')
            elif production.get('material_gain') is False:
                notes.append('No substantial weekly gain is established. Compare keeping your picks.')
        if capital.get('received'):
            notes.append('Incoming picks provide future choices. They cannot cover a starter this week.')
            years = [p.get('year') for p in capital['received'] if isinstance(p, dict)] if isinstance(
                capital['received'], (list, tuple)) else []
            if goal in ('REBUILD', 'RETOOL') and years and len(years) == len(capital['received']) and all(
                    type(y) is int for y in years):
                if min(years) > int(season) + 1:
                    notes.append(f'The first incoming pick is in {min(years)}. If you need help sooner, compare an earlier pick or a player.')
    rookie_class = _class_year(data) if _map(ours.get('future_capital')).get('received') else None
    inventory = portfolio(result.get('draft_capital_record'), inputs['league_id'], active, int(season),
                          capacity=ours.get('roster_capacity'), rookie_class=rookie_class, facts=facts)
    return {'lead': cautions[0] if cautions else None, 'lines': (cautions[1:] + inventory + notes)[:10],
            'inventory': bool(inventory)}
