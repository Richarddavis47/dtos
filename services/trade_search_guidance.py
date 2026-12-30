"""Describe a completed discovery run. Never generate, admit or rank an offer."""
from __future__ import annotations

# One primary outcome per assessment. The trace may contain several overlapping
# explanations (including positive evidence), so never total its reason codes.
_REASON = {
    'space': ('Extra active roster space was needed.', 'Try a player swap or a pick instead of another incoming player.'),
    'invalid': ('Ownership or another league rule blocked the exchange.', 'Check the current owner and exact assets.'),
    'evidence': ('There was too little evidence to judge the terms.', 'Check the missing prices or projections below.'),
    'goal': ('Draft compensation depends on your plans.', 'Choose a temporary analysis goal for this search.'),
    'partner': ('The other team lacked a clear reason to agree.', 'Try replacing the production they give up or choose a different partner.'),
    'fit': ('The return didn’t justify the cost for your team or goal.', 'Try giving up less or target a stronger fit.'),
    'filtered': ('Your filters or earlier results ruled out options.', 'Review the search settings before broadening them.'),
    'optional': ('The trade-offs were optional.', 'Compare the risks before deciding.'),
    'outside': ('Other options fell outside the displayed results.', 'Review the search settings.'),
}
_HOLD = {
    'SEVERE_MARKET_LOSS': 'The return is far below what you give up. Ask for substantially more value.',
    'MARKET_COST_WITHOUT_MATERIAL_BENEFIT': 'You give up more value without a big enough lineup gain. Ask for a lower price.',
    'SUPPORTED_LINEUP_COST_WITHOUT_MARKET_OR_DEPTH_COMPENSATION': 'Your lineup loses production without enough value or depth in return. Ask for a starter who can replace it.',
    'RESERVE_PRODUCTION_COST_WITHOUT_SUPPORTED_COMPENSATION': 'You lose useful backup production. Keep that cover until you have a replacement.',
}


def record_outcome(funnel, field, row, filtered):
    """Record small counts only, using the evaluator's existing precedence."""
    evaluation = row['evaluation']
    state = (evaluation.get('legality') or {}).get('execution_status')
    fits = (evaluation.get('dimensions') or {}).get('strategic_fit') or {}
    if field == 'hard_invalid' and state == 'REQUIRES ROSTER RESOLUTION':
        cause = 'space'
        for side in ('active', 'partner'):
            slots = (fits.get(side) or {}).get('roster_capacity') or {}
            if slots.get('additional_spots_to_resolve'):
                funnel.space_sides[side] += 1
    elif field == 'eligible':
        cause = 'optional' if row['search_result_type'] == 'OPTIONAL / LOWER-RANKED TRADE' else 'outside'
    else:
        cause = {'hard_invalid': 'invalid', 'missing_evidence': 'evidence',
                 'analysis_goal_required': 'goal', 'counterparty_limited': 'partner',
                 'strategically_rejected': 'fit', 'filtered': 'filtered'}[field]
    funnel.outcomes[cause] += 1
    if (cause != 'fit' or filtered or evaluation.get('legal') is not True
            or state != 'NO IDENTIFIED OWNERSHIP OR CAPACITY BLOCKER'
            or evaluation.get('recommendation') not in ('REJECT', 'NOT WORTH IT')
            or (evaluation.get('market_evidence') or {}).get('availability') != 'full'
            or ('personal_value_evidence' in evaluation and (evaluation['personal_value_evidence'] or {}).get('availability') != 'full')
            or any((fits.get(side) or {}).get('projection_coverage_complete') is not True
                   for side in ('active', 'partner'))):
        return
    # Scope the advice to specific losing comparisons, never to the entire pool.
    for reason in (evaluation.get('recommendation_trace') or {}).get('rule_reasons') or ():
        if reason in _HOLD:
            funnel.hold_reasons[reason] += 1
            break


def _negotiation_example(funnel):
    """One rejected, fully assessed route. Never infer a price or consent.

    Explorations already respect the customer's filters and have a bounded
    shortlist. Use only comparable production and preserve the actual parties.
    """
    from services.trade_lineup_evidence import number

    for row in funnel.explorations:
        if row.get('search_result_type') != 'COUNTERPARTY LIMITED':
            continue
        result = row['evaluation']
        if ('personal_value_evidence' in result
                and (result.get('personal_value_evidence') or {}).get('availability') != 'full'):
            continue
        fits = result['dimensions']['strategic_fit']
        gain, cost = (fits[k]['production_evidence'].get('mean_weekly_delta') for k in ('active', 'partner'))
        if not (number(gain) and number(cost) and round(gain, 2) > 0 > round(cost, 2)):
            continue
        proposal = row['proposal']
        if not proposal.get('partner_roster_id') or not all(proposal.get(k) for k in ('assets_sent', 'assets_received')):
            continue
        return {'sent': proposal['assets_sent'], 'received': proposal['assets_received'],
                'partner': proposal['partner_roster_id'], 'active_weekly': gain, 'partner_weekly': cost,
                'recommendation': False}


