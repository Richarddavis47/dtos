"""Phone-first historical trade summary and bounded evidence disclosures."""
from src.ui import customer_experience as cx

from html import escape
from src.ui.customer_experience import counted
from urllib.parse import quote
import json
from src.ui.customer_experience import readable_time
from src.ui.market_facts import market_reference_format

CSS = """<style>.trade-timeline{min-width:0;overflow-wrap:anywhere}.trade-timeline .timeline-sides{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr));gap:12px}.trade-timeline summary{cursor:pointer;padding:12px 0;min-height:44px}.trade-timeline summary:focus-visible,.trade-timeline a:focus-visible{outline:2px solid #86efac;outline-offset:3px}.trade-timeline .timeline-events{padding-left:20px}.trade-timeline li{margin:12px 0}.trade-timeline .timeline-asset{margin:12px 0}.trade-timeline .timeline-evidence{font-size:.88rem}.trade-timeline .timeline-evidence pre{white-space:pre-wrap;overflow-wrap:anywhere}.trade-timeline .timeline-link{display:inline-block;padding:8px 0}.trade-timeline .timeline-state{border-left:3px solid #86efac;padding-left:12px}</style>"""


def render_source_coverage(coverage):
    rows = []
    for season in coverage.get('seasons', []):
        parts = []
        for key in ('transactions', 'matchups'):
            family = season.get(key)
            if not isinstance(family, dict):
                parts.append(f'{key.title()}: acquisition periods unavailable in compact evidence')
                continue
            parts.append(f'{key.title()}: ' + '; '.join(
                f"{state.replace('_', ' ')}: {', '.join(map(str, family.get(state, []))) or 'none'}"
                for state in ('observed', 'observed_empty', 'unavailable', 'unacquired', 'malformed')))
        families = season.get('families')
        if isinstance(families, dict):
            parts.append('; '.join(f"{key.replace('_', ' ')}: {value.replace('_', ' ')}" for key, value in families.items()))
        parts.extend(season.get('optional_field_limitations', []))
        rows.append('<li><b>' + escape(str(season['season'])) + '</b>' + ''.join('<p>' + escape(part) + '</p>' for part in parts) + '</li>')
    return ('<details class="card timeline-evidence" style="overflow-wrap:anywhere"><summary style="min-height:44px">Source coverage · '
            + str(len(rows)) + ' retained season(s)</summary><p>Acquired periods are source observations; observed-empty periods were retrieved and contained no rows. Unavailable, malformed and unacquired periods are not empty history. Structural cache validity does not establish complete source acquisition.</p><p>Season roster snapshots are not weekly rosters. Branch gaps and absent weekly scores remain unavailable.</p><ul>'
            + ''.join(rows) + '</ul></details>')


