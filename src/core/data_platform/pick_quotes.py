"""Parse provider pick concepts without turning ranges into exact slots."""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from math import isfinite
from typing import Any


def pick_concept(provider: str, label: str, source_id: str | None = None) -> dict[str, Any] | None:
    if provider == 'FantasyCalc':
        match = re.fullmatch(r'(\d{4}) ([1-9]\d*)(?:st|nd|rd|th)(?: \((Early|Mid|Late)\))?', label)
        if not match:
            return None
        year, round_number, band = match.groups()
        expected = f'FP_{year}_{band.lower()}_{int(round_number)-1}' if band else f'FP_{year}_{round_number}'
        if source_id != expected:
            return None
        return {'year': int(year), 'round': int(round_number),
                'pick_type': 'projected_range' if band else 'generic_round',
                'range': band.upper() if band else None, 'exact_slot': None}
    if provider == 'DynastyProcess':
        exact = re.fullmatch(r'(\d{4}) Pick ([1-9]\d*)\.([0-9]{2})', label)
        if exact:
            year, round_number, slot = exact.groups()
            if int(slot) == 0:
                return None
            return {'year': int(year), 'round': int(round_number), 'pick_type': 'exact_slot',
                    'range': None, 'exact_slot': f'{round_number}.{slot}'}
        match = re.fullmatch(r'(\d{4}) (?:(Early|Mid|Late) )?([1-9]\d*)(?:st|nd|rd|th)', label)
        if match:
            year, band, round_number = match.groups()
            return {'year': int(year), 'round': int(round_number),
                    'pick_type': 'projected_range' if band else 'generic_round',
                    'range': band.upper() if band else None, 'exact_slot': None}
    return None


def select_pick_quote(pick: dict[str, Any], quotes: list[dict[str, Any]], *,
                      market_format: str, now: datetime,
                      alternate_format: str | None = None,
                      usable=None,
                      max_age: timedelta = timedelta(hours=48)) -> dict[str, Any]:
    """Select one compatible raw quote, never synthesize consensus or a price.

    The caller supplies the requested provider-format identity, not a team-fit
    multiplier. Raw units are retained; downstream package normalization must
    prove compatibility separately.
    """
    exact = pick.get('exact_slot') if pick.get('exact_slot_established') is True else None
    band = pick.get('projected_range') if pick.get('range_supported') is True and not exact else None
    priorities = [('exact_slot', exact)] if exact else [('projected_range', band)] if band in {'EARLY', 'MID', 'LATE'} else []
    priorities.append(('generic_round', None))
    eligible = []
    exclusions = []
    for quote in quotes:
        reason = None
        if quote.get('provider') not in {'FantasyCalc', 'DynastyProcess'}:
            reason = 'NOT_EXTERNAL_PROVIDER'
        elif quote.get('market_format') != market_format and (not alternate_format or quote.get('market_format') != alternate_format):
            reason = 'FORMAT_INCOMPATIBLE'
        elif quote.get('availability') != 'current':
            reason = 'NOT_CURRENT_EVIDENCE'
        try:
            if isinstance(quote.get('value'), bool) or not isfinite(float(quote['value'])) or float(quote['value']) < 0 or float(quote.get('confidence', 0)) <= 0:
                reason = reason or 'INVALID_VALUE_OR_CONFIDENCE'
            # Source freshness and knowledge time are independently checked.
            retrieved = datetime.fromisoformat(quote['retrieved_at'].replace('Z', '+00:00'))
            source = quote.get('source_updated_at')
            effective = datetime.fromisoformat(source.replace('Z', '+00:00')) if source else retrieved
            if not retrieved.tzinfo or not effective.tzinfo:
                raise ValueError('timezone required')
            if retrieved > now or effective > now or now - effective > max_age or now - retrieved > max_age:
                reason = reason or 'STALE_OR_FUTURE_EVIDENCE'
        except (KeyError, TypeError, ValueError, AttributeError):
            reason = reason or 'INVALID_EVIDENCE'
        if reason:
            exclusions.append({'provider': quote.get('provider'), 'reason': reason})
        else:
            eligible.append(quote)
    for kind, detail in priorities:
        candidates = [q for q in eligible
                      if q.get('year') == pick.get('year', pick.get('season'))
                      and q.get('round') == pick.get('round') and q.get('pick_type') == kind
                      and (kind == 'generic_round' or q.get('exact_slot' if kind == 'exact_slot' else 'range') == detail)]
        # Conflicting same-source snapshots are not resolved by input order.
        for provider in ('FantasyCalc', 'DynastyProcess'):
            rows = [q for q in candidates if q['provider'] == provider]
            if (rows and len({(q['value'], q.get('value_scale'), q.get('source_updated_at'), q['retrieved_at']) for q in rows}) == 1
                    and (usable is None or all(usable(q) for q in rows))):
                return {'availability': 'available', 'evidence_state': 'SINGLE-PROVIDER MARKET',
                        'quote': dict(rows[0]), 'exclusions': exclusions,
                        'freshness_basis': 'provider_update' if rows[0].get('source_updated_at') else 'retrieval_only_source_time_unknown'}
    return {'availability': 'unavailable', 'evidence_state': 'MARKET UNAVAILABLE',
            'quote': None, 'exclusions': exclusions}


