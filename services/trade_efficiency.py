"""Compare admitted terms from one bounded search. No new solves or prices."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import logging

from src.platform.trade_execution import trade_checkpoint
from services.trade_lineup_evidence import number
from services.trade_search_policy import classify, package_identity_order

LOG = logging.getLogger(__name__)
VERSION = 'offer_terms_v1'


def record_week(pre, post, delta, players):
    """Use the same completed legal assignments for insurance and scoring."""
    if not number(delta):
        return None
    retained = set(pre['starting_qbs']).intersection(post['starting_qbs'])
    costs = {}
    for pid in sorted(retained):
        a, b = ((s.get('effects', {}).get(pid) or {}).get('loss') for s in (pre, post))
        if number(a) and number(b) and (players.get(pid) or {}).get('availability') == 'active':
            costs[pid] = b - a
    return dict(delta=delta, conditional=pre['conditional'] or post['conditional'],
                lost=bool(pre['quarterbacks'] and not post['quarterbacks'] and retained),
                starters=tuple(sorted(post['starting_qbs'])), backups=len(post['quarterbacks']),
                costs=costs)


def conditional_cover(weeks, names, slots, goal, eliminated):
    """A conditional lineup can justify negotiation, never a predicted injury."""
    if (eliminated or goal not in ('WIN NOW', 'RETOOL')
            or sum(s in ('QB', 'SF', 'SUPER_FLEX', 'SUPERFLEX') for s in slots) < 2):
        return
    for week, row in sorted(weeks.items()):
        if not row or not row['lost'] or not row['conditional'] or row['delta'] <= 0:
            continue
        for pid, cost in row['costs'].items():
            # Same reversal test as the firm guard, with a conditional outcome.
            gain = row['delta']
            if cost - gain >= gain:
                return (f"Week {week} assumes the starters play. You gain {gain:.2f} points, "
                        f"but without {names.get(pid) or 'your QB'} you would trail your current "
                        f"roster by {cost - gain:.2f} points.")


@dataclass(frozen=True)
class Terms:
    row: dict
    scope: tuple
    sent: frozenset
    received: frozenset
    players: tuple
    picks: tuple
    price: float
    market: float
    incoming: float
    active: tuple
    partner: tuple
    cover: tuple
    custom: bool


def _price(evidence, side):
    value = (evidence.get(side) or {}).get('total')
    if evidence.get('availability') != 'full' or not number(value) or value <= 0:
        raise ValueError('missing price')
    return value


def _terms(row, profiles, preferences):
    e, p = row['evaluation'], row['proposal']
    provenance = e['provenance']
    binding = provenance['inputs']
    weeks = profiles.get(provenance['evaluation_id'])
    if not weeks or not binding.get('projection_generation') or not binding.get('league_id'):
        return
    plan = e.get('franchise_decision') or {}
    timed = plan.get('headline') == 'CHECK THE TIMING' and plan.get('withhold')
    if not timed and (classify(e) != 'CREDIBLE RECOMMENDATION' or not e.get('generated_trade_eligible')):
        return
    if (e.get('draft_capital_record') or {}).get('invalid'):
        return
    if not e.get('legal') or e['legality']['execution_status'] != 'NO IDENTIFIED OWNERSHIP OR CAPACITY BLOCKER':
        return
    sent, received = (frozenset(p[x]) for x in ('assets_sent', 'assets_received'))
    if not sent or not received or sent & received:
        return
    if len(sent) != len(p['assets_sent']) or len(received) != len(p['assets_received']):
        return
    offer = row['proposal_presentation']['send']
    if {a['asset_id'] for a in offer} != sent:
        return
    players, picks = [], []
    for a in offer:
        if a['kind'] == 'player':
            players.append(a['position'])
        elif a['kind'] == 'pick' and all(a.get(k) for k in ('year', 'round', 'original_franchise')):
            picks.append((int(a['year']), int(a['round']), int(a['original_franchise'])))
        else:
            return
    d = e['dimensions']
    if d['counterparty_plausibility']['assessment'] not in ('STRONG', 'PLAUSIBLE'):
        return
    personal = e.get('personalization') or {}
    custom = personal.get('mode') == 'custom'
    neutral = e['market_evidence']
    market = _price(neutral, 'sent')
    price = _price(e['personal_value_evidence'], 'sent') if custom else market
    support, signature = [], []
    for side in ('active', 'partner'):
        data = weeks.get(side) or {}
        impact = e['multi_horizon_impact']['sides'][side]
        if not data or {int(w) for w in impact['weekly']} != set(data) or not all(data.values()):
            return
        fit = d['strategic_fit'][side]
        if not fit.get('projection_coverage_complete'):
            return
        periods = impact['horizons']
        playoff = periods.get('playoff_window') or {}
        current = periods['current_week']
        skipped = playoff.get('availability') == 'not_applicable' and playoff.get('weeks_requested') == []
        effects = (current.get('delta'), fit['production_evidence'].get('mean_weekly_delta'))
        if not skipped:
            effects += (playoff.get('delta'),)
        if not all(map(number, effects)):
            return
        support.append(effects)
        signature.append((tuple(sorted(data)), tuple(current['weeks_requested']),
                          tuple(playoff['weeks_requested']), skipped,
                          (fit.get('reserve_quality') or {}).get('material_loss')))
    goal = d['strategic_fit']['active']['manager_strategy']['strategy']
    scope = (binding['league_id'], p['active_roster_id'], p['partner_roster_id'], goal,
             binding.get('market_generation'), binding['projection_generation'], custom,
             personal.get('revision'), personal.get('baseline_generation'), tuple(signature),
             tuple(sorted(i for i in sent if (preferences.get(i) or {}).get('target'))))
    return Terms(row, scope, sent, received, tuple(sorted(players)), tuple(sorted(picks)), price,
                 market, _price(neutral, 'received'), *support, (weeks['active'], weeks['partner']), custom)


def _safe_cover(a, b):
    """Do not reorder a pair when the less expensive side loses verified insurance."""
    for left, right in zip(a.cover, b.cover):
        for w, x in left.items():
            y = right[w]
            if (x['conditional'] > y['conditional'] or x['lost'] > y['lost']
                    or x['backups'] < y['backups'] or x['starters'] != y['starters']):
                return False
            if x['costs'].keys() != y['costs'].keys() or any(
                    v > y['costs'][pid] + 1e-8 for pid, v in x['costs'].items()):
                return False
    return True


def _at_least(a, b):
    return len(a) == len(b) and all(x + 1e-8 >= y for x, y in zip(a, b))


def _prefer(a, b):
    if (a.scope != b.scope or a.received != b.received or a.price >= b.price
            or a.players != b.players or a.incoming != b.incoming
            or not _at_least(a.active, b.active) or not _at_least(a.partner, b.partner)):
        return False
    # A more distant or lower-round pick may preserve the earlier or higher one.
    # Different original teams at the same year and round have no presumed order.
    other = list(b.picks)
    for pick in a.picks:
        if pick in other:
            other.remove(pick)
        elif not any(pick[0] >= y and pick[1] >= r and pick[:2] != (y, r) for y, r, _ in other):
            return False
        else:
            other.remove(next(p for p in other if pick[0] >= p[0] and pick[1] >= p[1] and pick[:2] != p[:2]))
    x, y = (t.row['evaluation'] for t in (a, b))
    if (x.get('recommendation') != y.get('recommendation')
            or x['dimensions']['counterparty_plausibility']['assessment'] != y['dimensions']['counterparty_plausibility']['assessment']
            or (x.get('franchise_decision') and not y.get('franchise_decision'))):
        return False
    return _safe_cover(a, b)


def _label(terms, ids):
    def name(a):
        if a['kind'] == 'pick':
            return f"{a['year']} round {a['round']} (original club {a['original_franchise']})"
        return a['label']
    return ' + '.join(name(a) for a in terms.row['proposal_presentation']['send'] if a['asset_id'] in ids)


def _note(t, title, reason, stop, other=None):
    # Preserve the decision beside this precise search context, outside the grade.
    t.row['offer_comparison'] = dict(version=VERSION, title=title, reason=reason, stop=stop,
        source_id=t.row['evaluation']['provenance']['evaluation_id'],
        alternative_id=other.row['evaluation']['provenance']['evaluation_id'] if other else None,
        retained=sorted(other.sent - t.sent) if other else [],
        alternative_extra_cost=other.price - t.price if other else None,
        mode='custom' if t.custom else 'neutral')


def _group(offers, timing, order):
    offers.sort(key=lambda t: (t.price, package_identity_order(t.row)))
    for i, a in enumerate(offers):
        trade_checkpoint()
        sellers = a.cover[1]
        exposed = any(v['lost'] for v in sellers.values())
        guard = a.row['evaluation'].get('franchise_decision') or {}
        if guard or a.row.get('offer_comparison'):
            continue
        if exposed:
            _note(a, 'Check their QB cover', 'They lose their last projected backup QB in at least one week.',
                  'Ask about a playable replacement before adding a pick.')
        if timing and a.market > a.incoming:
            old = next((t for t in timing if t.market < a.market and t.price < a.price), None)
            if old:
                gap = a.market - old.market
                keep = _label(old, old.sent - a.sent)
                extra = a.active[1] - old.active[1]
                change = (f"Your weekly change versus those terms is {extra:+.2f}."
                          if abs(extra) >= .005 else "No extra weekly gain at this precision.")
                _note(a, 'Negotiate the premium',
                      f"Keeping {keep} avoids the projected lead reversal but costs {gap:g} more in Market value. "
                      f"{change} Their weekly change is {a.partner[1]:+.2f}."
                      + (' Check their QB cover.' if exposed else ''),
                      'Try different terms. Wait only if the deadline allows, otherwise keep your assets.', old)
                continue
        for b in offers[i+1:]:
            if b.row['evaluation'].get('franchise_decision') or b.row.get('offer_comparison'):
                continue
            if (a.price == b.price and a.market == b.market and a.picks == b.picks and a.players == b.players
                    and _at_least(a.active, b.active) and _at_least(b.active, a.active)
                    and _at_least(a.partner, b.partner) and _at_least(b.partner, a.partner)
                    and a.row['evaluation']['recommendation'] == b.row['evaluation']['recommendation']
                    and a.row['evaluation']['dimensions']['counterparty_plausibility']['assessment']
                    == b.row['evaluation']['dimensions']['counterparty_plausibility']['assessment']):
                for safer, riskier in ((a, b), (b, a)):
                    if _safe_cover(safer, riskier) and any(
                            v['lost'] and not safer.cover[0][w]['lost'] for w, v in riskier.cover[0].items()):
                        if order[id(safer.row)] > order[id(riskier.row)]:
                            order[id(safer.row)], order[id(riskier.row)] = order[id(riskier.row)], order[id(safer.row)]
                        _note(safer, 'Protect your QB cover',
                              'The same price and projected production keep more quarterback cover.',
                              'Keep the backup unless the return improves.', riskier)
                        _note(riskier, 'Keep your backup',
                              f"Offering {_label(safer, safer.sent)} preserves cover for the same price.",
                              'Reconsider only if your available quarterbacks change.', safer)
                        break
            elif _prefer(a, b):
                # Swap within the exact return, leaving unrelated ranks untouched.
                if order[id(a.row)] > order[id(b.row)]:
                    order[id(a.row)], order[id(b.row)] = order[id(b.row)], order[id(a.row)]
                unit = 'in Custom value' if a.custom else 'in Market value'
                gain = 'the same projected production' if _at_least(b.active, a.active) else 'at least as much projected production'
                retain = _label(b, b.sent - a.sent)
                delta = b.price - a.price
                if not a.row.get('offer_comparison') or exposed:
                    caution = ' Ask about their QB cover.' if exposed else ''
                    _note(a, 'Check their QB cover' if exposed else 'Start here',
                          f"Keep {retain} and give up {delta:g} less {unit} for {gain}.{caution}",
                          'Only add value if it addresses an identified need on their side.', b)
                if not b.row.get('offer_comparison'):
                    _note(b, 'Try the lower-cost terms',
                          f"Offer {_label(a, a.sent)} instead. Keep {retain} without worsening either team’s projected production.",
                          'Hold the extra value unless it solves a specific objection.', a)
            elif (not a.row.get('offer_comparison') and a.price < b.price
                  and _at_least(a.active, b.active) and not _safe_cover(a, b)):
                for side, who in enumerate(('your', 'their')):
                    if any(v['lost'] and not b.cover[side][w]['lost'] for w,v in a.cover[side].items()):
                        _note(a, 'Compare QB cover',
                              f"Lower cost puts {who} last projected backup QB at risk. Compare {_label(b, b.sent)}.",
                              'Protect both teams’ cover before adding assets.', b)
                        break


        if not a.row.get('offer_comparison'):
            for b in offers[:i]:
                if (a.price <= b.price or a.players != b.players or b.row['evaluation'].get('franchise_decision')
                        or not _at_least(a.active, b.active) or not _safe_cover(a, b)
                        or not _at_least(a.partner, b.partner) or a.active[1] - b.active[1] < .005):
                    continue
                unit = 'Custom' if a.custom else 'Market'
                _note(a, 'What the premium buys',
                      f"Compared with sending {_label(b, b.sent)}, you pay {a.price-b.price:g} more "
                      f"in {unit} value and gain {a.active[1]-b.active[1]:.2f} more points per week.",
                      'Pay more only if the extra production matters in your window.', b)
                break


def _alternatives(all_terms):
    """Different targets for the same spend are trade-offs, never automatic swaps."""
    groups = defaultdict(list)
    for t in all_terms:
        if t.row['evaluation'].get('franchise_decision'):
            continue
        items = t.row['proposal_presentation'].get('receive', ())
        if not items or {i['asset_id'] for i in items} != t.received:
            continue
        players = [i for i in items if i.get('kind') == 'player']
        picks = [i for i in items if i.get('kind') == 'pick']
        if len(players) > 1 or len(picks) > 1 or len(items) != len(players) + len(picks):
            continue
        role = players[0].get('position') if players else 'picks'
        if role:
            groups[t.scope[:2], t.scope[3:9], t.sent, role].append((t, players, picks))
    for terms in groups.values():
        if len(terms) < 2:
            continue
        for a, players, picks in terms:
            trade_checkpoint()
            if a.row.get('offer_comparison'):
                continue
            for b, other, alternatives in terms:
                if a is b or a.received == b.received or a.price != b.price:
                    continue
                # Compare the buyer's identical scoring periods and context.
                if a.scope[9][0] != b.scope[9][0]:
                    continue
                if picks and alternatives and players == other and a.scope[2] == b.scope[2]:
                    x, y = picks[0], alternatives[0]
                    if not all(q.get(k) for q in (x,y) for k in ('year','round','original_franchise')):
                        continue
                    if (x['year'], x['round']) != (y['year'], y['round']):
                        _note(a, 'Compare draft timing',
                              f"Same players. The other return includes {y['year']} round {y['round']} "
                              f"(original club {y['original_franchise']}).",
                              'Compare when you can use the pick and the round. Neither fills a lineup spot today.', b)
                        break
                if (not picks and not alternatives and players and other
                        and _at_least(b.active, a.active) and b.active[1] > a.active[1]
                        and b.partner[1] < a.partner[1] and b.partner[1] < 0):
                    _note(a, 'Compare the other target',
                          f"The same offer for {other[0]['label']} adds {b.active[1]-a.active[1]:.2f} more per week "
                          f"for you, but that team gives up {-b.partner[1]:.2f} per week.",
                          'Check the other team’s replacement before sweetening either deal.', b)
                    break


def compare(rows, reader, context):
    """Keep comparisons request-local, scoped to admitted rows in the same search."""
    order = {id(r): n for n, r in enumerate(rows)}
    profiles = getattr(reader, 'offer_profiles', {})
    if not profiles:
        return rows
    groups, timed = defaultdict(list), defaultdict(list)
    try:
        for row in [*rows, *reader.timing_rows]:
            try:
                t = _terms(row, profiles, context.get('preferences') or {})
            except (KeyError, ValueError, TypeError, AttributeError, IndexError) as exc:
                LOG.warning('Optional offer evidence unavailable (%s)', type(exc).__name__)
                continue
            if not t:
                continue
            dest = timed if (row['evaluation'].get('franchise_decision') or {}).get('withhold') else groups
            dest[t.scope, t.received].append(t)
        for k, offers in groups.items():
            _group(offers, timed.get(k), order)
        _alternatives(t for group in groups.values() for t in group)
    except (KeyError, ValueError, TypeError, AttributeError, IndexError) as exc:
        LOG.warning('Optional offer comparison omitted (%s)', type(exc).__name__)
        for row in rows:
            row.pop('offer_comparison', None)
        return rows
    return sorted(rows, key=lambda r: order[id(r)])