def render_production(rows, league, generation, transaction_id=''):
    def points(value):
        return 'No verified score' if value is None else f'{value:.2f}'
    cards = []
    for row in rows:
        period = row.get("period")
        outcome = ""
        if period:
            outcome = (f"<p>After this trade · {period['points']:.2f} points across {counted(period['weeks'], 'recorded regular-season week')} "
                       "on this roster. Arrival, exit and later return periods are excluded.</p>")
            if period['tracked'] == period['weeks']:
                outcome += f"<p>Scoring lineup · {period['starter_points']:.2f} points in {counted(period['starts'], 'start')}.</p>"
        if row.get("current_price") is not None:
            outcome += f"<p>Neutral Market today · {row['current_price']:g} points. This price is separate from the trade-time comparison.</p>"
        if outcome:
            outcome += "<p>Broader franchise record below. These samples overlap. Do not add them together.</p>"
        observations = ''.join(f"<li>{r['season']} Week {r['week']} · {escape(r['role'])} · {points(r['points'])}{' · score conflict' if r['conflict'] else ''}</li>" for r in row['observed_weeks'])
        intervals = ''.join('<li>' + (cx.exact_time(i.get('acquired_at')) if i.get('acquired_at') else 'Acquisition time unavailable') + ' → '
                            + (cx.exact_time(i.get('disposed_at')) if i.get('disposed_at') else 'No verified exit time') + ' · '
                            + escape(i['reconciliation_status'].replace('_', ' ')) + '</li>' for i in row['ownership_intervals'])
        cards.append(f'''<article class="card"><h4>{escape(row['name'])} · {escape(row['recipient'])}</h4>{outcome}
<p><b>Known observed roster subtotal: {points(row['observed_roster_points'])}</b></p><p>Started: {points(row['started_points'])} · Explicit bench: {points(row['bench_points'])} · Unknown role: {points(row['unknown_role_points'])}</p>
<p>{row['scored_observations']} scored / {row['membership_observations']} observed franchise-week memberships · {row['supported_starts']} supported starts · {row['unknown_role_observations']} unknown roles · {row['missing_score_observations']} missing/conflicted scores.</p>
<p>{escape(row['scope'])}</p><p><b>Full holding-period benefit could not be calculated.</b> {escape(row['limitation'])}</p>
<details><summary>Observed weeks and independent ownership intervals</summary><ul>{observations or '<li>No scored roster weeks admitted.</li>'}</ul><h5>Intervals · not a continuous ownership guarantee</h5><ul>{intervals or '<li>Ownership interval evidence unavailable.</li>'}</ul></details></article>''')
    return f'<section data-production-result data-trade="{escape(transaction_id, quote=True)}" data-league="{escape(league, quote=True)}" data-generation="{escape(generation, quote=True)}">' + (''.join(cards) or '<p>No supported recipient player-week scoring evidence is available.</p>') + '<p>Scores are Sleeper actual observations. Season totals, projections, current value and championships are separate; no causal trade credit is calculated.</p></section>'


def readable_trade_reference(reference, graph):
    reference = str(reference)
    resolved = graph.trade_reference(reference)
    action = ('<a class="ds-action" href="' + escape(resolved['url'], quote=True) + '">' + escape(resolved['label']) + '</a>') if resolved else '<p>Source reference · supported trade destination unavailable.</p>'
    return action


