"""A final, one-way franchise check over eligible, source-bound trades.

Keep the original bilateral inputs and prices intact. Never add a potential
absence to the ordinary forecast or add overlapping production windows.
"""
from __future__ import annotations

import logging

from services.trade_depth import decision_depth
from services.trade_lineup_detail import bind_lineup_details, lineup_detail_view
from services.trade_lineup_evidence import completed_lineup_admissions, number
from services.trade_search_policy import ELIGIBLE, classify
from services.trade_strategy_review import review

VERSION = "franchise_v1"
_LOG = logging.getLogger(__name__)


def _decision(label, reason, step, *, partner=False, condition=False):
    return dict(version=VERSION, headline=label, reason=reason, next_step=step,
                withhold=not condition, partner=partner)


def _comparable(pre, post, delta):
    # An attributed lineup is evidence for the scenario in which the
    # starters play. An unattributed caveat cannot be localized safely.
    return number(delta) and all(not p['conditional'] or bool(p.get('conditional_starters')) for p in (pre, post))


def _assumption(pre, post):
    if any(set(p['starting_qbs']).intersection(p.get('conditional_starters', ())) for p in (pre, post)):
        return ' This assumes the projected QBs play.'
    if pre['conditional'] or post['conditional']:
        return ' This assumes the projected starters play.'
    return ''


def _exposure(observations, incoming):
    """Compare the same retained starter missing in the same week on both rosters."""
    uncovered, displaced, reversals, successors = [], [], [], []
    for week, (pre, post, delta) in sorted(observations.items()):
        if not _comparable(pre, post, delta):
            continue
        previous, current = set(pre['starting_qbs']), set(post['starting_qbs'])
        if (current & incoming) - set(post.get('conditional_starters', ())):
            successors.append(week)
        if previous and len(previous) > len(current):
            displaced.append(week)
        if not (previous and current and pre['quarterbacks'] and not post['quarterbacks']):
            continue
        uncovered.append(week)
        for pid in sorted(previous & current):
            before, after = pre['effects'][pid]['loss'], post['effects'][pid]['loss']
            # Compare regret in the two supported states without assigning injury odds.
            # Withhold only if the loss versus holding in the absence scenario
            # is at least the full healthy-lineup benefit. Smaller reversals
            # still lose the last backup and must retain the coverage caution.
            if number(before) and number(after) and delta > 0 and after - before - delta >= delta:
                reversals.append((week, pid, delta, after - before))
    return uncovered, displaced, reversals, successors


def _succession(observations, context, incoming, outgoing):
    """Benchmark a new QB against actual internal options, not a generic position cutoff."""
    leaving = {a.asset_id.removeprefix('player:'): a for a in outgoing if a.position == 'QB'}
    below_reserve, possible_reserve, starter_level = {}, {}, []
    for week, (pre, post, delta) in sorted(observations.items()):
        starters = set(pre['starting_qbs'])
        after = set(post['starting_qbs'])
        sent = starters & leaving.keys()
        if not sent or not _comparable(pre, post, delta):
            continue
        # A repeated same-role comparison requires a single, identified change.
        if len(sent) != 1 or len(after & incoming.keys()) != 1 or not (after & starters):
            starter_level.append(None)
            continue
        pid = next(iter(after & incoming.keys()))
        retained = after & starters
        scores = context['weeks'][str(week)]['players']
        points = scores[pid]['canonical_projection']
        reserve = pre['quarterbacks']
        if reserve and not post['quarterbacks']:
            backup = scores[reserve[0]]['canonical_projection']
            if points <= backup:
                below_reserve[week] = (points, backup)
        elif not reserve and not post['quarterbacks'] and pre.get('conditional_bench'):
            # Compare in the plays scenario only. This reserve is never
            # admitted as healthy cover in the absence calculation.
            potential = max(scores[k]['canonical_projection'] for k in pre['conditional_bench'])
            if points <= potential:
                possible_reserve[week] = (points, potential)
        old, new = leaving[next(iter(sent))], incoming[pid]
        as_strong = points >= min(scores[k]['canonical_projection'] for k in retained)
        younger = number(old.age) and number(new.age) and 0 < new.age < old.age
        available = pid not in post.get('conditional_starters', ())
        starter_level.append(pid if as_strong and younger and available else None)
    repeated = len(starter_level) > 1 and None not in starter_level and len(set(starter_level)) == 1
    return dict(below_reserve=below_reserve, possible_reserve=possible_reserve, proven_role=repeated)


def _vacated_role(weeks, outgoing, incoming):
    """Check actual starts lost, including a bye elsewhere in the schedule.

    Only compare complete legal lineups. A provisional total can still show
    who starts in the projected scenario. A player who only enters on other
    dates cannot restore the specific starts that were surrendered.
    """
    if len(weeks) < 2 or len(outgoing) != 1 or outgoing[0].position not in ('RB', 'WR', 'TE'):
        return None
    player = outgoing[0].asset_id.removeprefix('player:')
    lost = 0
    for row in weeks.values():
        if row.get('state') not in ('supported', 'provisional'):
            return None
        if any((row.get('phases', {}).get(phase) or {}).get('state') != 'complete'
               for phase in ('pre', 'post')):
            return None
        if player not in row['left']:
            continue
        if incoming.keys() & set(row['entered']):
            return None
        lost += 1
    if lost >= 2:
        return outgoing[0].position
    return None