def canonical_pick_market(pick: dict[str, Any], market_data: dict[str, Any], *,
                          now: datetime | None = None,
                          market_format: str = 'fc:12:2qb:ppr') -> dict[str, Any]:
    """Read prepared evidence only; no provider work or normalization on requests."""
    from datetime import timezone
    from src.core.valuation.config import NORMALIZATION_VERSION

    def normalized(quote):
        ref = quote.get('normalization_reference') or {}
        value = ref.get('normalized_value')
        try:
            raw = float(quote.get('value'))
        except (ValueError, TypeError):
            return None
        if (ref.get('provider') == quote.get('provider')
                and ref.get('raw_value') == raw
                and ref.get('version') == NORMALIZATION_VERSION and ref.get('generation')
                and ref.get('method') in {'provider_range_linear', 'provider_range_70_percentile_30'}
                and type(value) is int and 0 <= value <= 1000):
            return value
        return None

    year = pick.get('year', pick.get('season'))
    quotes = [q for rows in (market_data.get('pick_quotes') or {}).values() for q in rows
              if q.get('year') == year and q.get('round') == pick.get('round')]
    alternate = 'dp:2qb' if market_format == 'fc:12:2qb:ppr' and (pick.get('range_evidence') or {}).get('two_qb') is True else None
    result = select_pick_quote(pick, quotes, market_format=market_format, alternate_format=alternate,
                               usable=lambda q: normalized(q) is not None,
                               now=now or datetime.now(timezone.utc))
    if pick.get('pick_tier_label'):
        result['tier_label'] = pick['pick_tier_label']
    quote = result['quote']
    value = normalized(quote) if quote is not None else None
    if quote is not None and value is not None:
        return {**result, 'normalized_market_price': value,
                'normalization_generation': quote['normalization_reference']['generation']}
    return {**result, 'availability': 'unavailable', 'evidence_state': 'MARKET UNAVAILABLE',
            'normalized_market_price': None, 'reason': 'NO_VALID_PREPARED_PICK_PRICE'}


def pick_price_text(market):
    """Describe what the quoted price actually measures."""
    if market.get('normalized_market_price') is None:
        return 'No compatible Market price'
    quote = market.get('quote') or {}
    provider = quote.get('provider')
    kind = quote.get('pick_type')
    basis = {
        'fc:12:2qb:ppr': '12-team Superflex PPR reference',
        'dp:2qb': 'DynastyProcess 2QB reference',
    }.get(quote.get('market_format'))
    if kind == 'generic_round':
        label = f'{provider} generic round price · fallback'
    elif kind == 'exact_slot':
        label = f"{provider} exact-slot price · {quote['exact_slot']}"
    elif kind == 'projected_range':
        label = f"{provider} tier price · {quote['range'].title()}"
    else:
        return 'Market price source not recorded'
    return f'{label} · {basis}' if basis else label
