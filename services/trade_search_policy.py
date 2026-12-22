"""Request-local discovery classification, funnel and transparent ordering.

These policies never price assets, change a recommendation or infer acceptance.
"""
from collections import Counter

from services.trade_search_guidance import assessed_cost, record_outcome

from src.core.intelligence import package_blocks_recommendation


def analysis_goal_required(evaluation):
    """Read the evaluator's recorded input requirement; never infer a goal."""
    fit = (((evaluation.get('dimensions') or {}).get('strategic_fit') or {}).get('active') or {}).get('capital_strategy_fit') or {}
    return (evaluation.get('recommendation') is None
            and fit.get('reason_code') == 'FUTURE_CAPITAL_TRADEOFF_UNRESOLVED'
            and 'analysis_strategy' in (fit.get('unresolved_inputs') or []))


def analysis_goal_guidance():
    return ('Choose a temporary analysis goal — Win Now, Retool or Rebuild — to assess the draft-capital trade-off, '
            'then explicitly run Generate or Evaluate again. This does not change your saved goal or describe '
            'the other manager’s intentions. Syncing or waiting for Sleeper cannot choose this goal. '
            'The choice does not supply missing prices or projections, or guarantee a qualified trade.')


def classify(evaluation):
    dimensions = evaluation.get('dimensions') or {}
    legality = evaluation.get('legality') or {}
    if evaluation.get('legal') is False or legality.get('execution_status') in (
            'NOT EXECUTABLE', 'REQUIRES ROSTER RESOLUTION'):
        return 'HARD INVALID'
    protection = evaluation.get('franchise_decision') or {}
    if protection.get('withhold'):
        return 'COUNTERPARTY LIMITED' if protection.get('partner') else 'STRATEGICALLY POOR'
    package_blocked = package_blocks_recommendation(evaluation)
    if evaluation.get('generated_trade_eligible') and not package_blocked:
        return 'CREDIBLE RECOMMENDATION'
    label = evaluation.get('recommendation')
    if label is None:
        missing = (evaluation.get('market_evidence') or {}).get('availability') != 'full'
        strategies = (dimensions.get('strategic_fit') or {})
        missing |= any(s.get('projection_coverage_complete') is False or s.get('production_evidence', {}).get('mean_weekly_delta') is None
                       for s in strategies.values() if isinstance(s, dict))
        goal = analysis_goal_required(evaluation)
        missing |= not goal and 'FUTURE_CAPITAL_TRADEOFF_UNRESOLVED' in (evaluation.get('recommendation_trace') or {}).get('rule_reasons', [])
        return ('MISSING REQUIRED EVIDENCE' if missing else
                'ANALYSIS GOAL REQUIRED' if goal else 'STRATEGICALLY POOR')
    if label in ('REJECT', 'NOT WORTH IT'):
        return 'STRATEGICALLY POOR'
    if package_blocked:
        partner = evaluation['package_adjustment'].get('partner') or {}
        return 'COUNTERPARTY LIMITED' if partner.get('blocks_recommendation') else 'STRATEGICALLY POOR'
    counterparty = (dimensions.get('counterparty_plausibility') or {}).get('assessment')
    if counterparty not in ('STRONG', 'PLAUSIBLE'):
        return 'COUNTERPARTY LIMITED'
    confidence = dimensions.get('confidence') or {}
    if confidence.get('assessment') not in ('MEDIUM', 'HIGH'):
        return 'MISSING REQUIRED EVIDENCE'
    if label == 'FAIR / OPTIONAL':
        return 'OPTIONAL / LOWER-RANKED TRADE'
    if label in ('SMASH ACCEPT', 'WORTH PURSUING'):
        return 'CREDIBLE RECOMMENDATION'
    return 'STRATEGICALLY POOR'


ELIGIBLE = {'CREDIBLE RECOMMENDATION', 'OPTIONAL / LOWER-RANKED TRADE'}