def assess(ours, theirs, slots, observations, incoming, names, facts, season):
    """Use the existing materiality, league slots and admitted matchup comparisons."""
    goal = (ours.get('manager_strategy') or {}).get('strategy')
    production = ours['production_evidence']
    mean = production['mean_weekly_delta']
    multi = sum(s in ('QB', 'SF', 'SUPER_FLEX', 'SUPERFLEX') for s in slots) > 1
    lost, fewer, reversals, successors = _exposure(observations, incoming)
    competing = facts.get('contender') and not facts.get('eliminated')
    capital = ours.get('future_capital') or {}
    picks = capital.get('received') or ()
    known = picks and all(type(p.get('round')) is int and p['round'] > 0
                          and type(p.get('year')) is int and p['year'] >= season for p in picks)
    premium = known and any(p['round'] == 1 for p in picks)
    distant = known and min(p['year'] for p in picks) > season + 1
    # A projected backup loss alone cannot veto a sale. Require a material
    # production loss too, plus evidence that the return leaves a specific hole.
    if goal == 'REBUILD' and production.get('material_loss') and number(mean) and mean < 0 and known:
        cost = f'You give up {abs(mean):.2f} projected points per week.'
        if multi and (lost or fewer) and facts.get('sells_qb') and not premium:
            below = facts.get('below_reserve') or {}
            uncovered = sorted(set(lost + fewer).difference(successors))
            week = min(below) if below else min(uncovered or lost + fewer)
            scenario_cost = cost + _assumption(*observations[week][:2])
            risk = ('you lose your last projected backup QB' if week in lost
                    else 'your best lineup uses fewer QBs')
            if below:
                new, backup = below[week]
                return _decision('HOLD YOUR QB', f'{scenario_cost} In Week {week} the incoming QB projects for '
                                 f'{new:.2f} against {backup:.2f} from your current backup. You lose that safety net.',
                                 'Ask for a stronger starter or keep a playable backup.')
            if (week not in successors or (not facts.get('younger_starter') and competing)
                    or (not facts.get('proven_role') and all(p['round'] > 2 for p in picks))):
                return _decision('HOLD YOUR QB', f'{scenario_cost} In Week {week} {risk}. '
                                 'The picks leave that gap open.',
                                 'Keep your QB unless you can secure reliable cover or a stronger draft return.')
        if multi and facts.get('sells_qb') and not premium and not facts.get('proven_role'):
            # A missing projection cannot establish the lost reserve's value.
            # Withhold endorsement only for a material sale with no proven
            # succession or premium return and a specific unresolved loss.
            for week, (pre, post, delta) in sorted(observations.items()):
                if (_comparable(pre, post, delta) and not pre['quarterbacks'] and not post['quarterbacks']
                        and pre['starting_qbs'] and post['starting_qbs']
                        and pre.get('unverified_bench', frozenset()).difference(post.get('unverified_bench', ()))):
                    return _decision('HOLD YOUR QB', f'{cost} Week {week} has incomplete evidence for a QB '
                                     'leaving your bench. No active backup is confirmed after the trade.',
                                     'Check the missing projection or status and secure cover before selling.')
            # The only possible backup may itself be questionable. Do not
            # count it as active cover or treat its uncertainty as a benefit.
            for week, (pre, post, delta) in sorted(observations.items()):
                if (_comparable(pre, post, delta) and not pre['quarterbacks'] and not post['quarterbacks']
                        and pre['starting_qbs'] and post['starting_qbs']
                        and pre.get('conditional_bench') and not post.get('conditional_bench')
                        and (week in facts.get('possible_reserve', {}) or week not in successors
                             or all(p['round'] > 2 for p in picks))):
                    if week in facts.get('possible_reserve', {}):
                        new, backup = facts['possible_reserve'][week]
                        return _decision('HOLD YOUR QB', f'{cost} If your backup plays in Week {week}, '
                                         f'he projects for {backup:.2f} against {new:.2f} from the incoming QB. '
                                         'You would have no projected backup left.',
                                         'Check availability and ask for a stronger replacement before selling.')
                    return _decision('HOLD YOUR QB', f'{cost} Week {week} already depends on uncertain QB cover. '
                                     'After the deal there is no projected backup.',
                                     'Secure another playable QB or ask for a stronger return before selling.')
        if facts.get('vacated_role') and not premium:
            return _decision('NEGOTIATE FOR MORE',
                             f"{cost} Your {facts['vacated_role']} is projected to start in multiple weeks. "
                             "No incoming player projects to start in those same weeks and no first comes back.",
                             "Ask for a projected starter or stronger draft capital before selling.")
        if competing and not facts.get('younger_starter') and (distant or not premium):
            why = (f'The first pick arrives in {min(p["year"] for p in picks)}.' if distant
                   else 'No first-round pick comes back.')
            return _decision('NEGOTIATE FOR MORE', f'{cost} Your roster can still compete. {why}',
                             'For this rebuild, ask for a younger starter or an earlier first before selling.')
    if facts.get('reversal') and not facts.get('eliminated'):
        return _decision('CHECK THE TIMING', facts['reversal'],
                         'Wait until after this matchup if the deadline allows. Act sooner only if the longer-term return justifies losing the edge.')
    if reversals and goal in ('WIN NOW', 'RETOOL') and not facts.get('eliminated'):
        week, pid, improvement, cost = reversals[0]
        scenario = ' This gain assumes the starters play.' if _assumption(*observations[week][:2]) else ''
        return _decision('PROTECT YOUR QB DEPTH',
                         f'Week {week} projects a gain of {improvement:.2f} points.{scenario} '
                         f'Without {names.get(pid) or "your starter"}, '
                         f'the extra {cost:.2f}-point cost would erase that gain.',
                         'Keep your backup or secure another playable QB before committing.')
    if facts.get('partner_exposed') and theirs['production_evidence'].get('material_loss'):
        return _decision('REWORK THEIR RETURN',
                         'Their competitive roster loses weekly and playoff production without a meaningful draft gain.',
                         'Offer a playable replacement only if you keep your own benefit. Otherwise hold.', partner=True)
    if lost or fewer:
        return _decision('CHECK QB COVER',
                         f'Week {min(lost + fewer)} weakens projected QB coverage.'
                         + _assumption(*observations[min(lost + fewer)][:2]),
                         'Check the remaining QB options before sending. Picks cannot cover this week.', condition=True)
    if facts.get('concentrated') and distant and production.get('material_loss'):
        return _decision('CHECK PICK TIMING', 'The return delays access and concentrates your draft options.',
                         'Compare an earlier pick before accepting the weekly loss.', condition=True)
    return None


