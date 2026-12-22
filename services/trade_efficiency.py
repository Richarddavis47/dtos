"""Compare admitted terms from one bounded search. No new solves or prices."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import logging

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
        a, b = pre['effects'][pid]['loss'], post['effects'][pid]['loss']
        if number(a) and number(b) and players[pid].get('availability') == 'active':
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
        alternative_id=other.row['evaluation']['provenance']['evaluation_id'] if other else None)


def _group(offers, timing, order):
    offers.sort(key=lambda t: (t.price, package_identity_order(t.row)))
    for i, a in enumerate(offers):
        sellers = a.cover[1]
        exposed = any(v['lost'] for v in sellers.values())
        guard = a.row['evaluation'].get('franchise_decision') or {}
        if guard:
            continue
        if exposed:
            _note(a, 'Check their QB cover', 'They lose their last projected backup QB in at least one week.',
                  'Ask about a playable replacement before adding a pick.')
        if timing and a.market > a.incoming:
            old = next((t for t in timing if t.market < a.market and t.price < a.price), None)
            if old:
                gap = a.market - old.market
                keep = _label(old, old.sent - a.sent)
                _note(a, 'Negotiate the premium',
                      f"Keeping {keep} avoids the projected lead reversal but costs {gap:g} more in Market value. "
                      f"Their weekly change is {a.partner[1]:+.2f}.",
                      'Try different terms. Wait only if the deadline allows, otherwise keep your assets.', old)
                continue
        for b in offers[i+1:]:
            if b.row['evaluation'].get('franchise_decision'):
                continue
            if _prefer(a, b):
                # Swap within the exact return, leaving unrelated ranks untouched.
                if order[id(a.row)] > order[id(b.row)]:
                    order[id(a.row)], order[id(b.row)] = order[id(b.row)], order[id(a.row)]
                unit = 'in Custom value' if a.custom else 'in Market value'
                gain = 'the same projected gains' if _at_least(b.active, a.active) else 'at least as much projected production'
                retain = _label(b, b.sent - a.sent)
                delta = b.price - a.price
                if not a.row.get('offer_comparison') or exposed:
                    caution = ' Ask about their QB cover.' if exposed else ''
                    _note(a, 'Check their QB cover' if exposed else 'Start here',
                          f"Keep {retain} and give up {delta:g} less {unit} for {gain}.{caution}",
                          'Only add value if it addresses an identified need on their side.', b)
                if not b.row.get('offer_comparison'):
                    _note(b, 'Try the lower-cost terms',
                          f"Offer {_label(a, a.sent)} instead. Keep {retain} without reducing either team’s projected lineup gains.",
                          'Hold the extra value unless it solves a specific objection.', a)
            elif (not a.row.get('offer_comparison') and a.price < b.price
                  and _at_least(a.active, b.active) and not _safe_cover(a, b)):
                for side, who in enumerate(('your', 'their')):
                    if any(v['lost'] and not b.cover[side][w]['lost'] for w,v in a.cover[side].items()):
                        _note(a, 'Compare QB cover',
                              f"Lower cost puts {who} last projected backup QB at risk. Compare {_label(b, b.sent)}.",
                              'Protect both teams’ cover before adding assets.', b)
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
            t = _terms(row, profiles, context.get('preferences') or {})
            if not t:
                continue
            dest = timed if (row['evaluation'].get('franchise_decision') or {}).get('withhold') else groups
            dest[t.scope, t.received].append(t)
        for k, offers in groups.items():
            _group(offers, timed.get(k), order)
    except (KeyError, ValueError, TypeError, AttributeError, IndexError) as exc:
        LOG.warning('Optional offer comparison omitted (%s)', type(exc).__name__)
        for row in rows:
            row.pop('offer_comparison', None)
        return rows
    return sorted(rows, key=lambda r: order[id(r)])