def supported_exploration(evaluation):
    """An unfavorable assessment is inspectable, not a promoted recommendation.

    Independently check evidence: classify() can label a rejected trade before
    looking at missing inputs. No extra discovery or price construction occurs.
    """
    dims = evaluation.get('dimensions') or {}
    if evaluation.get('legal') is not True or (evaluation.get('legality') or {}).get('execution_status') != 'NO IDENTIFIED OWNERSHIP OR CAPACITY BLOCKER':
        return False
    if evaluation.get('recommendation') not in ('SMASH ACCEPT', 'WORTH PURSUING', 'FAIR / OPTIONAL', 'NOT WORTH IT', 'REJECT'):
        return False
    if (evaluation.get('market_evidence') or {}).get('availability') != 'full':
        return False
    strategies = dims.get('strategic_fit') or {}
    for side in ('active', 'partner'):
        row = strategies.get(side) or {}
        if row.get('projection_coverage_complete') is not True or (row.get('production_evidence') or {}).get('mean_weekly_delta') is None:
            return False
    if 'FUTURE_CAPITAL_TRADEOFF_UNRESOLVED' in (evaluation.get('recommendation_trace') or {}).get('rule_reasons', []):
        return False
    return (dims.get('confidence') or {}).get('assessment') in ('MEDIUM', 'HIGH')


def missing_evidence_guidance(evaluation):
    """Name source limits without offering an unsupported evidence-upload action."""
    missing = []
    if (evaluation.get('market_evidence') or {}).get('availability') in ('partial', 'unavailable'):
        missing.append('canonical Market pricing for every asset')
    reasons = (evaluation.get('recommendation_trace') or {}).get('rule_reasons') or []
    strategies = (evaluation.get('dimensions') or {}).get('strategic_fit') or {}
    if 'SUPPORTED_TEAM_IMPACT_UNAVAILABLE' in reasons or any(
        row.get('projection_coverage_complete') is False
        or row.get('production_evidence', {}).get('mean_weekly_delta') is None
        for row in strategies.values() if isinstance(row, dict)
    ):
        missing.append('canonical projection coverage and optimal legal-lineup impact')
    goal = analysis_goal_required(evaluation)
    if 'FUTURE_CAPITAL_TRADEOFF_UNRESOLVED' in reasons and not goal:
        missing.append('supported future-capital trade-off evidence')
    if goal and not missing:
        return analysis_goal_guidance()
    if not missing:
        missing.append('sufficient support for the named assessment limitations')
    return ('Missing: ' + '; '.join(missing) + '. These are recorded evidence limits. '
            'This screen cannot supply or upload that evidence. Review the Market or assessment '
            'evidence, or try again after source data updates. You can edit assets, strategy and '
            'exact protections, but those edits do not supply missing source evidence. '
            'No recommendation is established.' + (' ' + analysis_goal_guidance() if goal else ''))


