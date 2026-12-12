"""Presentation adapters; no provider reads, scoring or historical reconstruction."""
from hashlib import sha256
import json

from src.core.explanations import (
    Availability as A, EvidenceContext, EvidenceItem, EvidenceKind as K,
    Explanation, Statement,
)
from src.ui.market_facts import market_reference_format


def _build(subject, family, league_id, scope, rows, conclusion, *, limits=(), advanced=()):
    # Some accepted reports have no single upstream generation (e.g. source
    # projection plus context). This is explicitly a PRESENTATION fingerprint,
    # not a fabricated source generation, timestamp or freshness observation.
    fingerprint = sha256(json.dumps([scope, rows, conclusion, limits, advanced], sort_keys=True, default=str).encode()).hexdigest()
    ctx = EvidenceContext(family + '_presentation', scope, fingerprint, 'accepted-view-v1', league_id)
    evidence = tuple(EvidenceItem(key, label, kind, ctx, key, unit,
        state or (A.UNAVAILABLE if value is None else A.AVAILABLE), None if value is None else str(value))
        for key, label, value, unit, kind, state in rows)
    return Explanation(subject, league_id, (ctx,), evidence,
        Statement(conclusion[0], conclusion[1], (rows[0][0],)),
        limitations=tuple(Statement(code, text, (key,)) for code, text, key in limits),
        advanced=tuple(Statement(code, text, (key,)) for code, text, key in advanced))


def row(key, label, value, unit='classification', kind=K.DERIVED, state=None):
    return key, label, value, unit, kind, state


def player_projection_explanation(view):
    rows = [row('projection', f"Week {view['week']} Sleeper projection",
                view['display'] if view.get('value') is not None else None, 'fantasy points', K.SOURCE),
            row('confidence', 'Projection evidence confidence', view.get('confidence'), 'source evidence support')]
    limits = [('PROJECTION_UNAVAILABLE', view.get('reason') or 'No supported projection is available for this week.', 'projection')] if view.get('value') is None else []
    return _build('Projection context', 'projection', view.get('league_id'),
        f"player:{view['player_id']}/season:{view.get('season')}/week:{view['week']}/source:{view.get('generation')}", rows,
        ('WEEKLY_SOURCE_CONTEXT', 'League-scored weekly expectation, not dynasty value.'), limits=limits)


def player_profile_explanation(report, *, league_id, previous=None):
    from src.ui.player_dossier_text import outlook_text
    profile = report.profile
    rows = [row('identity', 'Player', profile.name, 'player identity', K.SOURCE),
            row('team', 'Current NFL team', profile.nfl_team, 'NFL team', K.SOURCE),
            row('age', 'Age / lifecycle input', profile.age, 'years', K.SOURCE),
            row('status', 'Reported availability/status', profile.injury_status, 'source status', K.SOURCE)]
    if report.core_values.market.score is not None:
        rows.append(row('market', 'Profile Market acquisition price', report.core_values.market.score,
                        f'normalized Market 0–{report.core_values.market.scale_maximum}'))
    if report.long_term_outlook:
        rows.append(row('longevity_context', 'Long-term outlook limits', outlook_text(report.long_term_outlook),
                        'scoped outlook', K.INTERPRETATION))
    if report.value_profile is not None:
        rows.append(row('roster_role', 'Current roster contribution role', report.value_profile.lineup.role,
                        'roster role'))
    # Consume accepted non-projection production facts only. Current-week
    # projection values remain exclusively in the dynamic weekly panel.
    units = {
        'Season Average': 'Sleeper points per completed-week score observation',
        'Previous Season Average': 'Sleeper points per completed-week score observation',
        'NFLverse targets per observed game': 'targets per observed NFLverse game',
        'NFLverse carries per observed game': 'carries per observed NFLverse game',
    }
    for index, evidence in enumerate(report.core_values.redraft.evidence):
        if evidence.factor in units and (previous is None or evidence.factor != 'Previous Season Average'):
            rows.append(row(f'production.{index}', evidence.factor,
                            evidence.observed_value if evidence.available else None,
                            units[evidence.factor]))
    if previous is not None:
        value = previous.get('points_per_observation')
        label = f'{previous["season"]} season average' if previous.get('season') else 'Previous season'
        if value is not None:
            from src.core.player_value_projection.sleeper_actuals import actual_display
            detail = f'{actual_display(value)} across {previous["scored_observation_count"]} retained scores'
        else:
            detail = previous['reason']
        rows.append(row('production.previous', label, detail, units['Previous Season Average']))
    return _build('Player evidence context', 'player', league_id, f'player:{profile.player_id}', rows,
        ('PLAYER_EVIDENCE_SCOPE', 'Market price, demonstrated production and weekly expectation answer different questions.'))