def search_guidance(funnel, displayed, *, projection_available=True):
    """Called only after search completion. Deferrals and conflicts return separately."""
    if any(r['evaluation'].get('generated_trade_eligible') is True
           for row in displayed for r in (row, *row.get('variants', []))):
        return None
    total = funnel.counts['evaluated']
    limits = [{'count': count, 'reason': _REASON[key][0], 'action': _REASON[key][1], 'kind': key}
              for key, count in sorted(funnel.outcomes.items(), key=lambda x: (-x[1], x[0]))]
    if not projection_available or (total and funnel.outcomes['evidence'] == total):
        status = 'incomplete'
        action = 'Check the missing evidence before deciding.'
        if not projection_available:
            action = 'Check league projections before deciding.'
    elif not total:
        status, action = 'no_packages', 'Check the selected assets, protections and search filters.'
    else:
        status, action = 'bounded', limits[0]['action']
    hold = None
    if (status == 'bounded' and not displayed and not funnel.outcomes['outside']
            and not funnel.outcomes['optional'] and funnel.hold_reasons):
        code, count = funnel.hold_reasons.most_common(1)[0]
        hold = {'count': count, 'explanation': _HOLD[code]}
    return {'status': status, 'evaluated': total, 'limits': limits, 'action': action,
            'example': (_negotiation_example(funnel) if status == 'bounded' and not displayed
                        and not funnel.outcomes['optional'] and not funnel.outcomes['outside'] else None),
            'space_sides': dict(funnel.space_sides), 'hold': hold,
            'at_limit': total >= funnel.budget, 'recommendation': False}


def summary_text(summary):
    total = summary['evaluated']
    if not total:
        return ('League projections aren’t ready for this comparison. No package was evaluated.'
                if summary['status'] == 'incomplete' else
                'No eligible package reached evaluation. ' + summary['action'])
    first = summary['limits'][0]
    text = f"Main limit: {first['count']} of {total} checked — {first['reason']}"
    text += ' ' + summary['action']
    if len(summary['limits']) > 1:
        other = summary['limits'][1]
        text += f" Next most common ({other['count']}): {other['reason']}"
    return text


def assessed_cost(evaluation, blocker):
    """Explain one actual near miss. Never present a remedy as a tested offer."""
    if blocker == 'HARD INVALID':
        if (evaluation.get('legality') or {}).get('execution_status') == 'REQUIRES ROSTER RESOLUTION':
            return _REASON['space'][0]
        return _REASON['invalid'][0]
    decision = evaluation.get('franchise_decision') or {}
    if decision.get('withhold') and decision.get('reason') and decision.get('next_step'):
        return decision['reason'] + ' ' + decision['next_step']
    if blocker == 'COUNTERPARTY LIMITED':
        impact = (evaluation.get('lineup_impact') or {}).get('partner') or {}
        if impact.get('delta') is not None and impact['delta'] < 0:
            return 'The other team loses projected lineup points. They need a better replacement or more compensation.'
        return _REASON['partner'][0]
    if blocker != 'STRATEGICALLY POOR':
        return None
    reasons = (evaluation.get('recommendation_trace') or {}).get('rule_reasons') or ()
    fit = ((evaluation.get('dimensions') or {}).get('strategic_fit') or {}).get('active') or {}
    production = fit.get('production_evidence') or {}
    gain, threshold = production.get('mean_weekly_delta'), production.get('material_weekly_threshold')
    if ('MARKET_COST_WITHOUT_MATERIAL_BENEFIT' in reasons and fit.get('projection_coverage_complete')
            and gain is not None and threshold is not None and 0 < round(gain, 2) and gain < threshold
            and round(gain, 2) < round(threshold, 2)):
        return (f'You pay more for a projected gain of {gain:.2f} points per week. '
                f'This lineup needs {threshold:.2f} per week for a meaningful gain. '
                'That alone would not settle the trade.')
    return next((_HOLD[key] for key in reasons if key in _HOLD), _REASON['fit'][0])
