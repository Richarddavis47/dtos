"""Explain what the completed assessment would need to reach a different verdict."""

from services.trade_search_policy import missing_evidence_guidance


_GOAL_CHANGES = {
    'WIN NOW': 'Look for a package that improves your starters enough to justify what you give up.',
    'REBUILD': 'Look for a return with more supported future value for what you give up.',
    'RETOOL': 'Look for future value without losing too much lineup or backup strength now.',
}

_COST_CHANGES = {
    'SEVERE_MARKET_LOSS': 'Start with a smaller cost or a more valuable return.',
    'NEUTRAL_SEVERE_MARKET_LOSS': 'Start with a smaller Neutral Market cost or a more valuable return.',
    'MARKET_COST_WITHOUT_MATERIAL_BENEFIT': 'Look for a lower cost or a clear gain for your starters or backups.',
    'LINEUP_AND_PACKAGE_COST_WITHOUT_DEPTH_BENEFIT': 'Keep more of your starting lineup intact or bring back useful backup depth.',
    'SUPPORTED_LINEUP_COST_WITHOUT_MARKET_OR_DEPTH_COMPENSATION': 'Keep more of your starting lineup intact or find a return that offsets the loss.',
    'RESERVE_PRODUCTION_COST_WITHOUT_SUPPORTED_COMPENSATION': 'Keep the backups you rely on or bring back enough help to justify losing them.',
    'POOR_STRATEGIC_PACKAGE': 'Look for a package with more useful players for your roster and fewer lineup or roster costs.',
}


def verdict_explanation(result, final, lead, *, goal, goal_needed, blockers):
    """Read existing reason codes and limitations without changing qualification."""
    state = final['classification']
    trace = (result.get('recommendation_trace') or {}).get('rule_reasons') or ()
    partner = (result.get('dimensions') or {}).get('counterparty_plausibility') or {}
    adjustment = (result.get('package_adjustment') or {}).get('partner') or {}
    partner_codes = partner.get('reason_codes') or ()
    reason = lead['decisive_reason']
    if state in {'CREDIBLE RECOMMENDATION', 'OPTIONAL / LOWER-RANKED TRADE'}:
        return None
    if state == 'HARD INVALID':
        change = 'Fix the roster-space issue before evaluating again.' if result.get('legal') is True else (
            'Check the listed players and picks against the teams that own them, then edit the offer.')
        return {'issue': reason, 'change': change, 'action': 'execution'}
    if state == 'ANALYSIS GOAL REQUIRED':
        return {'issue': 'The draft-pick trade-off depends on your goal.',
                'change': 'Choose a goal for this evaluation, then evaluate the offer again.',
                'action': 'goal'}
    if state == 'COUNTERPARTY LIMITED' and 'COUNTERPARTY_PROJECTION_UNAVAILABLE' not in partner_codes:
        if adjustment.get('counterparty_direction_unconfirmed') or 'COUNTERPARTY_LINEUP_LOSS_WITHOUT_SUPPORTED_COMPENSATION' in partner_codes:
            issue = 'Their projected lineup loses points, and the return gives them too little supported reason to take that loss.'
            change = 'Try keeping more of their starting lineup intact or bringing back a benefit their roster can use.'
        elif 'COUNTERPARTY_CAPACITY_UNRESOLVED' in partner_codes:
            return {'issue': 'Their roster needs room for the players they would receive.',
                    'change': 'A package that fits their available roster spots would remove that issue.', 'action': 'execution'}
        else:
            issue = 'The evaluation could not establish enough benefit for the other team.'
            change = 'Look for a return that helps their starters, backups, or draft plans where the evidence supports it.'
        return {'issue': issue, 'change': change, 'action': 'revision',
                'detail': 'Market totals measure package value. Even totals alone leave the other manager’s reason to accept open.'}
    if state == 'MISSING REQUIRED EVIDENCE' or 'COUNTERPARTY_PROJECTION_UNAVAILABLE' in partner_codes:
        custom_missing = (result.get('personal_value_evidence') or {}).get('availability') in {'partial', 'unavailable'}
        market_missing = (result.get('market_evidence') or {}).get('availability') in {'partial', 'unavailable'}
        issue = ('Some assets lack compatible Market prices.' if market_missing else
                 'Some assets lack a value under your Custom pricing method.' if custom_missing else
                 'Their lineup projections could not be verified.' if 'COUNTERPARTY_PROJECTION_UNAVAILABLE' in partner_codes else
                 'The recorded lineup evidence is incomplete for the decision.')
        change = ('Review the named evidence gaps and evaluate again when compatible evidence is available.' if not custom_missing else
                  'Review the missing inputs in My DTOS before evaluating in Custom again.')
        if goal_needed:
            change += ' This offer also needs a goal to assess the draft-pick trade-off.'
        return {'issue': issue, 'change': change, 'action': 'evidence',
                'detail': ' '.join(blockers) or missing_evidence_guidance(result)}
    if 'STRATEGY_COST_WITHOUT_MATERIAL_BENEFIT' in trace and goal in _GOAL_CHANGES:
        return {'issue': f'The supported benefit does not justify the cost for {goal.title()}.',
                'change': _GOAL_CHANGES[goal], 'action': 'revision'}
    if change := next((_COST_CHANGES[code] for code in trace if code in _COST_CHANGES), None):
        return {'issue': reason, 'change': change, 'action': 'revision',
                'detail': 'Market prices describe value. The other manager decides what they would ask for.'}
    return None
