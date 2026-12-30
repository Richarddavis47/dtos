"""Shared readable Market provenance."""
from src.ui import customer_experience as cx
from dataclasses import asdict, is_dataclass
from html import escape
from src.ui.customer_experience import readable_time


def market_reference_format(value, details=None):
    """Render the provider's recorded pricing format without a source identifier."""
    details = details if isinstance(details, dict) else {}
    labels = {
        'fc:12:2qb:ppr': '12-team Superflex PPR reference',
        'dp:2qb': 'DynastyProcess 2-QB reference',
        'dp:1qb': 'DynastyProcess 1-QB reference',
    }
    if value in labels:
        return labels[value]
    lineup = {'dynasty_1qb': 'Dynasty 1-QB', 'dynasty_2qb': 'Dynasty 2-QB'}.get(value)
    if lineup is None:
        return 'Reference format not verified for display'
    teams = details.get('num_teams')
    ppr = details.get('ppr')
    return ' '.join(part for part in (
        f'{teams}-team' if type(teams) is int else '', lineup,
        f'{ppr:g} PPR' if type(ppr) in (int, float) else '', 'reference') if part)


def market_quote_clock_text(source, retrieved) -> str:
    """Keep a provider's own update clock distinct from DTOS's retrieval."""
    source_label = readable_time(source)
    retrieval_label = readable_time(retrieved)
    update = (f'Provider updated {source_label}' if source_label != 'Time not recorded'
              else 'Provider update time unknown')
    if retrieval_label != 'Time not recorded':
        return f'DTOS retrieved {retrieval_label} · {update}'
    return update


def market_fact_html(fact) -> str:
    if fact is None:
        return ""
    row = asdict(fact) if is_dataclass(fact) else fact
    freshness = str(row.get('freshness') or 'unavailable').replace('_', ' ').capitalize()
    fallback = ' · Last valid provider evidence (refresh unavailable)' if row.get('fallback') else ''
    source = row.get('source_updated_at')
    retrieved = row.get('retrieved_at')
    clocks = row.get('source_times') or ()
    time_label = ('See timing by provider' if len(clocks) > 1
                  else market_quote_clock_text(source, retrieved))
    clock_details = clocks or ({'source_updated_at': source, 'retrieved_at': retrieved},)
    provider_times = ''.join(
        '<p>' + (f'<b>{escape(str(clock["provider"]))}</b> · ' if clock.get('provider') else '')
        + f'Provider update timestamp: {cx.exact_time(clock.get("source_updated_at")) if clock.get("source_updated_at") else "Not recorded"} · '
        + f'Retrieval timestamp: {cx.exact_time(clock.get("retrieved_at")) if clock.get("retrieved_at") else "Not recorded"}</p>'
        for clock in clock_details
    )
    reason = row.get('unavailability_reason')
    support = ', '.join(row.get('evidence_coverage') or ()) or 'No supported source'
    return (
        '<div class="market-fact" style="min-width:0;overflow-wrap:anywhere" '
        f'data-market-generation="{escape(str(row.get("generation") or ""), quote=True)}" '
        f'data-market-availability="{escape(str(row.get("availability") or "unavailable"), quote=True)}" '
        f'data-market-freshness="{escape(str(row.get("freshness") or "unavailable"), quote=True)}">'
        f'{f"<p>{escape(reason)}</p>" if reason else ""}'
        f'<small>{escape(freshness + fallback)} · {escape(time_label)}</small>'
        '<details><summary>Market evidence</summary>'
        f'<p>{escape(support)} · Evidence confidence {row.get("confidence", 0)}/100. '
        'Evidence support and freshness; not recommendation or acceptance confidence.</p>'
        f'<p>{escape(str(row.get("warning") or ""))}</p>'
        f'{provider_times}'
        '</details></div>'
    )