class SearchFunnel:
    def __init__(self, budget, partners=(), pools=None):
        self.budget = budget
        self.counts = Counter()
        self.outcomes = Counter()
        self.space_sides = Counter()
        self.hold_reasons = Counter()
        self.reasons = Counter()
        self.partners = set(partners)
        self.teams = set()
        self.stages = []
        self.pools = {str(rid): len(pool) for rid, pool in (pools or {}).items()}
        self.near_misses = []
        self.explorations = []
        self.evidence_causes = Counter()
        self.evidence_qualifications = Counter()
        self.unresolved_evidence_causes = 0
        self.analysis_goal_assessments = 0
        self.analysis_goal_with_evidence_gaps = 0

    def construction(self, partner, proposals, diagnostics=None):
        self.teams.add(partner)
        generated = (diagnostics or {}).get('cheap_package_pairs_inspected', len(proposals))
        self.counts['constructions_generated'] += generated
        self.counts['constructions_pruned'] += max(0, generated - len(proposals))
        self.stages.append({'partner_id': partner, **(diagnostics or {})})

    def assessed(self, row, *, filtered=False, filter_reason=None):
        state = classify(row['evaluation'])
        row['search_result_type'] = state
        self.counts['evaluated'] += 1
        field = {'HARD INVALID': 'hard_invalid', 'MISSING REQUIRED EVIDENCE': 'missing_evidence',
                 'ANALYSIS GOAL REQUIRED': 'analysis_goal_required',
                 'COUNTERPARTY LIMITED': 'counterparty_limited',
                 'STRATEGICALLY POOR': 'strategically_rejected'}.get(state, 'eligible')
        if filtered and state in ELIGIBLE:
            field = 'filtered'
        self.counts[field] += 1
        record_outcome(self, field, row, filtered)
        e = row['evaluation']
        if analysis_goal_required(e):
            self.analysis_goal_assessments += 1
            self.analysis_goal_with_evidence_gaps += state == 'MISSING REQUIRED EVIDENCE'
        if state == 'MISSING REQUIRED EVIDENCE':
            from services.trade_evidence_limits import evidence_limitations
            limits = e.get('evidence_limitations') or evidence_limitations(e)
            causes = {r['cause'] for r in limits['blocking_requirements']}
            self.evidence_causes.update(causes)
            self.evidence_qualifications.update({r['cause'] for r in limits['contextual_qualifications']})
            self.unresolved_evidence_causes += not causes
        if not filtered and state not in ELIGIBLE and supported_exploration(e):
            self.explorations.append({**row, 'exploration': True})
            self.explorations.sort(key=exploration_key)
            del self.explorations[12:]
        reasons = list(e.get('recommendation_trace', {}).get('rule_reasons') or [])
        protection = e.get('franchise_decision') or {}
        if protection.get('withhold'):
            reasons = [protection['headline']]
        elif state == 'COUNTERPARTY LIMITED':
            reasons += (e.get('dimensions', {}).get('counterparty_plausibility') or {}).get('reason_codes') or []
        if state not in ELIGIBLE or (filtered and filter_reason):
            if filtered and state in ELIGIBLE:
                state = 'FILTERED'
                reasons = [filter_reason]
            reasons = reasons or [state.replace(' ', '_')]
            self.reasons.update(reasons)
            # A real assessed package, never target context dressed as an offer.
            self.near_misses.append({'search_result_type': 'NEAR MISS', 'blocker_type': state,
                'proposal': row['proposal'], 'proposal_presentation': row.get('proposal_presentation'),
                'evaluation': e, 'blockers': reasons, 'eligible': False,
                'smallest_optional_relaxation': (
                    protection['next_step'] if protection.get('withhold')
                    else missing_evidence_guidance(e) if state in ('MISSING REQUIRED EVIDENCE', 'ANALYSIS GOAL REQUIRED')
                    else 'Resolve the identified ownership or roster constraint before reconsidering.' if state == 'HARD INVALID'
                    else 'Change the package to address the other roster’s stated cost.' if state == 'COUNTERPARTY LIMITED'
                    else 'Relax the named adjustment requirement only if you choose to; this package failed that requirement.' if state == 'FILTERED'
                    else 'Reduce the stated Market, production or package cost; strategy alone is not compensation.')})
        return state in ELIGIBLE and not filtered

    def result(self, displayed):
        fields = ('constructions_generated', 'constructions_pruned', 'evaluated', 'hard_invalid',
                  'missing_evidence', 'analysis_goal_required', 'counterparty_limited', 'strategically_rejected', 'filtered', 'eligible')
        return {**{k: self.counts[k] for k in fields}, 'eligible_partners': len(self.partners),
                'teams_searched': len(self.teams), 'asset_pool_sizes': self.pools,
                'ranked': self.counts['eligible'], 'displayed': displayed,
                'evaluation_budget': self.budget, 'budget_reached': self.counts['evaluated'] >= self.budget,
                'rejection_reason_counts': dict(self.reasons), 'bounded': True,
                'analysis_requirements': {'analysis_goal': self.analysis_goal_assessments,
                    'also_missing_evidence': self.analysis_goal_with_evidence_gaps,
                    'meaning': 'Recorded active-franchise analysis input, not missing source data or counterparty intent. Counts may overlap real evidence gaps.'},
                'evidence_limitations': {'assessments': self.counts['missing_evidence'],
                    'blocking_requirement_counts': dict(self.evidence_causes),
                    'contextual_qualification_counts': dict(self.evidence_qualifications),
                    'unknown_cause_count': self.unresolved_evidence_causes,
                    'meaning': 'Counts per evidence-limited assessment; categories overlap. Contextual qualifications are not necessarily admission blockers; upstream absence is not inferred.'}}

    def explore(self, assets, *, excluded_families=()):
        return [row for row in diverse_rows(self.explorations, assets, limit=3, ranker=exploration_key)
                if row.get("family_id") not in excluded_families]

    def near(self):
        # Prefer a supported strategic near miss over absent evidence or invalidity.
        order = {'FILTERED': 0, 'COUNTERPARTY LIMITED': 0, 'STRATEGICALLY POOR': 1,
                 'MISSING REQUIRED EVIDENCE': 2, 'ANALYSIS GOAL REQUIRED': 2, 'HARD INVALID': 3}
        selected = sorted(self.near_misses, key=lambda r: (order[r['blocker_type']],
            abs(1 - ((r['evaluation'].get('values') or {}).get('ratio', 1) or 1)),
            str(r['proposal'])))[:3]
        return [dict(row, assessed_cost=assessed_cost(row['evaluation'], row['blocker_type'])) for row in selected]


