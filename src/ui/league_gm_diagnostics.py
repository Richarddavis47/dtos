"""Progressive, source-qualified league/franchise observations."""
from html import escape

from src.core.gm_behavioral_intelligence.diagnostics import supported_asset_count


CSS = '''<style>.gm-observations{overflow-wrap:anywhere}.gm-observations p{line-height:1.55}.gm-observations summary{cursor:pointer;min-height:44px;display:flex;align-items:center}.gm-observations .gm-row{border-top:1px solid var(--border);padding:10px 0}.gm-observations a{display:inline-flex;align-items:center;min-height:44px}.gm-observations ul{padding-left:20px}.gm-observations h3{margin-bottom:8px}</style>'''


def _text(value):
    return escape(str(value))


def _evidence(report, row=None):
    content = '<p>' + _text(report['coverage']['explanation']) + '</p>'
    if row:
        content += '<p>' + _text(row['attribution']) + '</p>'
        facts = row['franchise']
        if facts.get('composition_unavailable_trades') == facts['trades'] and facts['trades']:
            content += '<p>Consideration unavailable. Player, exact-pick and FAAB totals are not established.</p>'
        elif not facts['trades']:
            content += '<p>No supported completed-trade consideration observed.</p>'
        else:
            def count(direction, kind):
                value = supported_asset_count(facts, direction, kind)
                return value if value is not None else 'Unavailable'
            content += '<p>Original consideration observed: ' + _text(
                f"players received: {count('incoming', 'player')}; moved: {count('outgoing', 'player')}. "
                f"Exact picks received: {count('incoming', 'pick')}; moved: {count('outgoing', 'pick')}. "
                f"Directed FAAB transfers received: {count('incoming', 'faab')}; moved: {count('outgoing', 'faab')}; not Market-priced assets.") + '</p>'
            if facts['incomplete_composition']:
                content += '<p>Asset counts cover supported transfers only; incomplete consideration cannot establish a zero.</p>'
        styles = ', '.join(f'{key}: {count} deals' for key, count in facts['package_style'].items())
        content += '<p>Package asset-count shape: ' + _text(styles or 'Unavailable') + '. Asset count alone does not establish quality or intent.</p>'
        partners = ', '.join(f"{report['teams'].get(rid, {}).get('name', 'Franchise ' + rid)}: {count}" for rid, count in facts['counterparties'].items())
        content += '<p>Observed counterparties: ' + _text(partners or 'None observed') + '.</p>'
        refs = facts['references']
        from src.core.gm_behavioral_intelligence.diagnostics import tendencies
        if text := tendencies(row):
            content += '<p>' + _text(text) + '</p>'
        content += '<p>Sample original trades (up to 12; full retained history remains in Trade Tracker):</p><ul>' + ''.join(
            f'<li><a href="{_text(ref["url"])}">{_text(ref["season"])} · {_text(ref["transaction_id"])}</a></li>' for ref in refs) + '</ul>'
    else:
        for season in report.get('coverage', {}).get('seasons', []):
            content += '<p>' + _text(f"{season['season']}: {len(season['acquired'])} acquired transaction buckets; "
                f"{len(season['unacquired']) + len(season['unavailable']) + len(season['malformed'])} missing or unsupported.") + '</p>'
        content += '<p>Completed events with supported completion clocks: ' + _text(report.get('completed_with_supported_clock', 0)) + '. Creation-only time is not completion time.</p>'
    content += '<ul>' + ''.join('<li>' + _text(note) + '</li>' for note in report.get('limitations', [])) + '</ul>'
    return '<details><summary>Observed facts and coverage</summary>' + content + '</details>'


def _activity(report, roster_id=None):
    from src.core.gm_behavioral_intelligence.activity import activity_text
    activity = (report or {}).get('activity') or {}
    counts = activity.get('total') if roster_id is None else ((activity.get('teams') or {}).get(str(roster_id)) or {}).get('franchise')
    if counts is None:
        return '<p>Transaction activity is not available for this period.</p>'
    return '<p class="gm-activity">' + _text(activity_text(counts)) + '</p>'


def team_observations(report, roster_id):
    row = (report or {}).get('teams', {}).get(str(roster_id))
    if not row:
        return '<p>Completed trade history is not available for this franchise. No activity total can be confirmed.</p>'
    facts = row['franchise']
    counts = (((report.get('activity') or {}).get('teams') or {}).get(str(roster_id)) or {}).get('franchise')
    verified = report['coverage'].get('state') in {'observed', 'observed_zero'}
    trades = facts['trades']
    trade_label = (f"{trades} observed trade{'' if trades == 1 else 's'}"
                   if trades or verified else 'Trade count unconfirmed')
    gaps = ' · Trade details incomplete' if facts.get('incomplete_composition') else ''
    attribution = 'Franchise history can include trades before the current manager.'
    stats = [('Picks in', supported_asset_count(facts, 'incoming', 'pick')),
             ('Picks out', supported_asset_count(facts, 'outgoing', 'pick'))]
    if counts is not None:
        stats.extend([('Waivers won', counts.get('completed_waivers')),
                      ('Failed claims', (counts.get('waiver_attempts') or {}).get('failed')),
                      ('Adds', counts.get('completed_adds')), ('Drops', counts.get('completed_drops'))])
    cells = ''.join(f'<span><b>{_text(value) if value or (verified and value is not None) else "—"}</b>{label}</span>'
                    for label, value in stats)
    return (CSS + f'<section class="gm-observations" data-gm-franchise="{_text(roster_id)}"><h2>Completed trade activity</h2>'
            f'<b>{_text(trade_label + gaps)}</b><br><small>{attribution}</small>'
            f'<div class="team-facts">{cells}</div><p class="muted">{_text(report["coverage"]["explanation"])}</p>'
            '<details><summary>Waivers and trade patterns</summary><p>' + _text(row['summary']) + '</p>'
            + _activity(report, roster_id) + '</details>' + _evidence(report, row) + '</section>')


