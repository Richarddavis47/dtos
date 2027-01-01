"""Review scoped changes in existing publications without fetching or evaluating trades."""
from contextlib import closing
from datetime import timedelta
from hashlib import sha256
import json
from math import isfinite
import re
from urllib.parse import quote

from services.attention_changes import instant
from src.ui.customer_experience import eastern_day
from services.home_trade_news import recent_candidates
from services.matchup_season import season_week_view
from services.pick_watchlist import pick_key
from services.playoff_readiness import playoff_week
from services.standings import playoff_position, standings_order
from src.core.accounts.trade_shortlist import _scope
from src.core.history_context.transaction_periods import admitted_metadata
from src.core.history_context.timestamps import canonical_utc_timestamp
from src.core.intelligence.lineup_review import lineup_format
from src.core.intelligence.trade_window import planning_window
from src.core.player_value_projection.sleeper_actuals import scoring_identity
from src.core.projection_intelligence.scoring import SCORING_METHOD_VERSION
from src.core.valuation.calibration import cached_market_facts
from src.core.valuation.config import NORMALIZATION_VERSION
from src.core.valuation.consensus import MARKET_SELECTION_VERSION
from src.ui.render_cache import GenerationRenderCache


HISTORY_WINDOW = timedelta(days=42)
MAX_PLAYERS = 64
MAX_PICKS = 48
MAX_TARGETS = 16
MAX_CHANGES = 24
PRICE_POINTS = 40
PRICE_PERCENT = 8
LINEUP_POINTS = 3
CACHE = GenerationRenderCache('home_review', max_entries=24, max_bytes=524_288)
ABSENCES = {'OUT', 'IR', 'PUP', 'DOUBTFUL', 'QUESTIONABLE', 'SUSPENDED', 'SUS'}
TRADE_TYPES = ('trade', 'waiver', 'free_agent')