def market_explanation(detail, trend, *, league_id):
    asset = detail['asset']
    rows = [row('price', 'Current acquisition price', asset['values'].get('market_value'), 'normalized Market 0–1000')]
    incompatible = bool(trend.get('comparison_reasons')) or trend.get('direction') == 'not_comparable'
    direction = trend.get('direction')
    comparable = not incompatible and direction in ('rising', 'falling', 'stable', 'volatile')
    supported_difference = not incompatible and trend.get('magnitude') is not None
    rows.append(row('trend', 'Observed Market trend', direction if comparable else None,
                    state=A.AVAILABLE if comparable else A.NO_COMPARABLE_EVIDENCE))
    rows.append(row('as_of', 'Trend observation boundary', trend.get('as_of'), 'as-of timestamp'))
    if supported_difference:
        rows.append(row('price_difference', 'Observed price difference', trend['magnitude'],
                        'Market points (0–1000)' if trend.get('comparison_units') == '0-1000' else 'observed units'))
    for name, label in (('comparison_scope', 'Comparison scope'),
                        ('comparison_start_at', 'Comparison starts'),
                        ('comparison_end_at', 'Comparison ends')):
        if trend.get(name) is not None:
            rows.append(row(name, label, trend[name]))
    rows.append(row('confidence', 'Trend evidence confidence', trend.get('confidence'), 'evidence support'))
    selected_evidence = (trend.get('provenance') or {}).get('current_evidence') or {}
    for index, provider in enumerate(selected_evidence.get('providers') or ()):
        rows.append(row(f'selected_provider.{index}', 'Current Market price provider',
                        provider, 'selected current price source', K.SOURCE))
    for index, provider in enumerate(detail.get('providers') or []):
        if isinstance(provider, str):
            rows.append(row(f'provider.{index}', 'Provider catalogue entry', provider, 'provider identity', K.SOURCE))
        elif isinstance(provider, dict):
            for field, label in (('provider', 'Provider catalogue entry'), ('market_format', 'Provider format'),
                                 ('source_updated_at', 'Provider update time'), ('retrieved_at', 'Retrieval time')):
                if provider.get(field) is not None:
                    value = market_reference_format(provider[field], provider.get('format_details')) if field == 'market_format' else provider[field]
                    rows.append(row(f'provider.{index}.{field}', label, value, 'provider metadata', K.SOURCE))
    # Never promote generic rank or result-list position into a global rank.
    limits = []
    if trend.get('current_qualification'):
        limits.append(('CURRENT_COMPARISON_SCOPE', trend['current_qualification'], 'trend'))
    if rows[0][2] is None:
        limits.append(('MARKET_UNAVAILABLE', 'Current acquisition-price evidence is unavailable, not zero.', 'price'))
    if not comparable:
        limits.append(('MARKET_NOT_COMPARABLE' if incompatible else 'MARKET_HISTORY_INSUFFICIENT',
            'Historical observations cannot support a comparable trend.' if incompatible else
            'More evidence is needed to classify the trend; the supported price difference is shown separately.' if supported_difference else
            'There is not enough comparable history to describe movement.', 'trend'))
    boundary_text = {
        'METHODOLOGY_VERSION_CHANGED': 'DTOS methodology changed. This boundary is not a player price surge or decline.',
        'COMPARABLE_HISTORY_UNAVAILABLE': 'Required comparison identity or history is unavailable; missing coverage is not stable performance.',
        'INCOMPATIBLE_OBSERVATION_BOUNDARY': 'Provider, format, scale or observation context is incompatible across this boundary; no numeric movement is claimed.',
        'CONFLICTING_SOURCE_GENERATION': 'Conflicting prices share a source identity; numerical movement is unavailable.',
    }
    for code in dict.fromkeys(trend.get('comparison_reasons') or ()):
        if code in boundary_text:
            limits.append((code, boundary_text[code], 'trend'))
    return _build('Market evidence explained', 'market', league_id,
        f"asset:{asset['asset_id']}/generation:{detail.get('market_generation')}/method:{trend.get('method_version')}", rows,
        ('MARKET_PRICE_SCOPE', 'Market price describes acquisition-price evidence, not intrinsic player worth.'), limits=limits,
        advanced=[('MOVEMENT_NOT_CAUSE', 'An observed trend does not by itself establish why the price changed.', 'trend')] if comparable else [])


