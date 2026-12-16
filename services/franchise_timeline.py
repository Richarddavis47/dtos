"""Factual retained franchise events. No graphs, grades, forecasting or providers."""
import json

from src.core.gm_behavioral_intelligence.activity import summarize_activity
from src.core.history_context.assets import future_pick_id
from src.core.history_context.coverage import transaction_coverage_summary
from src.core.history_context.ownership import reconcile_ownership


class _CompletedTradeObservations:
    """Display-only counters over the timeline's admitted, source-linked trades.

    Never supplied to Trade/FOIS intelligence. Exact directed consideration and
    completion clocks reuse their existing contracts; references stay bounded.
    """
    def __init__(self, roster_id):
        self.roster_id = str(roster_id)
        self.trades = self.unattributed = self.dated = self.pick_covered = 0
        self.firsts_received = self.firsts_sent = 0
        self.receiving_trades = self.sending_trades = 0
        self.earliest = self.latest = None
        self.references = []
        self.movements = {}
        self.movement_counts = {kind: {'acquired': 0, 'sent': 0, 'covered_trades': 0}
                                for kind in ('player', 'pick')}
        self.details_limited = False

    def observe(self, row, raw, *, identity_observed):
        if row['kind'] != 'trade' or not row['completed']:
            return
        if row['attribution'] != 'source-linked roster-slot continuity' or not identity_observed:
            self.unattributed += 1
            return
        from datetime import datetime, timezone
        from src.core.gm_behavioral_intelligence.diagnostics import _clock, _movement_evidence
        participants, movements, _, categories = _movement_evidence(raw)
        if self.roster_id not in participants:
            self.unattributed += 1
            return
        self.trades += 1
        self.pick_covered += int(categories.get('pick') is True)
        for kind, counts in self.movement_counts.items():
            counts['covered_trades'] += int(categories.get(kind) is True)
        labels = {(a['kind'], str(a['id'])): a['label'] for a in row['assets'] if a.get('id')}
        for kind, identity, sender, receiver, _ in sorted(movements):
            if kind not in self.movement_counts:
                continue
            direction = 'acquired' if receiver == self.roster_id else 'sent' if sender == self.roster_id else None
            if direction is None:
                continue
            self.movement_counts[kind][direction] += 1
            key = (kind, identity)
            if key not in self.movements:
                if len(self.movements) >= 256:
                    self.details_limited = True
                    continue
                asset = {'kind': kind, 'id': identity, 'label': labels.get(key, identity),
                         'acquired': 0, 'sent': 0, 'references': []}
                if kind == 'pick':
                    _, year, round_, original = identity.split('-')
                    asset.update(season=int(year), round=int(round_[1:]), original_roster=original[4:],
                                 own=original[4:] == self.roster_id)
                self.movements[key] = asset
            asset = self.movements[key]
            asset[direction] += 1
            if row['detail_url'] and len(asset['references']) < 4:
                asset['references'].append({'url': row['detail_url'], 'transaction_id': row['id'],
                                            'season': row['season'], 'direction': direction})
        clock = _clock(raw, datetime.now(timezone.utc))
        if clock:
            self.dated += 1
            self.earliest = min(self.earliest, clock) if self.earliest else clock
            self.latest = max(self.latest, clock) if self.latest else clock
        incoming, outgoing = [], []
        for kind, identity, sender, receiver, _ in movements:
            if kind != 'pick' or int(identity.split('-')[2][1:]) != 1:
                continue
            if receiver == self.roster_id:
                incoming.append(identity)
            if sender == self.roster_id:
                outgoing.append(identity)
        self.firsts_received += len(incoming)
        self.firsts_sent += len(outgoing)
        self.receiving_trades += int(bool(incoming))
        self.sending_trades += int(bool(outgoing))
        if row['detail_url'] and len(self.references) < 12:
            self.references.append({'url': row['detail_url'], 'transaction_id': row['id'],
                'season': row['season'], 'completion_at': clock,
                'firsts_received': incoming[:4], 'firsts_sent': outgoing[:4],
                'firsts_labels': {key: labels[('pick', key)] for key in incoming[:4] + outgoing[:4]
                                  if ('pick', key) in labels}})

    def result(self, *, seasons, stable, earlier_gap):
        complete = bool(seasons) and all(s['state'] == 'complete' for s in seasons)
        complete = complete and not earlier_gap and not self.unattributed
        known = stable and (self.trades > 0 or complete)
        picks_known = known and self.pick_covered == self.trades
        movement_counts = {}
        for kind, counts in self.movement_counts.items():
            supported = known and counts['covered_trades'] == self.trades
            movement_counts[kind] = {
                direction: value if known and (supported or value) else None
                for direction, value in counts.items() if direction in ('acquired', 'sent')}
            movement_counts[kind].update(complete_in_sample=supported,
                net=counts['acquired'] - counts['sent'] if supported else None)
        assets = []
        for _, asset in sorted(self.movements.items()):
            complete_kind = movement_counts[asset['kind']]['complete_in_sample']
            assets.append({**asset, 'complete_in_sample': complete_kind,
                           'net': asset['acquired'] - asset['sent'] if complete_kind else None})
        return {'state': 'complete' if known and complete else 'partial' if known else 'unknown',
            'movements': movement_counts, 'assets': assets if known else [],
            'details_limited': self.details_limited if known else False,
            'completed_trades': self.trades if known else None,
            'firsts_received': self.firsts_received if known and (picks_known or self.firsts_received) else None,
            'firsts_sent': self.firsts_sent if known and (picks_known or self.firsts_sent) else None,
            'receiving_trades': self.receiving_trades if known and (picks_known or self.receiving_trades) else None,
            'sending_trades': self.sending_trades if known and (picks_known or self.sending_trades) else None,
            'pick_covered_trades': self.pick_covered if known else None,
            'pick_counts_complete_in_sample': picks_known,
            'dated_trades': self.dated if known else None,
            'first_completion_at': self.earliest if known else None,
            'last_completion_at': self.latest if known else None,
            'source_seasons': [s['season'] for s in seasons],
            'unattributed_source_trades': self.unattributed,
            'references': self.references if known else [],
            'reason': ('Source changed while the page was assembled; reload for coherent observations.' if not stable else
                       'All listed source seasons have complete transaction coverage.' if complete else
                       'Only supported retained trades are counted. Missing periods and unconfirmed franchise continuity remain unknown.'),
            'attribution': 'Franchise history. These observations do not establish the current manager’s past decisions, present intent or willingness to trade.'}