def result_state(funnel, results):
    if results:
        return 'CREDIBLE RECOMMENDATION' if any(r.get('search_result_type') == 'CREDIBLE RECOMMENDATION'
                                              for r in results) else 'OPTIONAL / LOWER-RANKED TRADE'
    if funnel.counts['evaluated'] and funnel.counts['missing_evidence'] == funnel.counts['evaluated']:
        return 'MISSING REQUIRED EVIDENCE'
    if funnel.counts['evaluated'] and funnel.counts['analysis_goal_required'] == funnel.counts['evaluated']:
        return 'ANALYSIS GOAL REQUIRED'
    return 'NO CREDIBLE RESULT WITHIN SEARCH BUDGET'


def manager_match_order(history):
    from src.core.gm_behavioral_intelligence.negotiation import match_priority

    if not history.get("manager_ordering_match"):
        return 3
    terms = history.get("matched_history_terms") or ()
    return match_priority(terms) if terms else 2


def package_identity_order(row):
    """Final display tie only. Provenance digests can change between captures."""
    proposal = row.get('proposal') or {}
    presentation = row.get('proposal_presentation') or {}

    def positive(value):
        text = str(value)
        return int(text) if 0 < len(text) <= 9 and text.isascii() and text.isdigit() else 0

    def assets(field, side):
        slots = {p['asset_id']: positive(p.get('exact_slot')) for p in presentation.get(side) or ()
                 if isinstance(p, dict) and p.get('kind') == 'pick' and p.get('asset_id')}
        def key(value):
            identity = str(value)
            parts = identity.split('-')
            if len(parts) == 3 and parts[1].startswith('R'):
                year, round_no, origin = positive(parts[0]), positive(parts[1][1:]), positive(parts[2])
                if year and round_no and origin:
                    slot = slots.get(identity, 0)
                    return (1, year, round_no, not slot, slot, origin, identity)
            return (0, identity)
        return tuple(sorted(key(value) for value in proposal.get(field) or ()))

    sent, received = assets('assets_sent', 'send'), assets('assets_received', 'receive')
    partner = positive(proposal.get('partner_roster_id'))
    # Older assessment rows can lack a proposal. Preserve their previous tie
    # order without letting a capture-specific digest order identified offers.
    fallback = ''
    if not (partner and sent and received):
        provenance = (row.get('evaluation') or {}).get('provenance') or {}
        fallback = str(provenance.get('evaluation_id') or '')
    return partner, sent, received, fallback