def league_observations(intelligence, data, active_id):
    report = intelligence.league.observed_behavior
    if not report or report.get('trade_count') is None:
        return '<section id="league-observations"><h2>Completed trade activity</h2><p>Completed trade history is not available. Missing history does not mean no trades occurred.</p></section>'
    count = report['trade_count']
    observed = {'observed':'All periods checked', 'observed_zero':'No completed deals in the periods checked', 'partial':'Some periods are missing'}.get(report['coverage']['state'], 'Check available seasons')
    body = CSS + f'<section id="league-observations" class="gm-observations"><h2>Completed trade activity</h2><p><b>{_text(observed)}</b></p>'
    composition = []
    for kind, key, label in (('pick', 'pick_trades', 'exact-pick'), ('faab', 'faab_trades', 'FAAB')):
        number = report[key]
        covered = report.get('category_supported_trades', {}).get(kind, 0)
        if covered == count:
            composition.append(f'{number} with supported {label} transfers')
        elif number:
            composition.append(f'at least {number} with supported {label} transfers')
        else:
            composition.append(f'{label} activity unavailable from incomplete consideration')
    body += '<p>' + _text(f"{count} completed trades observed" + ('; ' + '; '.join(composition) if count else '') + '.') + '</p>'
    if report.get('composition_unavailable_trades'):
        body += '<p class="muted">Consideration unavailable in ' + _text(report['composition_unavailable_trades']) + ' observed completed trades.</p>'
    if report['composition_supported_trades'] < count:
        body += '<p class="muted">Original consideration is incomplete in ' + _text(count - report['composition_supported_trades']) + ' observed trades; asset counts cover supported transfers only.</p>'
    body += '<p class="muted">' + _text(report['coverage']['explanation']) + '</p>'
    seasons = ', '.join(f'{year}: {number} completed trades' for year, number in report['season_counts'].items())
    body += '<details class="cx-evidence" id="league-trade-context"><summary>Team histories and trade context</summary><p>' + _text(seasons or 'No completed events observed in available evidence.') + '</p>'
    if count:
        ranked = sorted(report['teams'].values(), key=lambda row: (-row['franchise']['trades'], row['roster_id']))
        body += '<p>Most observed franchise participation: ' + _text(', '.join(f"{r['name']} ({r['franchise']['trades']} deals)" for r in ranked[:3] if r['franchise']['trades'])) + '. Multi-party participation is counted once per franchise and deal.</p>'
    from src.core.gm_behavioral_intelligence.diagnostics import tendencies
    comparison = ''.join('<li><b>' + _text(team['name']) + '</b> · ' + _text(line) + '</li>'
                         for team in report['teams'].values() if (line := tendencies(team)))
    if comparison:
        body += '<details><summary>Compare franchise and manager activity</summary><ul>' + comparison + '</ul></details>'
    body += _activity(report)
    body += _evidence(report)
    body += '<details><summary>Current roster environment · separate from trading history</summary>' + ''.join('<p><b>' + _text(position) + ':</b> ' + _text(row.explanation) + '</p>' for position, row in intelligence.league.economy.items()) + '</details>'
    body += '<h3>What this means for your team</h3><p>Current needs and observed history are separate signals. Neither establishes willingness to accept.</p>'
    active_needs = {row.position for row in intelligence.league.needs.get(active_id, ()) if row.priority in {'High', 'Medium'}}
    considerations = []
    for rid, rows in intelligence.league.surpluses.items():
        if rid == active_id:
            continue
        matched = sorted(active_needs & {r.category for r in rows})
        if matched:
            name = report['teams'].get(str(rid), {}).get('name', f'Franchise {rid}')
            considerations.append(f'<li><a href="/teams/{rid}">{_text(name)}</a> has conditional {_text(", ".join(matched))} depth matching your supported need. Removal cost, source limitations and the full offer still matter.</li>')
    body += '<ul>' + ''.join(considerations[:3]) + '</ul>' if considerations else '<p>No specific need/depth match is established in current supported diagnostics. You can still explore legal offers.</p>'
    body += f'<a href="/trades/recommended?front_office={int(active_id)}">Explore trades →</a><h3>Team histories</h3>'
    for rid, row in report['teams'].items():
        needs = [r.position for r in intelligence.league.needs.get(int(rid), ()) if r.priority in {'High', 'Medium'}]
        body += f'<details class="gm-row"><summary>{_text(row["name"])} · {_text(row["franchise"]["trades"])} observed trades</summary><p>{_text(row["summary"])}</p><p>Current supported needs: {_text(", ".join(needs) or "No reliable priority established")}. Current roster incentives can differ from historical actions.</p><a href="/teams/{int(rid)}">View team and assets →</a>{_activity(report, rid)}{_evidence(report, row)}</details>'
    return body + '</details></section>'