def _quote_age(seconds):
    from math import isfinite
    if type(seconds) not in (int, float) or not isfinite(seconds) or seconds < 0:
        return 'Age unavailable'
    if seconds == 0:
        return 'Observed at the recorded trade instant'
    if seconds < 1:
        return 'Less than a second before the trade'
    for size, unit in ((86400, 'day'), (3600, 'hour'), (60, 'minute')):
        if seconds >= size:
            count = int(seconds // size)
            return f"{count} {unit}{'s' if count != 1 else ''} before the trade"
    count = int(seconds)
    return f"{count} second{'s' if count != 1 else ''} before the trade"


_PACKAGE_PRICE_REASONS = {
    "provider_timestamp_unavailable": "the trade time could not be verified.",
    "historical_market_package_empty": "there are no eligible player or pick records.",
    "historical_market_package_incomplete": "some assets lack an eligible pre-trade price.",
    "historical_market_comparison_identity_unavailable": "the price basis could not be verified for every quote.",
    "historical_market_value_concept_not_market": "the quoted values do not all measure Market price.",
    "historical_market_quote_not_decision_eligible": "the quote timing does not meet the pre-trade cutoff.",
    "historical_market_observation_time_unavailable": "a quote time could not be verified.",
    "historical_market_source_context_normalization_or_concept_incompatible": (
        "the quotes do not share a compatible provider, format or price scale."
    ),
}


def _package_price_summary(evidence, model, *, has_faab):
    if has_faab:
        reason = "waiver budget is separate from player and pick prices."
    elif model.get("unresolved_consideration"):
        reason = "some original consideration could not be verified."
    elif evidence.get("reason") in _PACKAGE_PRICE_REASONS:
        reason = _PACKAGE_PRICE_REASONS[evidence["reason"]]
    elif evidence.get("fairness_state") == "comparable_exact_evidence":
        totals = evidence["side_totals"]
        return "Comparable recorded quotes at the trade time · " + " · ".join(
            f'{p["name"]} received {totals[p["id"]]:g} Market points'
            for p in model["participants"] if p.get("id") in totals
        ) + "."
    elif evidence.get("side_totals"):
        reason = "the figures are dated estimates and whole-package freshness was not verified."
    else:
        reason = "a priced package could not be verified for each side."
    return "Package totals are not shown because " + reason


def _quote_card(row, label):
    def safe(value):
        return escape(str(value))
    identity = row.get('comparison_identity')
    units = 'Price scale not verified'
    if identity and identity[0] in {'canonical_market', 'external_market_normalized_index'}:
        units = 'DTOS Market points'
        if identity[1] == '0-1000':
            units += ' on a scale from 0 to 1,000'
    contexts = []
    if identity:
        try:
            formats = json.loads(identity[2])
            for source in formats:
                contexts.append(f"{source.get('provider')} · " + market_reference_format(source.get('format'), source.get('details')))
        except (ValueError, TypeError, AttributeError):
            pass
    providers = row.get('provider_evidence') or (row.get('retained_observation') or {}).get('provider_evidence') or []
    names = ', '.join(dict.fromkeys(str(p.get('provider') or 'Source not recorded') for p in providers)) or 'No price on an eligible basis'
    raw = ''.join('<li>' + safe(p.get('provider') or 'Source not recorded') + ' · provider price '
                  + safe(p['raw_value'] if p.get('raw_value') is not None else 'not recorded')
                  + ' · observed ' + safe(readable_time(p.get('observed_at'))) + '</li>' for p in providers)
    value = 'No comparable value' if row.get('value') is None else str(row['value'])
    confidence = row.get('source_quote_confidence')
    if confidence is None:
        confidence = (row.get('retained_observation') or {}).get('source_confidence')
    from src.core.history_context.timestamps import canonical_utc_timestamp
    attachment_reference = row.get('retained_attachment_at')
    # This legacy field can contain an event ID. Only the timestamp contract's
    # ISO representation establishes a retained attachment clock.
    attachment_time = canonical_utc_timestamp(attachment_reference) if isinstance(attachment_reference, str) and 'T' in attachment_reference else None
    attachment = ('<p>Saved assessment attached <time datetime="' + safe(attachment_time) + '">' + safe(readable_time(attachment_time)) + '</time>.</p>' if attachment_time
                  else '<p>The saved attachment date could not be verified.</p>' if attachment_reference else '')
    status = ('Exact recorded observation' if row.get('match_state') == 'EXACT'
              else 'Dated estimate · not an exact trade-time quote' if row.get('value') is not None else 'Value withheld')
    observed = readable_time(row.get('observed_at'))
    exact = row.get('observed_at') if observed != 'Time not recorded' else None
    observation = f'<time datetime="{safe(exact)}">{safe(observed)}</time>' if exact else safe(observed)
    age = ('<p>Quote age: ' + safe(_quote_age(row.get('quote_age_seconds')))
           + ' · oldest admitted provider observation.</p>') if row.get('value') is not None else ''
    return f'''<li class="timeline-quote"><h4>{safe(row.get('asset_name') or label)}</h4><p><b>{safe(value)}</b> · {safe(status)}</p>
<p>Source: {safe(names)} · {safe(units)}</p>{age}<p>Quote observed: {safe(readable_time(row.get('observed_at')))}</p>
<p>{safe(row.get('admission_reason') or 'No admitted quote; original trade time or source evidence is unavailable.')}</p>
<details class="timeline-evidence"><summary>Source details and excluded observations</summary>
<p>Source format: {safe(' · '.join(contexts) or 'Reference format not verified')}. Provider format is not proof of exact historical league-format parity.</p>
<p>Quote observed {observation} · Source known to DTOS {safe(readable_time(row.get('source_knowledge_at')))}</p>{attachment}
<p>Comparison temporal confidence: {safe(row.get('temporal_confidence')) if row.get('value') is not None else 'Not eligible for comparison'} · Source observation confidence: {safe(confidence if confidence is not None else 'Unavailable')}. Ineligibility does not imply zero source confidence. Confidence is not a trade outcome probability.</p>
<p>{safe(row.get('limitation') or '') if row.get('match_state') == 'DATED_ESTIMATE' else ''}</p><details><summary>Saved provider quotes</summary><ul>{raw or '<li>No raw quote in available exact asset/context evidence.</li>'}</ul></details></details></li>'''


def render_next_exchanges(model, origin_id):
    """One native disclosure per later deal, shared by all followed receipts."""
    cards = []
    for index, package in enumerate(model.get('next_exchanges') or ()):
        followed = package['followed_branches']
        references = []
        for branch in followed:
            text = escape(branch['label'])
            if branch['converted']:
                text += ' → selected ' + escape(branch['outgoing_label'])
            references.append(text)
        groups = []
        parties = sorted(package['participants'], key=lambda p: not any(b['recipient_id'] == p['id'] for b in followed))
        for party in parties:
            sent, received = [], []
            for move in package['movements']:
                marker = ' · followed asset' if any(b['outgoing_asset_id'] == move['asset_id']
                    and b['recipient_id'] == party['id'] for b in followed) else ' · other package asset'
                text = '<li>' + escape(move['label'])
                if move['sender']['id'] == party['id']:
                    sent.append(text + marker + ' → ' + escape(move['receiver']['name']) + '</li>')
                if move['receiver']['id'] == party['id']:
                    received.append(text + ' ← ' + escape(move['sender']['name']) + '</li>')
            empty = '<li>No supported movement recorded for this side; completeness is not established.</li>'
            groups.append('<article><h4>' + escape(party['name']) + '</h4><p><b>Sent</b></p><ul>'
                + (''.join(sent) or empty) + '</ul><p><b>Received</b></p><ul>'
                + (''.join(received) or empty) + '</ul></article>')
        note = ('The full return was for this package. It is not attributed to the followed asset alone.'
                if package['complete'] else 'The full package return is unknown. Only supported movements are shown.')
        link = package['url'] + '?from_trade=' + quote(origin_id, safe='')
        cards.append(f'''<section class="card next-exchange" id="next-exchange-{index}">
<h4>Later included in this trade</h4><p>{'; '.join(references)}</p>
<p>{escape(readable_time(package['occurred_at']))} · {escape(' ↔ '.join(p['name'] for p in package['participants']))}</p>
<p>{escape(note)}</p><details><summary>See the later trade’s package</summary>
<div class="timeline-sides">{''.join(groups)}</div>
{''.join('<p>' + escape(reason) + '</p>' for reason in package['limitations'])}
<p>Manager names are season observations, not verified trade-time decision-makers. This is an observed continuation; missing history may conceal other movements. No value or production is divided among package assets.</p>
<a class="timeline-link" href="{escape(link, quote=True)}">Review the full later trade</a>
<details><summary>Package source</summary><p>Sleeper completed trade · recorded at <time datetime="{escape(package['occurred_at'])}">{cx.readable_time(package['occurred_at'])}</time>.</p></details>
</details></section>''')
    return '<section class="next-exchanges"><h3>Next observed exchanges</h3>' + ''.join(cards) + '</section>' if cards else ''


def render_timeline(model, dossier, *, return_url="/transactions", origin_id=None, outcome=""):
    origin_id = origin_id or dossier['transaction_id']
    def safe(v):
        return escape(str(v))

    def href(v):
        return escape(str(v), quote=True)

    def people(rows):
        return ", ".join(safe(r["name"]) for r in rows) or "Unresolved franchise"

    groups = {p['id']: {'party': p, 'sent': [], 'received': []} for p in model['participants']}
    summary = []
    trails = []
    branches = []
    for branch in model["branches"]:
        link = f"<a class='timeline-link' href='{href(branch['url'])}?from_trade={quote(origin_id, safe='')}'>{safe(branch['label'])}</a>"
        summary.append(
            f"<li>{link}<div>{people(branch['sent_by'])} → {people(branch['received_by'])}</div></li>"
        )
        for direction, field in (('sent', 'sent_by'), ('received', 'received_by')):
            for party in branch[field]:
                if party['id'] in groups:
                    groups[party['id']][direction].append(f'<li>{link}</li>')
        moves = []
        for m in branch["events"]:
            owners = f"{safe(', '.join(m['from_names']) or 'Source')} → {safe(', '.join(m['to_names']) or 'Left roster')}"
            action = (
                f"<a class='timeline-link' href='{href(m['trade_url'])}?from_trade={quote(origin_id, safe='')}'>Open subsequent trade</a>"
                if m["trade_url"]
                else ""
            )
            selected = (
                f"<a href='{href(m['selected_player_url'])}?from_trade={quote(origin_id, safe='')}'>{safe(m['selected_player_label'])}</a>"
                if m.get("selected_player_url")
                else ""
            )
            when = (
                (cx.readable_time(m["occurred_at"]) if m["occurred_at"] else None)
                or f"Between {cx.readable_time(m['time_bounds'][0])} and {cx.readable_time(m['time_bounds'][1])} · exact selection time unavailable"
            )
            moves.append(
                f"<li><b>{safe(m['type'].replace('_', ' ').title())}</b> · {safe(when)}<p>{safe(m['asset_label'])} {selected}</p><p>{owners}</p>{action}<p class='muted'>{safe(m['package_note'] or m['evidence'])}</p><details><summary>Event source</summary><p>{safe(m['source_league_id'])} · {safe(m['source_record_id'])}</p></details></li>"
            )
        warnings = "".join(
            f'<p class="muted">{safe(x)}</p>' for x in branch["limitations"]
        )
        endpoint = branch.get('converted_asset') or {}
        current_state = ''
        if endpoint:
            current_state = f"<p class='timeline-state'>Pick consumed → <a class='timeline-link' href='{href(endpoint['url'])}?from_trade={quote(origin_id, safe='')}'>{safe(endpoint['name'])}</a> · Current observed owner: {safe(endpoint.get('current_observed_owner_name') or 'Unavailable')} · as of {cx.exact_time(endpoint.get('as_of'))}.</p>"
        elif branch.get('current_observed_owner'):
            current_state = f"<p>Current observed owner: {safe(branch.get('current_observed_owner_name') or 'Unavailable')} · as of {cx.exact_time((branch.get('current_owner_observation') or {}).get('as_of'))}.</p>"
        follow = branch.get('next_exchange') or {}
        if follow.get('trade_id'):
            index = next(i for i, p in enumerate(model['next_exchanges']) if p['trade_id'] == follow['trade_id'])
            current_state += f'<p><a class="timeline-link" href="#next-exchange-{index}">See the next observed exchange</a></p>'
        elif follow.get('reason'):
            warnings += '<p class="muted">Next exchange: ' + safe(follow['reason']) + '</p>'
        # Summarize the existing bounded lineage. Never infer an individual return
        # from the other assets in a package, or traverse additional history here.
        if moves:
            steps = []
            for event in branch['events'][:4]:
                date = readable_time(event['occurred_at']) if event['occurred_at'] else 'Selection date uncertain'
                target = event.get('selected_player_label') or ', '.join(event['to_names']) or 'Left roster'
                steps.append(f'<li>{safe(date)} · {safe(event["asset_label"])} → {safe(target)}</li>')
            trails.append(f'<li><b>{safe(branch["label"])}</b> · received by {people(branch["received_by"])}'
                          f'<ol>{"".join(steps)}</ol><a class="timeline-link" href="#asset-trail-{len(branches)}">'
                          'See all recorded events and sources</a></li>')
        last = branch.get('last_verified_event')
        last_note = f"<p>Last admitted event: {safe(last['type'].replace('_', ' '))} · {cx.exact_time(last.get('occurred_at')) if last.get('occurred_at') else 'bounded draft time'} · {safe(', '.join(last.get('to_names') or []) or 'Ownership exit')}.</p>" if last else ''
        branches.append(
            f"<section class='card' id='asset-trail-{len(branches)}'><b>{safe(branch['label'])}</b>{current_state}{last_note}<details class='timeline-asset'><summary>{len(moves)} supported subsequent events · {safe(branch['state'])}</summary><ol class='timeline-events'>{''.join(moves) or '<li>No later event admitted from prepared evidence; this is not proof of no movement.</li>'}</ol>{warnings}</details></section>"
        )
    evidence = dossier["trade_time_intelligence"]
    for movement in model.get("faab_movements") or ():
        amount = format(movement["amount"], "g")
        summary.append(
            f"<li class='timeline-faab'><b>{safe(amount)} FAAB</b><div>{safe(movement['sent_by']['name'])} → {safe(movement['received_by']['name'])}</div><details><summary>FAAB source</summary><p>{safe(movement['provenance'])}</p></details></li>"
        )
    package_policy = ("Individual retained quotes use their recorded basis. They do not certify historical "
                      "league-format parity, whole-package freshness or the quality of the decision.")
    price_text = _package_price_summary(evidence, model, has_faab=bool(dossier.get("faab")))
    labels = {b['asset_id']: b['label'] for b in model['branches']}
    quotes = [_quote_card(row, labels.get(row['asset_id'], 'Asset identity unavailable')) for row in evidence['assets']]
    from src.ui.club import crest
    from src.ui.collection import section_links
    links = section_links("Trade evidence", (("Exchange", "#exchange"), ("Ownership", "#recorded-path"),
                                             ("Prices", "#past-prices")))
    participants = ''.join(f"<article class='card'><header class='record-heading'>{crest(g['party']['name'])}<h3>{safe(g['party']['name'])}</h3></header><p>Season-observed manager: {safe(g['party']['manager'] or 'Unavailable')}</p><h4>Sent</h4><ul>{''.join(g['sent']) or '<li>No supported player/pick transfer displayed.</li>'}</ul><h4>Received</h4><ul>{''.join(g['received']) or '<li>No supported player/pick transfer displayed.</li>'}</ul></article>" for g in groups.values())
    cash = [item for item in summary if "class='timeline-faab'" in item]
    unresolved = ''.join('<li>' + safe(item['label']) + ' · '
                         + safe((item.get('sender') or {}).get('name') or 'Sender unavailable') + ' → '
                         + safe((item.get('receiver') or {}).get('name') or 'Receiver unavailable')
                         + '. Exact lineage and price unavailable; no asset destination is invented.</li>'
                         for item in model.get('unresolved_consideration', []))
    if unresolved:
        participants += '<article class="card"><h4>Unresolved original consideration</h4><ul>' + unresolved + '</ul></article>'
    production_url = f"/trades/history/{quote(dossier['transaction_id'], safe='')}/production?generation={quote(model.get('generation') or '', safe='')}"
    production = f'''<details class="card" data-trade="{href(dossier['transaction_id'])}" data-production-endpoint="{href(production_url)}" data-league="{href(model['league_id'])}" data-generation="{href(model.get('generation') or '')}"><summary>Supported production · recipient roster weeks and interval limits</summary><div data-production-content aria-live="polite">Open to retrieve existing scoring evidence. Complete holding-period benefit may remain unavailable.</div></details><script defer src="/static/js/history-production.js"></script>'''
    back_label = ('Back to original trade timeline' if return_url.startswith('/trades/history/')
                  else 'Back to Home' if return_url == '/' else 'Back to Decision History'
                  if return_url.startswith('/front-offices/decisions') else 'Back to transaction history')
    trail = ('<details class="card trade-trail"><summary>What this trade turned into</summary>'
             '<p>First recorded steps for each asset with later activity. A bundled return belongs to the whole '
             'package. These events cannot tell us who won.</p><ul>' + ''.join(trails) + '</ul></details>'
             if trails else '<p>No later player or pick movements verified in the prepared history.</p>')
    trade_date = readable_time(model.get('occurred_at'))
    precise_date = (f'<p>Exact transaction timestamp: {cx.exact_time(model["occurred_at"])}</p>'
                    if trade_date != 'Time not recorded' else '')
    return (
        CSS
        + f'''<section class="trade-timeline"><a class="back" href="{href(return_url)}">← {back_label}</a><h2>Original completed trade</h2><p><b>{safe(model["league_name"])} · {safe(model["season"])} · {safe(trade_date)}</b></p>{links}<section id="exchange"><h3>Assets sent and received</h3><p>{safe(' ↔ '.join(p['name'] for p in model['participants']))}</p><div class="timeline-sides">{participants}</div>{'<h4>FAAB consideration</h4><ul>' + ''.join(cash) + '</ul>' if cash else ''}<details><summary>Historical manager context</summary><p>Managers are season observations; exact trade-time takeover timing is not established.</p></details></section>{outcome}{trail}{render_next_exchanges(model, origin_id)}<h3 id="recorded-path">What happened next</h3><p>Recorded movements and the latest observed owner are shown separately. Gaps do not establish continuous ownership.</p>{"".join(branches)}{production}<section class="card" id="past-prices"><h3>At the time: Market evidence</h3><p>{evidence.get('valued_assets', 0)} / {evidence.get('total_assets', 0)} player and pick assets have eligible individual pre-trade prices.</p><p>{safe(price_text)}</p><p>Historical grades: RETAINED / NOT REVALIDATED. These prices do not judge the manager’s decision.</p><details class="timeline-evidence"><summary>Prices, dates and limitations</summary><p>{safe(package_policy)}</p><ul>{"".join(quotes)}</ul><p>Trade reference date {safe(trade_date)}. Current prices and later lineup results are separate.</p></details></section>{render_source_coverage(model.get('source_coverage') or {})}<details class="card timeline-evidence"><summary>Source provenance and branch limitations</summary>{precise_date}<p>Current-owner as-of dates, where recorded, describe DTOS Sleeper retrieval/sync observations, not acquisition or ownership-change times. Missing intervals do not establish uninterrupted ownership.</p>{"".join("<p>" + safe(x) + "</p>" for x in model["limitations"])}</details></section>'''
    )


def render_ownership_events(events, *, graph=None, from_trade=None):
    groups = {}
    for event in events:
        parent = event.get("parent_id") or event["event_id"]
        groups.setdefault((parent, event["asset_id"]), []).append(event)
    items = []
    for (parent, _asset), rows in groups.items():
        first = rows[0]
        outgoing = sorted(
            {
                str(r["from_franchise_id"]).rsplit(":", 1)[-1]
                for r in rows
                if r.get("from_franchise_id")
            }
        )
        incoming = sorted(
            {
                str(r["to_franchise_id"]).rsplit(":", 1)[-1]
                for r in rows
                if r.get("to_franchise_id")
            }
        )
        action = (
            f'<a class="ds-action" href="/trades/history/{quote(parent.rsplit("-", 1)[-1], safe="")}{"?from_trade=" + quote(from_trade, safe="") if from_trade else ""}">View trade trail</a>'
            if parent.startswith("TRADE-")
            else ""
        )
        if graph:
            outgoing = [graph.franchise_label(f'{graph.league_id}:franchise:{f}', first['season']) for f in outgoing]
            incoming = [graph.franchise_label(f'{graph.league_id}:franchise:{f}', first['season']) for f in incoming]
        items.append(f"<li>{cx.exact_time(first.get('occurred_at'))} · {escape(first['event_type'].replace('_', ' ').title())} · {escape(', '.join(outgoing) or 'Source')} → {escape(', '.join(incoming) or 'Left roster')} · {escape(first['event_status'])} {action}</li>")
    return "".join(items)