def rank_key(row):
    """Lexicographic evidence, not one blended score or overlapping horizon sum."""
    e = row['evaluation']
    dimensions = e.get('dimensions') or {}
    active = (dimensions.get('strategic_fit') or {}).get('active') or {}
    production = active.get('production_evidence') or {}
    capital = (active.get('future_capital') or {}).get('assessment') or {}
    intent = (active.get('manager_strategy') or {}).get('strategy')
    def descending(value):
        return (value is None, -(value or 0))
    benefit = (descending(capital.get('net_market_value')), descending(production.get('mean_weekly_delta')))
    if intent != 'REBUILD':
        benefit = benefit[::-1]
    package = (dimensions.get('package_quality') or {}).get('active') or {}
    adjustments = e.get('package_adjustment') or {}
    package_order = {'COMPARABLE': 0, 'COMPENSATED': 1, 'UNVERIFIED': 2, 'LIMITED': 3}
    bilateral_package = tuple(package_order.get((adjustments.get(side) or {}).get('assessment'), 2)
                              for side in ('partner', 'active'))
    ratio = (e.get('values') or {}).get('ratio')
    diagnostic = (dimensions.get('roster_diagnostics') or {}).get('sides') or {}
    def contextual_fit(side):
        row = diagnostic.get(side) or {}
        return bool(row.get('coverage') == 'supported current week' and row.get('need_positions_received')
                    and row.get('pre_optimal_points') is not None and row.get('post_optimal_points') is not None
                    and row['post_optimal_points'] >= row['pre_optimal_points'])
    return ({'SMASH ACCEPT': 0, 'WORTH PURSUING': 1, 'FAIR / OPTIONAL': 2}.get(e.get('recommendation'), 3),
            bool(e.get('franchise_decision')), *benefit,
            {'STRONG': 0, 'PLAUSIBLE': 1}.get((dimensions.get('counterparty_plausibility') or {}).get('assessment'), 2),
            {'HIGH': 0, 'MEDIUM': 0}.get((dimensions.get('confidence') or {}).get('assessment'), 2),
            *bilateral_package, package.get('assessment') == 'POOR', ratio is None, abs(1 - ratio) if ratio is not None else 0,
            not contextual_fit('active'), not contextual_fit('partner'),
            -int((dimensions.get('league_partner_context') or {}).get('soft_tie_break') or 0),
            {'HIGH': 0, 'MEDIUM': 1}.get((dimensions.get('confidence') or {}).get('assessment'), 2),
            manager_match_order(dimensions.get('league_partner_context') or {}),
            package_identity_order(row))


def exploration_key(row):
    """Prefer a supported negotiation angle among non-recommended alternatives.

    Their original recommendation and price remain intact. Recommendation
    ranking uses rank_key unchanged; this orders only the separate exploration.
    """
    counterparty = (row['evaluation'].get('dimensions') or {}).get('counterparty_plausibility') or {}
    return ({'STRONG': 0, 'PLAUSIBLE': 1}.get(counterparty.get('assessment'), 2), rank_key(row))


def diverse_rows(rows, assets, *, limit=5, ranker=rank_key):
    """Primary identities define families; variants live inside their detail."""
    from hashlib import sha256
    import json
    families = {}
    for row in sorted(rows, key=ranker):
        p = row['proposal']
        def primary(ids):
            players = [assets[i] for i in ids if assets[i].kind == 'player']
            return max(players or [assets[i] for i in ids],
                       key=lambda a: (a.trade_value or 0, a.asset_id)).asset_id
        sent, received = primary(p['assets_sent']), primary(p['assets_received'])
        key = (p['partner_roster_id'], sent, received)
        row.setdefault('family_id', sha256(json.dumps(key).encode()).hexdigest())
        row['ranking_evidence'] = {'method': 'lexicographic_separate_dimensions',
            'production': 'unique supported weeks only', 'strategy_changes_prices': False,
            'primary_outgoing': sent, 'primary_target': received, 'family': list(key)}
        # Discovery can regroup a former primary beneath its own variant.
        # Membership belongs only to this pass and must never be recursive.
        row.pop('variants', None)
        if key not in families:
            families[key] = row
            row['variants'] = []
        elif len(families[key]['variants']) < 3:
            families[key]['variants'].append(row)
    pending = list(families.values())
    chosen, targets, outgoing, partners = [], set(), set(), set()
    while pending and len(chosen) < limit:
        # Prefer distinct targets/outgoing/partners before a second related idea.
        pending.sort(key=lambda r: (r['ranking_evidence']['primary_target'] in targets,
            r['ranking_evidence']['primary_outgoing'] in outgoing,
            r['proposal']['partner_roster_id'] in partners, ranker(r)))
        row = pending.pop(0)
        chosen.append(row)
        targets.add(row['ranking_evidence']['primary_target'])
        outgoing.add(row['ranking_evidence']['primary_outgoing'])
        partners.add(row['proposal']['partner_roster_id'])
    return chosen