def protect(data, result, proposal, reader, inputs):
    """Use a temporary pinned view only for trades that could actually surface."""
    if classify(result) not in ELIGIBLE or result.get('legal') is not True:
        return
    temp = dict(result, provenance=dict(result['provenance'], inputs=inputs))
    try:
        bind_lineup_details(data, temp, reader, proposal)
        admissions = completed_lineup_admissions(temp)
        if any(a['identity_state'] != 'compatible' or a['invalid_comparison'] for a in admissions.values()):
            return
        view = lineup_detail_view(temp, admissions=admissions)
        facts, observations = {}, {}
        profiles = {}
        depth = decision_depth(temp, view, observations=observations, profiles=profiles)
        review(temp, view, data, depth, admissions, facts=facts)
        if not facts.get('current'):
            return
        fits = result['dimensions']['strategic_fit']
        if not all(fits[k].get('projection_coverage_complete') is True for k in ('active', 'partner')):
            return
        outgoing = [a for a in proposal.assets_sent if a.kind == 'player']
        incoming = {a.asset_id.removeprefix('player:'): a for a in proposal.assets_received if a.kind == 'player'}
        facts['vacated_role'] = _vacated_role(view['sides']['active'], outgoing, incoming)
        facts['sells_qb'] = any(a.position == 'QB' for a in outgoing)
        # Age alone never establishes a succession path. Require a player
        # entering the projected lineup in the same role as a departing starter.
        context = temp['lineup_detail_context']
        facts['younger_starter'] = any(
            a.position == b.position and number(a.age) and number(b.age) and 0 < b.age < a.age
            for week, w in view['sides']['active'].items() if w.get('state') == 'supported'
            for a in outgoing if a.asset_id.removeprefix('player:') in w['left']
            for pid, b in incoming.items() if pid in w['entered']
            and context['weeks'][str(week)]['players'][pid].get('availability') == 'active')
        if facts['sells_qb'] and fits['active']['production_evidence'].get('material_loss'):
            facts.update(_succession(observations, context, incoming, outgoing))
        decision = assess(fits['active'], fits['partner'], context['required_slots'], observations,
                          set(incoming), context['identities'], facts, int(view['season']))
        if not decision or not decision['withhold']:
            from services.trade_efficiency import conditional_cover
            reason = conditional_cover(profiles.get('active', {}), context['identities'],
                                       context['required_slots'], (fits['active'].get('manager_strategy') or {}).get('strategy'),
                                       facts.get('eliminated'))
            if reason:
                decision = _decision('SECURE QB COVER FIRST', reason,
                                     'Confirm availability and find a playable backup. Keep your QB if that leaves you exposed.',
                                     condition=True)
    except (KeyError, IndexError, TypeError, ValueError, AttributeError) as exc:
        _LOG.warning('Optional franchise comparison omitted (%s)', type(exc).__name__)
        return
    if not decision:
        return depth, context, profiles
    result['franchise_decision'] = dict(decision, original=result['recommendation'])
    if decision['withhold']:
        result.update(recommendation=decision['headline'], generated_trade_eligible=False,
                      dominant_reason=decision['reason'], major_drawback=decision['reason'],
                      why_you_would_do_it=decision['reason'])
    return depth, context, profiles