def wire(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def fingerprint(value):
    return sha256(wire(value).encode()).hexdigest()


def player_id(value):
    text = str(value or '')
    return text if re.fullmatch(r'[A-Za-z0-9_-]{1,48}', text) and text != '0' else ''


def label(value):
    return str(value or '')[:58]


def number(value):
    return value if type(value) in {int, float} and isfinite(value) else None


def franchise_scope(data, account, team):
    membership = account.membership
    if (not team or not membership or team.get('roster_id') != membership.roster_id
            or str((data.get('league') or {}).get('league_id')) != membership.league_id):
        return None
    owner = str(team.get('owner_id') or '')
    if not owner or membership.sleeper_user_id not in {owner, *map(str, team.get('co_owners') or ())}:
        return None
    return fingerprint([membership.sleeper_user_id, owner])


def preferences(store, account):
    """Project only the IDs and labels needed to check active watch and saved-offer scope."""
    with closing(store.connect()) as db:
        db.execute('BEGIN')
        aid, league, roster = _scope(db, account)
        watch = db.execute(
            "SELECT player_id FROM account_player_watch WHERE account_id=? "
            "AND json_extract(document_json,'$.intent') IN ('Acquire','Rookie target','Monitor') "
            "AND json_extract(document_json,?)=? ORDER BY player_id LIMIT ?",
            (aid, f'$.checks.{json.dumps(league)}.entry.rid', roster, MAX_TARGETS),
        ).fetchall()
        offers = db.execute(
            """SELECT offer_id,
               json_extract(document_json,'$.target.id') AS target,
               json_extract(document_json,'$.target.label') AS name,
               json_extract(document_json,'$.proposal.partner_roster_id') AS partner
               FROM account_trade_shortlist WHERE account_id=? AND league_id=? AND roster_id=?
               ORDER BY evaluated_at DESC,offer_id LIMIT 8""", (aid, league, roster),
        ).fetchall()
    return [row['player_id'] for row in watch], [dict(row) for row in offers]


def market_rows(data, ids, publication_time):
    market = data.get('market_data') or {}
    observed = instant(publication_time)
    result = {}
    checked = []
    if not observed or market.get('status') in {'warming', 'unavailable', 'failed'}:
        return result, checked
    for pid, fact in cached_market_facts(market, ids).items():
        checked.append(pid)
        # The public FantasyCalc feed supplies an observation time, while
        # DynastyProcess also supplies a date from its source.
        clocks = [(row['provider'], canonical_utc_timestamp(row['source_updated_at'] or row['retrieved_at']))
                  for row in fact.source_times]
        if (fact.value is None or not clocks or any(not stamp or instant(stamp) > observed for _, stamp in clocks) or fact.fallback
                or fact.freshness in {'unavailable', 'stale_beyond_usable'}):
            continue
        basis = [NORMALIZATION_VERSION, MARKET_SELECTION_VERSION,
                 sorted((name, str((market.get('providers') or {}).get(name, {}).get(pid, {}).get('format') or ''))
                        for name in fact.evidence_coverage)]
        if not basis[2] or any(not mode for _, mode in basis[2]):
            continue
        stamp = max((stamp for _, stamp in clocks), key=instant)
        result[pid] = [fact.value, stamp, fingerprint(basis)[:16]]
    return result, checked


def lineup_rows(data, reader, roster, week):
    if reader is None or not week:
        return {}
    view = season_week_view(data, week, reader, lineup_only_roster_id=roster)
    side = view.get('submitted') or {}
    optimal = view.get('optimal') or {}
    entry = side.get('lineup') or []
    prepared = [p for p in entry if p.get('identity_available')]
    eligible = {p['player_id']: p.get('participation_label') for p in prepared
                if p.get('participation_gap') and p.get('participation_label')}
    advice = side.get('lineup_review') or {}
    absence = side.get('absence') or advice.get('absence') or {}
    return {
        'submitted': sorted(p['player_id'] for p in prepared) if prepared and len(prepared) == len(entry) else None,
        'submitted_points': number(side.get('projection')) if side.get('coverage') == 'complete' else None,
        'optimal': sorted(str(p['asset_id']) for p in optimal.get('entries') or ())
        if optimal.get('available') and not optimal.get('unsupported_slots') else None,
        'optimal_points': number(optimal.get('projected_points'))
        if optimal.get('available') and not optimal.get('unsupported_slots') else None,
        'eligible': eligible,
        'actionable': bool(absence.get('actionable') or advice.get('actionable') or advice.get('changes')),
    }


def pick_rows(data, roster, tracked):
    league = str((data.get('league') or {}).get('league_id') or '')
    result, conflicting = {}, set()
    for row in data.get('pick_ledger') or ():
        identity = pick_key(row)
        owner = row.get('current_owner_id')
        if not identity or type(owner) is not int or owner < 1 or str(row.get('league_id') or league) != league:
            continue
        year, round_, original = identity
        key = f'{year}-R{round_}-ORIG{original}'
        if roster not in (owner, original) and key not in tracked:
            continue
        tier = row.get('projected_range') if row.get('range_supported') else None
        slot = row.get('exact_slot') if row.get('exact_slot_established') is True else None
        record = [owner, tier if tier in {'EARLY', 'MID', 'LATE'} else None,
                  _pick_slot(slot), label(row.get('range_method'))]
        if key in result and result[key] != record:
            conflicting.add(key)
        result.setdefault(key, record)
    return {key: result[key] for key in sorted(result)[:MAX_PICKS] if key not in conflicting}


def _pick_slot(value):
    return str(value)[:16] if value is not None else None


def player_name(data, pid):
    row = (data.get('players') or {}).get(pid) or {}
    return label(row.get('full_name') or ' '.join(filter(None, (row.get('first_name'), row.get('last_name'))))) or 'Player name not recorded'


def roster_rows(data, team):
    players = team.get('players')
    if (not isinstance(players, list) or len(players) > MAX_PLAYERS
            or not (team.get('value_membership_verified') or team.get('sleeper_membership_verified'))):
        return None
    result = {}
    for row in players:
        if not isinstance(row, dict):
            return None
        identity = player_id(row.get('id'))
        if not identity or identity in result:
            return None
        record = (data.get('players') or {}).get(identity) or {}
        status = str(record.get('injury_status') or record.get('status') or '').upper()
        result[identity] = [status if status in ABSENCES | {'ACTIVE'} else None,
                            row.get('roster_slot') if row.get('roster_slot') in {'IR', 'Taxi', 'Bench', 'Starter'} else None,
                            label(row.get('name')) or player_name(data, identity)]
    return result


def offer_rows(data, roster, offers, picks):
    from src.core.player_ownership import PlayerOwnershipIndex

    if not offers:
        return {}
    index = PlayerOwnershipIndex(data)
    result = {}
    for offer in offers:
        target = player_id(offer['target'])
        if not target:
            continue
        pick = re.fullmatch(r'(?:PICK-)?(\d{4}-R\d+)-(?:ORIG)?(\d+)', target)
        if pick:
            target = f'{pick[1]}-ORIG{pick[2]}'
            entry = picks.get(target)
            if entry:
                result[offer['offer_id']] = [entry[0] == offer['partner'], target, label(offer['name'])]
        elif target in (data.get('players') or {}):
            ownership = index.resolve(target, roster)
            owner = (ownership.get('owner') or {}).get('roster_id')
            if type(owner) is int or ownership['state'] == 'FREE_AGENT':
                result[offer['offer_id']] = [owner == offer['partner'], target, label(offer['name'])]
    return result


def capture(data, team, reader, observed, watch, offers, tracked):
    league = data.get('league') or {}
    roster, season, week = team['roster_id'], str(league.get('season') or ''), data.get('week')
    week = week if type(week) is int and 1 <= week <= 18 else None
    rules = league.get('settings') or {}
    scoring = data.get('scoring_settings') or league.get('scoring_settings') or {}
    basis = fingerprint([SCORING_METHOD_VERSION, scoring_identity(scoring), league.get('roster_positions'), lineup_format(league)])
    owned = roster_rows(data, team)
    targets = {player_id(pid) for pid in watch} | {player_id(row['target']) for row in offers}
    ids = sorted((set(owned or {}) | targets) - {''})
    order = standings_order(data)
    playoff = playoff_position(data, order)
    readiness = playoff_week(data, roster)
    cutoff = playoff['kind'] if playoff['qualifiers'] and playoff['kind'] else None
    window, _ = planning_window(league, week)
    market, checked = market_rows(data, ids, observed)
    offered_picks = set()
    for offer in offers:
        match = re.fullmatch(r'(?:PICK-)?(\d{4}-R\d+)-(?:ORIG)?(\d+)', player_id(offer['target']))
        if match:
            offered_picks.add(f'{match[1]}-ORIG{match[2]}')
    picks = pick_rows(data, roster, set(tracked) | offered_picks)
    from src.core.intelligence import prepared_capacity

    room = prepared_capacity(league, team)['room']
    arrival = None
    if room is not None and data.get('draft_last_pick_evidence'):
        from services.franchise_planning import draft_room
        from services.offseason_plan import pending_draft_arrival

        draft = draft_room(data, None, include_rookies=False)
        arrival = pending_draft_arrival(data, roster, draft, {'player:' + pid for pid in owned or ()})
    return {
        'version': 1, 'season': season, 'week': week, 'basis': basis, 'observed': observed,
        'roster': owned, 'space': [room, arrival], 'market': market, 'market_checked': checked, 'targets': sorted(targets - {''}),
        'picks': picks,
        'standings': [order['ranks'].get(roster), cutoff, roster in playoff['qualifiers'] if cutoff else None],
        'playoff': [readiness['state'], readiness['week'], label(readiness['opponent'])]
        if readiness and readiness['state'] in {'confirmed', 'bye', 'eliminated'} else None,
        'lineup': (lineup_rows(data, reader, roster, week) if league.get('status') in {'in_season', 'post_season'} else {}),
        'window': window,
        'deadline': rules.get('trade_deadline') if type(rules.get('trade_deadline')) is int else None,
        'offers': offer_rows(data, roster, offers, picks),
    }


def prepared_review(data, team, reader, observed, watch, offers, tracked, generation):
    # The key retains semantic publication identities and small user-selected
    # targets. Neither the raw source snapshots nor account forms enter this cache.
    key = (generation, team['roster_id'], observed, tuple(watch), fingerprint(offers), tuple(sorted(tracked)))
    return json.loads(CACHE.get_or_build(key, repr(generation),
        lambda: wire(capture(data, team, reader, observed, watch, offers, tracked)).encode()))


def transaction_items(data, roster, old, now, targets):
    since = max(instant(old['observed']), now - HISTORY_WINDOW)
    candidates, source_limits = recent_candidates(data, now=now, since=since, types=TRADE_TYPES)
    items, affected, picks = [], set(), set()
    for item in candidates:
        raw = item['raw']
        added, dropped = raw.get('adds') or {}, raw.get('drops') or {}
        if not isinstance(added, dict) or not isinstance(dropped, dict):
            continue
        participants = raw.get('roster_ids') or []
        if not isinstance(participants, list):
            continue
        mine = str(roster) in {*map(str, added.values()), *map(str, dropped.values()), *map(str, participants)}
        ids = (set(map(str, (*added, *dropped))) if mine else set(targets) & set(map(str, (*added, *dropped))))
        assets = []
        raw_picks = raw.get('draft_picks')
        for pick in raw_picks if isinstance(raw_picks, list) else ():
            if not isinstance(pick, dict):
                continue
            try:
                identity = f'{int(pick["season"])}-R{int(pick["round"])}-ORIG{int(pick["roster_id"])}'
                participants = {int(pick.get(key) or 0) for key in ('roster_id', 'owner_id', 'previous_owner_id')}
            except (KeyError, ValueError, TypeError):
                continue
            if roster in participants:
                mine = True
                picks.add(identity)
                assets.append(pick_name(data, identity))
        if not mine and not ids:
            continue
        affected.update(ids)
        names = [player_name(data, pid) for pid in sorted(ids)] + assets
        kind = 'trade' if raw['type'] == 'trade' else 'roster move'
        title = f'Your franchise completed a {kind}' if mine else f'A watched player was involved in a {kind}'
        href = '/trades/history/' + quote(str(raw['transaction_id']), safe='') if kind == 'trade' else '/transactions'
        detail = ', '.join(names[:3])
        if len(names) > 3:
            detail += f' and {len(names) - 3} more'
        items.append(change('activity', title, detail or 'A completed league move involved your franchise.',
                            href, 'Review the recorded move', item['completed_at'], urgent=mine))
    if len(items) > 6:
        items = items[:5] + [change('activity', f'{len(items) - 5} more relevant league moves',
                                     'Review the other completed moves affecting your franchise or watched players.',
                                     '/transactions', 'Open league activity', items[5]['date'])]
    league = data.get('league') or {}
    periods = admitted_metadata(data, league.get('league_id'), league.get('season')).get('periods', {})
    first, last = old.get('week'), data.get('week')
    complete = (not source_limits and type(first) is int and type(last) is int and 1 <= first <= last <= 18
                and since == instant(old['observed'])
                and all(periods.get(str(week), {}).get('state') in {'observed', 'observed_empty'}
                        for week in range(first, last + 1)))
    return items, affected, picks, complete


def change(kind, title, detail, href, action, date, *, urgent=False, magnitude=0, pid=None):
    return dict(kind=kind, title=title, detail=detail, href=href, action=action, date=date,
                urgent=urgent, magnitude=magnitude, **({"player_id": pid} if pid else {}))


def pick_name(data, identity):
    year, rnd, original = identity.split('-')
    teams = {str(t['roster_id']): label(t.get('team_name')) for t in data.get('teams') or ()}
    return f'{year} round {rnd[1:]} · original franchise: {teams.get(original[4:]) or original[4:]}'


def changes(data, roster, old, new, targets, goal, now):
    date = new['observed']
    if not old or old.get('version') != new['version']:
        return [], ['first']
    if instant(new['observed']) < instant(old['observed']):
        return [], ['older']
    if old['season'] != new['season']:
        return [], ['season']
    items, affected, moved, covered_transactions = transaction_items(data, roster, old, now, targets)
    limitations = []
    previous_space, current_space = old.get('space'), new.get('space')
    if previous_space and current_space:
        before_room, before_arrival = previous_space
        room, arrival = current_space
        if before_room is not None and room is not None:
            event = None
            if room < 0 and room < before_room:
                event = 'Your roster is over the active limit', f'{-room} active spots need attention.', True
            elif before_room < 0 <= room:
                event = 'Your active roster is back within the limit', f'{room} open active spots.', False
            elif room > before_room and not affected:
                event = 'Your roster gained active space', f'{room - before_room} more active spots are open.', False
            elif arrival == 1 and before_arrival != 1 and room <= 0:
                event = 'A completed draft selection may need space', 'The draft is newer than the last roster update.', False
            if event:
                title, explanation, urgent = event
                items.append(change('activity', title, explanation, '/front-offices/roster-space',
                                    'Plan roster space', date, urgent=urgent))
    former, current = old.get('roster'), new.get('roster')
    if former is None or current is None:
        limitations.append('roster')
    else:
        added = sorted(set(current) - set(former) - affected)
        removed = sorted(set(former) - set(current) - affected)
        if added or removed:
            def names(rows, ids):
                list_ = ', '.join(rows[pid][2] for pid in ids[:3])
                return list_ + (f' and {len(ids) - 3} more' if len(ids) > 3 else '')
            detail = '. '.join(part for part in (
                'Joined: ' + names(current, added) if added else '', 'Left: ' + names(former, removed) if removed else '') if part)
            items.append(change('activity', 'Your roster changed', detail + '.', f'/teams/{roster}#full-roster',
                                'Review My Roster', date))
        for pid in sorted(set(former) & set(current) - affected):
            was, previous_slot, _ = former[pid]
            status, slot, name = current[pid]
            if was and status and was != status and (was in ABSENCES or status in ABSENCES):
                items.append(change('lineup', f'{name}’s availability changed', f'{was.title()} → {status.title()}.',
                                    f'/players/{quote(pid)}?from_team={roster}', 'Check player availability', date,
                                    pid=pid, urgent=slot == 'Starter' and status in ABSENCES))
            elif previous_slot and slot and slot != previous_slot and ({previous_slot, slot} & {'IR', 'Taxi'}):
                items.append(change('lineup', f'{name} moved on your roster', f'{previous_slot} → {slot}.',
                                    f'/teams/{roster}#full-roster', 'Check roster and lineup eligibility', date, pid=pid))
    old_line, new_line = old['lineup'], new['lineup']
    if not (new['week'] and old['week'] == new['week'] and old['basis'] == new['basis']
            and old_line.get('submitted') is not None and new_line.get('submitted') is not None):
        limitations.append('lineup')
    else:
        for field, title in (('submitted', 'Sleeper’s submitted starters'), ('optimal', 'DTOS’s best projected starters')):
            before, after = old_line.get(field), new_line.get(field)
            if before is None or after is None:
                limitations.append('lineup')
                continue
            start, end = old_line.get(field + '_points'), new_line.get(field + '_points')
            delta = end - start if start is not None and end is not None else None
            if before != after or (delta is not None and abs(delta) >= LINEUP_POINTS):
                detail = []
                entered = sorted(set(after) - set(before))
                if entered:
                    detail.append('Now includes ' + ', '.join(player_name(data, pid) for pid in entered[:3]) + '.')
                if delta is not None:
                    detail.append(f'Week {new["week"]} projection: {start:.2f} → {end:.2f} points ({delta:+.2f}).')
                items.append(change('lineup', f'{title} changed', ' '.join(detail) or 'The previously recorded group changed.',
                                    f'/matchups?week={new["week"]}', 'Compare the lineups', date,
                                    urgent=new_line.get('actionable', False), magnitude=abs(delta or 0)))
        for pid, reason in new_line.get('eligible', {}).items():
            if pid in old_line['submitted'] and pid not in old_line.get('eligible', {}) and pid not in affected:
                if any(item['kind'] == 'lineup' and item['title'].startswith(player_name(data, pid)) for item in items):
                    continue
                items.append(change('lineup', f'{player_name(data,pid)} may miss this start', f'Saved lineup evidence: {label(reason)}.',
                                    f'/matchups?week={new["week"]}', 'Check the submitted lineup', date, urgent=True, pid=pid))
    for pid, current_price in new['market'].items():
        if pid in affected or not (pid in (former or {}) and pid in (current or {}) or pid in targets):
            continue
        previous = old['market'].get(pid)
        if not previous:
            known_asset = pid in (former or {}) or pid in old.get('targets', ())
            if known_asset and pid in old.get('market_checked', ()):
                items.append(change('market', f'Neutral Market price now recorded for {player_name(data,pid)}',
                                    f'{current_price[0]:,} points. A previous price could not be confirmed.',
                                    f'/market?selected=player%3A{quote(pid)}', 'View price evidence', current_price[1], pid=pid))
            continue
        if current_price[2] != previous[2] or instant(current_price[1]) <= instant(previous[1]):
            if current_price[2] != previous[2]:
                limitations.append('Market')
            continue
        difference = current_price[0] - previous[0]
        if abs(difference) >= PRICE_POINTS and abs(difference)*100 >= previous[0]*PRICE_PERCENT:
            items.append(change('market', f'{player_name(data,pid)}: {difference:+,} Neutral Market points',
                                f'{previous[0]:,} → {current_price[0]:,}. Earlier quote {eastern_day(previous[1])}.',
                                f'/market?selected=player%3A{quote(pid)}', 'Review the dated Market prices',
                                current_price[1], magnitude=abs(difference), pid=pid))
    if not (new['market'] and old['market']) or old['market'].keys() - new['market'].keys():
        limitations.append('Market')
    for key, now_pick in new['picks'].items():
        was_pick = old['picks'].get(key)
        if key in moved or not was_pick:
            continue
        owner, tier, slot, method = now_pick
        before_owner, before_tier, before_slot, before_method = was_pick
        detail = []
        if owner != before_owner:
            teams = {t['roster_id']: label(t.get('team_name')) for t in data.get('teams') or ()}
            if owner in teams and before_owner in teams:
                detail.append(f'Holder: {teams[before_owner]} → {teams[owner]}.')
        if slot and slot != before_slot:
            detail.append(f'Sleeper confirmed draft slot {slot}.')
        elif not (slot or before_slot) and method and method == before_method and tier and before_tier and tier != before_tier:
            detail.append(f'Estimated tier: {before_tier.title()} → {tier.title()}.')
        if detail:
            items.append(change('picks', pick_name(data, key), ' '.join(detail),
                                f'/picks/PICK-{key}', 'Review the exact pick', date))
    if set(old['picks']) - set(new['picks']):
        limitations.append('draft picks')
    before_rank, before_rules, before_cutoff = old['standings']
    rank, rules, cutoff = new['standings']
    if before_rank and rank and before_rank != rank:
        items.append(change('standings', f'League rank moved from #{before_rank} to #{rank}',
                            'The comparison uses Sleeper records and points for.', '/league', 'Review league standings',
                            date, magnitude=abs(rank-before_rank)))
    if rules and rules == before_rules and before_cutoff != cutoff:
        items.append(change('standings', 'Your position at the playoff cutoff changed',
                            f'Current standings place your team {"inside" if cutoff else "outside"} the playoff field.',
                            '/league', 'Review the playoff race', date, urgent=True))
    previous_playoff, playoff = old['playoff'], new['playoff']
    if playoff and (not previous_playoff or playoff[0] != previous_playoff[0]
                    or playoff[0] == 'confirmed' and playoff[2] != previous_playoff[2]):
        state, week, opponent = playoff
        title = {'confirmed': 'Sleeper confirmed your playoff matchup', 'bye': 'Sleeper confirmed a playoff bye',
                 'eliminated': 'Sleeper results confirm playoff elimination'}[state]
        detail = f'Week {week} opponent: {opponent}.' if opponent else 'Review the published playoff bracket.'
        items.append(change('standings', title, detail, f'/matchups?week={week}' if opponent else '/league',
                            'Review the playoff matchup' if opponent else 'Open the playoff race', date, urgent=True))
    if new['window'] != old['window'] and new['window'] in {'open', 'future'}:
        items.append(change('offers', 'Your trade window changed',
                            'League rules show trading is open.' if new['window'] == 'open' else 'Current offers can be reviewed for future planning.',
                            f'/trades/calculator?front_office={roster}', 'Open Trade Calculator', date, urgent=True))
    elif old['deadline'] and new['deadline'] and old['deadline'] != new['deadline']:
        items.append(change('offers', 'Sleeper’s trade deadline changed', f'Week {old["deadline"]} → Week {new["deadline"]}.',
                            f'/trades/calculator?front_office={roster}', 'Review the trade window', date, urgent=True))
    for key, offer in new['offers'].items():
        if key in old['offers'] and old['offers'][key][0] and not offer[0] and offer[1] not in affected | moved:
            items.append(change('offers', f'{offer[2]}’s saved offer needs review',
                                'The target no longer belongs to the saved trade partner.',
                                '/front-offices/shortlist', 'Open saved offers', date))
    if rank is None or before_rank is None:
        limitations.append('standings')
    if not covered_transactions:
        limitations.append('transaction coverage')
    order = {'lineup': 0, 'standings': 1, 'activity': 2, 'offers': 3, 'picks': 4, 'market': 5}
    if goal in {'REBUILD', 'RETOOL'}:
        order.update(picks=0, market=1, offers=2, activity=3, lineup=4, standings=5)
    items.sort(key=lambda item: (not item['urgent'], order[item['kind']], -item['magnitude'], item['title']))
    if len(items) > MAX_CHANGES:
        remaining = len(items) - MAX_CHANGES + 1
        items = items[:MAX_CHANGES - 1] + [change('activity', f'{remaining} more changes',
            'Review your team and league for the other changes.', f'/teams/{roster}', 'Open My Team', date)]
    return items, list(dict.fromkeys(limitations))


def reviewed_evidence(previous, current):
    """Keep earlier facts where a partly prepared publication has gaps."""
    if not previous or previous.get('version') != current['version'] or previous['season'] != current['season']:
        return current
    result = dict(current)
    relevant_players = set(current.get('roster') or previous.get('roster') or {}) | set(current['targets'])
    result['market'] = {**{pid: value for pid, value in previous['market'].items() if pid in relevant_players},
                        **current['market']}
    if not current.get('space') or current['space'][0] is None:
        result['space'] = previous.get('space')
    if current['roster'] is None:
        result['roster'] = previous['roster']
    result['picks'] = dict(sorted({**previous['picks'], **current['picks']}.items())[:MAX_PICKS])
    if current['week'] == previous['week'] and current['basis'] == previous['basis']:
        result['lineup'] = {**previous['lineup'], **{key: value for key, value in current['lineup'].items() if value is not None}}
    return result