def pick_explanation(pick, market, *, league_id, franchise_names=None):
    if pick.get('league_id') not in (None, league_id):
        raise ValueError('Pick explanation league mismatch')
    quote = market.get('quote') or {}
    names = franchise_names or {}
    market_basis = {'generic_round': 'Generic round price', 'exact_slot': 'Exact slot price',
                    'projected_range': 'Estimated tier price'}.get(quote.get('pick_type'))
    rows = [row('year', 'Draft year', pick.get('year', pick.get('season')), 'year', K.SOURCE),
            row('round', 'Round', pick.get('round'), 'round', K.SOURCE),
            row('original', 'Original franchise', names.get(str(pick.get('original_roster_id'))), 'franchise name', K.SOURCE),
            row('owner', 'Current owner', names.get(str(pick.get('current_owner_id', pick.get('owner_id')))), 'franchise name', K.SOURCE),
            row('price', 'Pick acquisition price', market.get('normalized_market_price'), 'normalized Market 0–1000'),
            row('quote', 'What the price measures', market_basis, 'quoted asset concept', K.SOURCE),
            row('provider', 'Market provider', quote.get('provider'), 'provider identity', K.SOURCE),
            row('range', 'Original franchise’s estimated tier', str(pick.get('projected_range') or 'Unknown').title()),
            row('confidence', 'Confidence in the estimate', str(pick.get('projected_range_confidence') or 'Unknown').title()),
            row('slot', 'Established exact slot', pick.get('exact_slot') if pick.get('exact_slot_established') is True else None, 'draft slot')]
    limits = []
    if market.get('normalized_market_price') is None:
        limits.append(('PICK_MARKET_UNAVAILABLE', 'No supported current Pick Market price is available; no legacy score is substituted.', 'price'))
    if pick.get('projected_range') == 'UNKNOWN':
        limits.append(('PICK_RANGE_UNKNOWN', 'Available evidence does not establish an Early/Mid/Late range.', 'range'))
    return _build('Pick evidence explained', 'pick', league_id,
        f"{rows[0][2]}/{pick.get('round')}/{pick.get('original_roster_id')}/range:{pick.get('range_generation')}/market:{market.get('normalization_generation')}", rows,
        ('PICK_IDENTITY_SCOPE', 'Range follows the original franchise; trading the pick changes its owner, not its origin.'), limits=limits,
        advanced=[('RANGE_CONFIDENCE_SCOPE', 'Range confidence measures uncertainty about the projected slot, not whether the pick is good or bad.', 'confidence'),
                  ('QUOTE_CONCEPT_SCOPE', 'A generic Market quote is not an Early/Mid/Late forecast.', 'quote')])


def pick_reconciliation_label(status):
    return {
        'current_source_transition_unresolved': 'The link to the current holder could not be verified',
        'uncertain_chronology': 'Some transfers could not be put in date order',
        'ownership_chain_gap': 'Some ownership transfers are missing',
        'verified': 'Supported ownership history',
        'no_historical_events': 'No past ownership events are recorded',
    }.get(status, 'The available records do not establish an ownership history')


def pick_history_explanation(dossier, *, league_id, franchise_names):
    original_id = dossier.get('original_franchise_id')
    original = dossier.get('original_franchise_season_label') or franchise_names.get(original_id)
    chain = [franchise_names.get(key) or 'Team name not recorded' for key in dossier.get('owner_chain') or ()]
    year, round_number = dossier.get('season'), dossier.get('round')
    identity = f'{year} Round {round_number}' if year and round_number else None
    rows = [row('identity', 'Historical pick', identity, 'draft year and round', K.SOURCE),
            row('original', 'Original franchise', original, 'franchise name', K.SOURCE),
            row('chain', 'Recorded holders', ' → '.join(chain) or None, 'franchise names', K.SOURCE),
            row('reconciliation', 'Ownership history', pick_reconciliation_label(dossier.get('reconciliation_status')))]
    limits = [('OWNERSHIP_CHAIN_GAP', 'The retained ownership chain has missing transfer links; it is not a complete history.', 'chain')] if dossier.get('ownership_chain_gaps') else []
    return _build('Pick history explained', 'pick_history', league_id, dossier['pick_id'], rows,
        ('HISTORICAL_OWNERSHIP', 'Historical transfers remain historical; a return to an earlier owner is retained.'), limits=limits)