def franchise_timeline(graph, roster_id, *, page=1, per_page=25, season=None,
                       decision_filter=None):
    roster_id = str(roster_id)
    target = f'{graph.league_id}:franchise:{roster_id}'
    version = graph.store.dataset_version(graph.league_id)
    def retained(kind):
        # Missing optional families must not fall back to projecting every
        # player-week/matchup family merely to display a factual ledger.
        if kind not in graph._records_cache:
            reader = getattr(graph.store, 'optional_records', graph.store.records)
            count, rows = reader(graph.league_id, kind, limit=100_000)
            graph._records_cache[kind] = rows
            if count > len(rows):
                graph._partial_record_families.add(kind)
        return graph._records_cache[kind]

    identities = retained('franchise_identity')
    own = [r for r in identities if r.get('franchise_id') == target]
    reader = getattr(graph.store, 'transaction_coverage', None)
    coverage = reader(graph.league_id) if reader else {'seasons': []}
    sources = {r['season']: r for r in coverage.get('seasons') or []}
    league_rows = retained('league_season')
    for r in league_rows:
        p = r['payload']
        sources.setdefault(r['season'], {'season': r['season'],
            'source_league_id': p.get('sleeper_season_league_id'),
            'previous_league_id': p.get('previous_league_id'), 'source_status': p.get('status')})

    def identity(rid, year):
        rows = [r['payload'] for r in identities if r['season'] == year
                and str(r['payload'].get('sleeper_roster_id')) == str(rid)]
        names = {r.get('dtos_display_name') for r in rows if r.get('dtos_display_name')}
        return next(iter(names)) if len(names) == 1 else 'Franchise identity not established'

    # Existing ownership rules join only actual source continuation links.
    facts = []
    for year, source in sources.items():
        if source.get('source_league_id'):
            facts.append({'league': {'league_id': source['source_league_id'], 'season': year,
                'previous_league_id': source.get('previous_league_id')},
                'rosters': [{'roster_id': r['payload'].get('sleeper_roster_id'),
                    'owner_id': r['payload'].get('owner_id'), 'co_owners': r['payload'].get('co_owners') or []}
                    for r in identities if r['season'] == year]})
    source_ids = [r['league']['league_id'] for r in facts]
    try:
        ownership = (reconcile_ownership(facts) if len(set(source_ids)) == len(source_ids) else
                     {'ownership_changes': [], 'gaps': [{'reason': 'conflicting_season_source_identity'}]})
    except ValueError:
        ownership = {'ownership_changes': [], 'gaps': [{'reason': 'invalid_source_continuation'}]}
    linked, cursor = set(), str(graph.league_id)
    by_source = {str(r['source_league_id']): r for r in sources.values() if r.get('source_league_id')}
    while cursor in by_source and cursor not in linked:
        linked.add(cursor)
        cursor = str(by_source[cursor].get('previous_league_id') or '')

    retained('trade')
    retained('transaction')
    archived = graph.transaction_archive()
    unique, conflicts = {}, set()
    for r in archived:
        key = (r['source']['source_league_id'], r['sleeper_transaction_id'])
        value = json.dumps({k: r[k] for k in ('season', 'type', 'status', 'roster_ids', 'adds', 'drops', 'draft_picks', 'waiver_budget')}, sort_keys=True)
        if key in unique and unique[key][0] != value:
            conflicts.add(key)
        unique[key] = value, r
    completed = set()
    summarize_activity(((r['season'], r['source']['source_league_id'], r['raw']) for _, r in unique.values()), [],
        on_completed=lambda league, tid: completed.add((league, tid)))
    events, attempts = [], []
    trade_observations = _CompletedTradeObservations(roster_id)
    for key, (_, r) in unique.items():
        parties = {str(x) for x in r['roster_ids']}
        parties.update(str(x) for field in ('adds', 'drops') for x in r[field].values())
        parties.update(str(p.get(k)) for p in r['draft_picks'] for k in ('previous_owner_id', 'owner_id'))
        if roster_id not in parties:
            continue
        year = r['season']
        incompatible = (sources.get(year) or {}).get('source_identity_compatible') is False
        admitted = key in completed and key not in conflicts and not r.get('malformed_consideration') and not incompatible
        row = {'id': r['sleeper_transaction_id'], 'kind': r['type'], 'season': year,
            'week': r['week'], 'occurred_at': r['occurred_at'], 'status': r['status'],
            'source_league_id': key[0], 'completed': admitted, 'assets': [],
            'attribution': 'source-linked roster-slot continuity' if str(key[0]) in linked else 'franchise continuity unconfirmed',
            'reason': 'Conflicting retained transaction versions; movements withheld.' if key in conflicts else
                      'Retained source season is incompatible with the cache-season context; completed movement withheld.' if incompatible else
                      'Malformed source consideration; movements withheld.' if r.get('malformed_consideration') else
                      'Completed movement is supported in this source-season roster slot; continuity with the current franchise is unconfirmed.' if admitted and str(key[0]) not in linked else
                      'Not an admitted completed transaction; no asset movement is inferred.' if not admitted else None,
            'detail_url': r['trade_dossier_url'] if admitted else None}
        if admitted:
            row['decision_kind'] = ('drop' if r['type'] != 'trade'
                                    and roster_id not in map(str, r['adds'].values())
                                    and roster_id in map(str, r['drops'].values())
                                    else r['type'])
            settings = r['raw'].get('settings')
            bid = settings.get('waiver_bid') if isinstance(settings, dict) else None
            row['waiver_bid'] = bid if r['type'] == 'waiver' and type(bid) is int and bid >= 0 else None
            for pid in sorted(set(r['adds']) | set(r['drops'])):
                row['assets'].append({'kind': 'player', 'id': pid,
                    'label': graph.player_identity(pid)['display_label'],
                    'sent_by': str(r['drops'][pid]) if pid in r['drops'] else None,
                    'received_by': str(r['adds'][pid]) if pid in r['adds'] else None,
                    'from': identity(r['drops'][pid], year) if pid in r['drops'] else 'Free-agent pool / source not recorded',
                    'to': identity(r['adds'][pid], year) if pid in r['adds'] else 'Released / destination not recorded'})
            for pick in r['draft_picks']:
                # A traded pick's year is independent of the event season.
                # Unlike a draft selection, a missing pick year has no fallback.
                exact = future_pick_id(pick, pick.get('season'))
                row['assets'].append({'kind': 'pick', 'id': exact,
                    'sent_by': str(pick['previous_owner_id']) if pick.get('previous_owner_id') is not None else None,
                    'received_by': str(pick['owner_id']) if pick.get('owner_id') is not None else None,
                    'label': f"{pick.get('season') or 'Year unknown'} round {pick.get('round') or 'unknown'} · original franchise: "
                             + (identity(pick.get('roster_id'), year) if pick.get('roster_id') is not None else 'not established'),
                    'from': identity(pick.get('previous_owner_id'), year), 'to': identity(pick.get('owner_id'), year)})
            for transfer in r['waiver_budget']:
                amount = transfer.get('amount')
                from math import isfinite
                if isinstance(amount, (int, float)) and not isinstance(amount, bool) and isfinite(amount) and amount >= 0:
                    row['assets'].append({'kind': 'faab', 'id': None, 'label': f'{amount:g} FAAB',
                        'sent_by': str(transfer['sender']) if transfer.get('sender') is not None else None,
                        'received_by': str(transfer['receiver']) if transfer.get('receiver') is not None else None,
                        'from': identity(transfer.get('sender'), year), 'to': identity(transfer.get('receiver'), year)})
            if any(a['kind'] == 'pick' and a['id'] is None for a in row['assets']):
                row['incomplete_pick_identity'] = True
                row['reason'] = ((row['reason'] + ' ') if row['reason'] else '') + 'Exact draft-pick identity is incomplete; known movement fields remain visible, but no missing year, round or original franchise is inferred.'
                row['detail_url'] = None
        (events if admitted else attempts).append(row)

    drafts = retained('draft_pick')
    selections = {}
    for r in drafts:
        p = r['payload']
        if r.get('franchise_id') != target:
            continue
        if (sources.get(r['season']) or {}).get('source_identity_compatible') is False:
            continue
        key = (p.get('source_league_id'), p.get('selection_id'))
        if not key[0] or not key[1] or not p.get('player_id'):
            continue  # No invented selecting owner, selection identity or player.
        if key in selections:
            continue
        exact = future_pick_id(p, r['season'], selection=True)
        selections[key] = {'id': key[1], 'kind': 'draft selection', 'season': r['season'],
            'week': None, 'occurred_at': r.get('occurred_at'), 'status': 'observed selection',
            'source_league_id': key[0], 'completed': True,
            'attribution': 'source-linked roster-slot continuity' if str(key[0]) in linked else 'franchise continuity unconfirmed',
            'reason': 'Exact selection time is not recorded.' if not r.get('occurred_at') else None,
            'draft_bounds': [p.get('draft_start_at'), p.get('draft_last_pick_at')],
            'selection_player_id': str(p['player_id']),
            'draft_id': str(p.get('draft_id') or ''),
            'selection_number': p.get('pick_no'),
            'detail_url': None, 'assets': [{'kind': 'selection', 'id': exact,
                'label': f"{r['season']} round {p.get('round') or 'unknown'} · selection {p.get('pick_no')} · " + graph.player_identity(p['player_id'])['display_label'],
                'from': 'Original franchise: ' + (identity(p['original_roster_id'], r['season']) if p.get('original_roster_id') else 'not established'),
                'to': identity(p.get('selecting_roster_id'), r['season'])}]}
    events.extend(selections.values())
    years = set(sources) | {r['season'] for r in own} | {r['season'] for r in events + attempts}
    seasons = []
    for year in sorted(years, reverse=True):
        rows = [r for r in events if r['season'] == year]
        movements = [r for r in rows if r['kind'] != 'draft selection']
        context = sources.get(year) or {}
        summary = transaction_coverage_summary(context, records_present=bool(movements or any(r['season'] == year for r in attempts)))
        observed_identity = any(r['season'] == year for r in own)
        if summary['state'] == 'complete' and (not observed_identity or str(context.get('source_league_id')) not in linked or any(r['season'] == year
                and (r['reason'].startswith('Conflicting') or str(r['status']).casefold() in {'complete', 'completed'}) for r in attempts)):
            summary.update(state='partial', reason='Source periods are acquired, but franchise identity/continuity, conflicting records or unsupported completed-status consideration prevents a complete franchise conclusion.')
        if summary['state'] == 'complete' and graph._partial_record_families & {'trade', 'transaction'}:
            summary.update(state='partial', reason='The bounded retained transaction view is truncated; no empty or complete franchise conclusion is inferred.')
        if summary['state'] == 'complete' and any(r.get('incomplete_pick_identity') for r in rows):
            summary.update(state='partial', reason='Source periods are acquired, but exact draft-pick identity is incomplete for a retained movement; known asset facts remain available.')
        seasons.append({**summary, 'season': year, 'source_league_id': context.get('source_league_id'),
            'source_generation': context.get('source_generation'), 'identity_observed': observed_identity,
            'prepared_current_fingerprint': context.get('prepared_current_fingerprint'),
            'completed_transactions': len(movements), 'draft_selections': len(rows) - len(movements),
            'no_activity_supported': summary['state'] == 'complete' and observed_identity and not movements,
            'draft_note': 'Observed individual selections; transaction-period coverage does not establish complete draft coverage.',
            'continuity': 'source-linked roster-slot continuity' if str(context.get('source_league_id')) in linked else 'franchise continuity unconfirmed'})
    available_seasons = sorted(years, reverse=True)
    if season is not None:
        # Unknown selections stay unknown, rather than falling back to another
        # season or using today's roster as historical evidence.
        events = [r for r in events if r['season'] == season]
        attempts = [r for r in attempts if r['season'] == season]
        seasons = [s for s in seasons if s['season'] == season]
    events.sort(key=lambda r: (r['season'], r['occurred_at'] or '', str(r['source_league_id']), r['id']), reverse=True)
    wanted_seasons = (decision_filter or {}).get('seasons') or ()
    for row in events:
        if row['kind'] == 'trade' and (not wanted_seasons or row['season'] in wanted_seasons):
            raw = unique[(row['source_league_id'], row['id'])][1]['raw']
            trade_observations.observe(row, raw, identity_observed=any(r['season'] == row['season'] for r in own))
    stable = graph.store.dataset_version(graph.league_id) == version
    if not stable:
        for s in seasons:
            s.update(state='unknown', no_activity_supported=False, reason='Retained source changed while this page was assembled; reload to review coherent coverage.')
    asset_options = {}
    if decision_filter:
        chosen = decision_filter.get('seasons') or ()
        kind = decision_filter.get('kind')
        asset = decision_filter.get('asset')
        decisions = {'trade', 'draft selection', 'waiver', 'free_agent', 'drop'}
        if stable:
            for row in events:
                if len(asset_options) >= 128:
                    break
                if chosen and row['season'] not in chosen:
                    continue
                for item in row['assets'][:32]:
                    if item['id'] and item['kind'] in {'pick', 'player', 'selection'}:
                        asset_options.setdefault(item['id'], item['label'])
                if row.get('selection_player_id'):
                    pid = row['selection_player_id']
                    asset_options.setdefault(pid, graph.player_identity(pid)['display_label'])
        events = [r for r in events
                  if (not chosen or r['season'] in chosen)
                  and r.get('decision_kind', r['kind']) in decisions
                  and (not kind or r.get('decision_kind', r['kind']) == kind)
                  and (not asset or r.get('selection_player_id') == asset
                       or any(a['id'] == asset for a in r['assets']))]
        seasons = [s for s in seasons if not chosen or s['season'] in chosen]
    per_page = per_page if per_page in (10, 25, 50) else 25
    pages = max(1, (len(events) + per_page - 1) // per_page)
    page = min(max(1, page), pages)
    return {'franchise_id': target, 'seasons': seasons, 'events': events[(page - 1) * per_page:page * per_page],
        'asset_options': sorted(asset_options.items(), key=lambda pair: (pair[1].casefold(), pair[0]))[:128],
        'selected_season': season, 'available_seasons': available_seasons,
        'completed_trade_observations': trade_observations.result(seasons=seasons, stable=stable, earlier_gap=bool(cursor) if season is None else False),
        'attempts': attempts[:50], 'attempts_total': len(attempts), 'total': len(events), 'page': page,
        'pages': pages, 'per_page': per_page, 'ownership': ownership, 'stable_source': stable,
        'earlier_link_gap': bool(cursor), 'provider_calls': 0,
        'qualification': 'Managers are season observations, not verified trade-time actors. Ownership changes do not backdate decisions to the current manager. Undated events have no proven within-season order.'}
