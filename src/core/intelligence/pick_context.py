"""Non-scalar, generation-scoped pick portfolio evidence."""
from collections import Counter
import hashlib
import json

RANGE_METHOD = 'pick-slot-interval-1'
STANDINGS_METHOD = 'pick-standings-thirds-1'
MAX_RANGE_TRANSITIONS = 128


def _tier(slot, size):
    outer = size // 3
    return 'EARLY' if slot <= outer else 'LATE' if slot > size - outer else 'MID'


def assess_pick_range(pick, *, league_id):
    """Classify a sourced draft-order interval, never a Market price or seed.

    No provider currently guarantees a future finish interval for every team.
    Absent such evidence UNKNOWN is deliberate. An interval must stay inside
    one third of the league's draft order to support EARLY/MID/LATE.
    """
    result = dict(pick)
    for key in ('exact_slot', 'exact_slot_established', 'range_reference', 'range_generation', 'pick_tier_label'):
        result.pop(key, None)
    result.update(projected_range='UNKNOWN', projected_range_confidence='LOW',
                  range_supported=False, range_method=RANGE_METHOD,
                  range_reasons=['NO_SUPPORTED_DRAFT_ORDER_INTERVAL'])
    evidence = pick.get('range_evidence') or {}
    year = pick.get('year', pick.get('season'))
    if not evidence:
        return result
    if (evidence.get('league_id') != league_id
            or str(evidence.get('original_roster_id')) != str(pick.get('original_roster_id'))
            or evidence.get('year') != year
            or not evidence.get('reference') or not evidence.get('generation')):
        result['range_reasons'] = ['RANGE_EVIDENCE_IDENTITY_OR_GENERATION_UNAVAILABLE']
        return result
    if evidence.get('concept') == 'sleeper_standings_thirds':
        return _assess_standings(result, evidence)
    lower, upper, size = (evidence.get(k) for k in ('earliest_slot', 'latest_slot', 'league_size'))
    if (any(not isinstance(x, int) or isinstance(x, bool) for x in (lower, upper, size))
            or not 1 <= lower <= upper <= size or size < 3
            or evidence.get('draft_order_rules_supported') is not True
            or evidence.get('data_complete') is not True):
        result['range_reasons'] = ['DRAFT_ORDER_OR_COVERAGE_UNSUPPORTED']
        return result
    # A playoff seed is not a draft-order interval. The canonical upstream
    # source must explicitly establish the latter under this league's rules.
    if evidence.get('concept') != 'draft_order_interval':
        result['range_reasons'] = ['NOT_DRAFT_ORDER_EVIDENCE']
        return result
    stage = evidence.get('season_stage')
    if stage not in {'regular_season', 'postseason', 'complete'}:
        result['range_reasons'] = ['SEASON_STAGE_UNSUPPORTED']
        return result
    if _tier(lower, size) != _tier(upper, size):
        result['range_reasons'] = ['INTERVAL_CROSSES_RANGE_BOUNDARY']
        return result
    locked = (evidence.get('result_locked') is True
              and evidence.get('all_round_components_complete') is True
              and stage == 'complete')
    result.update(projected_range=_tier(lower, size), range_supported=True,
                  projected_range_confidence='HIGH' if locked else 'MEDIUM' if stage == 'postseason' else 'LOW',
                  range_reasons=['RESULT_LOCKED' if locked else 'PROJECTED_INTERVAL_NOT_LOCKED'],
                  range_reference=evidence['reference'], range_generation=evidence['generation'])
    if lower == upper and locked:
        round_number = pick.get('round')
        if isinstance(round_number, int) and not isinstance(round_number, bool) and round_number > 0:
            result['exact_slot'] = f"{round_number}.{lower:02d}"
            result['exact_slot_established'] = True
    return result


def _assess_standings(result, evidence):
    """Use an admitted original-franchise placement or native draft assignment."""
    result['range_method'] = STANDINGS_METHOD
    result['range_generation'] = evidence['generation']
    result['range_reference'] = evidence['reference']
    first, last, size = (evidence.get(k) for k in ('first_rank', 'last_rank', 'league_size'))
    exact = evidence.get('sleeper_draft_slot')
    round_number = result.get('round')
    if (type(size) is int and type(exact) is int and 1 <= exact <= size
            and type(round_number) is int and round_number == evidence.get('round') and round_number > 0):
        slot = f'{round_number}.{exact:02d}'
        result.update(exact_slot=slot, exact_slot_established=True, projected_range=_tier(exact, size),
                      projected_range_confidence='HIGH', range_reasons=['SLEEPER_CONFIRMED_SLOT'],
                      pick_tier_label=f'Confirmed Sleeper slot {slot}')
        return result
    if (any(type(n) is not int for n in (first, last, size)) or size < 3
            or not 1 <= first <= last <= size):
        result['range_reasons'] = ['ORIGINAL_FRANCHISE_STANDING_UNVERIFIED']
        result['pick_tier_label'] = evidence.get('standing_gap') or 'Tier undetermined: original franchise rank is not verified.'
        return result
    earliest, latest = _tier(size + 1 - last, size), _tier(size + 1 - first, size)
    if earliest != latest:
        result['range_reasons'] = ['STANDINGS_TIE_CROSSES_TIER_BOUNDARY']
        result['pick_tier_label'] = 'Tier undetermined: an unresolved standings tie crosses a tier boundary.'
        return result
    rank = str(first) if first == last else f'{first}–{last}'
    result.update(projected_range=earliest, range_supported=True,
                  range_reasons=['CURRENT_STANDINGS_ESTIMATE'],
                  pick_tier_label=f"{earliest.title()} estimate · {evidence['basis']} · original franchise rank {rank} of {size}")
    return result


def active_draft_slots(data, league_id, roster_ids):
    """Sleeper's full linear rookie slot map is binding only after the draft starts."""
    drafts = {}
    for draft in data.get('drafts') or ():
        settings = draft.get('settings') or {}
        raw = draft.get('slot_to_roster_id')
        year = str(draft.get('season') or '')
        if (str(draft.get('league_id')) != league_id or not draft.get('draft_id') or not year.isdecimal()
                or draft.get('type') != 'linear' or settings.get('player_type') != 1
                or settings.get('reversal_round', 0) != 0
                or draft.get('status') not in {'drafting', 'paused'}
                or type(settings.get('rounds')) is not int or not isinstance(raw, dict)
                or settings.get('teams') != len(roster_ids) or len(raw) != len(roster_ids)):
            continue
        if any(not str(k).isdecimal() or type(v) is not int for k, v in raw.items()):
            continue
        slots = {int(k): v for k, v in raw.items()}
        if set(slots) != set(range(1, len(roster_ids) + 1)) or set(slots.values()) != roster_ids:
            continue
        # Competing draft IDs or assignments cannot confirm an exact slot.
        entry = (str(draft['draft_id']), settings['rounds'], {rid: slot for slot, rid in slots.items()})
        drafts.setdefault(int(year), []).append(entry)
    return {year: entries[0] for year, entries in drafts.items() if all(e == entries[0] for e in entries)}


def publish_pick_context(data):
    """Bind pick tiers from one prepared Sleeper league before its readers run."""
    from services.standings import standings_order

    league = data.get('league') or {}
    league_id, season = str(league.get('league_id') or ''), str(league.get('season') or '')
    ledger = data.get('pick_ledger')
    if not league_id or not isinstance(ledger, list) or not ledger:
        return
    if any(p.get('league_id') not in (None, league_id) for p in ledger):
        raise ValueError('Cross-league pick ledger')
    def has_identity(pick):
        return all(type(n) is int and n > 0 for n in (
            pick.get('year', pick.get('season')), pick.get('round'), pick.get('original_roster_id')))
    if not any(has_identity(pick) for pick in ledger):
        return  # An index-only retained asset reference is not a source pick.
    order = standings_order(data) if season.isdecimal() else {'teams': data.get('teams') or [], 'placements': {}, 'reason': None}
    placements = order['placements'] if str(data.get('season', season)) == season else {}
    size = len(order['teams'])
    roster_ids = {t['roster_id'] for t in order['teams'] if type(t.get('roster_id')) is int}
    drafts = active_draft_slots(data, league_id, roster_ids) if str(data.get('season', season)) == season else {}
    through = (league.get('settings') or {}).get('last_scored_leg')
    basis = f"{season} standings" + (f" through Week {through}" if type(through) is int and through > 0 else '')
    ref = f'Sleeper {basis} · record, then Points For'
    generation = hashlib.sha256(json.dumps([league_id, season, through, sorted(placements.items())],
                                          separators=(',', ':')).encode()).hexdigest()
    qb_slots = data.get('roster_positions') or league.get('roster_positions') or ()
    two_qb = 'SUPER_FLEX' in qb_slots or qb_slots.count('QB') >= 2
    prepared = []
    for pick in ledger:
        if not has_identity(pick):
            prepared.append(pick)
            continue
        year = pick.get('year', pick.get('season'))
        rid = pick.get('original_roster_id')
        rd = pick.get('round')
        if not season.isdecimal() or year < int(season):
            prepared.append(assess_pick_range(pick, league_id=league_id))
            continue
        first, last = placements.get(rid, (None, None))
        draft_id, rounds, slots = drafts.get(year, (None, 0, {}))
        exact = slots.get(rid) if 1 <= rd <= rounds else None
        if year == int(season) and exact is None:
            prepared.append(assess_pick_range({**pick, 'range_evidence': None}, league_id=league_id))
            continue
        if year > int(season) + 1:
            first = last = None
            reason = 'this draft class is too far out for a standings-based estimate.'
        else:
            reason = order['reason'].removeprefix('Ranking unavailable: ') if not placements and order['reason'] else None
        evidence = dict(concept='sleeper_standings_thirds', league_id=league_id, year=year,
                        round=rd, original_roster_id=rid, league_size=size, first_rank=first, last_rank=last,
                        basis=basis, reference=f'Sleeper draft {draft_id}' if exact is not None else ref,
                        generation=generation, standings_revision=generation, sleeper_draft_slot=exact,
                        result_locked=exact is not None, two_qb=two_qb)
        if reason:
            evidence['standing_gap'] = f'Tier undetermined: {reason}'
        prepared.append(assess_pick_range({**pick, 'range_evidence': evidence}, league_id=league_id))
    pick_portfolio((pick for pick in prepared if has_identity(pick)), league_id=league_id, generation=STANDINGS_METHOD)
    data['pick_ledger'] = prepared
    for team in data.get('teams') or ():
        roster = team.get('roster_id')
        team['picks_owned'] = [p for p in prepared if str(p.get('current_owner_id')) == str(roster)]
        team['picks_traded_away'] = [p for p in prepared if str(p.get('original_roster_id')) == str(roster)
                                     and str(p.get('current_owner_id')) != str(roster)]


def pick_portfolio(picks, *, league_id, generation):
    """Count owned assets without inventing range, class quality or utility.

    Original-franchise exposure is independent of current ownership. Range
    labels only count when the upstream evidence explicitly supports them.
    """
    years, rounds, originals, ranges, confidence = (Counter() for _ in range(5))
    seen = set()
    for pick in picks:
        year = pick.get('year', pick.get('season'))
        round_number = pick.get('round')
        original = pick.get('original_roster_id')
        identity = (year, round_number, original)
        if identity in seen:
            raise ValueError('Duplicate pick identity in portfolio')
        seen.add(identity)
        if pick.get('league_id') not in (None, league_id):
            raise ValueError('Cross-league pick portfolio')
        years[str(year) if year is not None else 'UNKNOWN'] += 1
        rounds[str(round_number) if round_number is not None else 'UNKNOWN'] += 1
        originals[str(original) if original is not None else 'UNKNOWN'] += 1
        band = pick.get('projected_range') if pick.get('range_supported') is True else None
        if band not in {'EARLY', 'MID', 'LATE'}:
            band = 'UNKNOWN'
        ranges[band] += 1
        confidence[str(pick.get('projected_range_confidence') or 'LOW') if band != 'UNKNOWN' else 'LOW'] += 1
    return {'league_id': league_id, 'generation': generation,
            'years': dict(sorted(years.items())), 'rounds': dict(sorted(rounds.items())),
            'original_franchise_exposure': dict(sorted(originals.items())),
            'projected_range_distribution': dict(sorted(ranges.items())),
            'range_confidence_distribution': dict(sorted(confidence.items())),
            'timing': 'Draft years, not a forecast of class quality or current lineup production.',
            'score': None}


def record_range_history(store, picks, *, league_id, observed_at):
    """Atomic compact metadata history, bounded per pick; no source copies.

    Unchanged semantic states execute no writes, including timestamp updates.
    A -> B -> A is retained. Oldest transitions beyond the explicit cap are
    summarized by a discarded count; canonical source history is untouched.
    """
    written = 0
    with store.connection() as connection:
        connection.execute('BEGIN IMMEDIATE')
        for pick in picks:
            key = json.dumps([str(league_id), pick.get('year', pick.get('season')),
                              pick.get('round'), pick.get('original_roster_id')], separators=(',', ':'))
            state = {k: pick.get(k) for k in ('projected_range', 'projected_range_confidence', 'range_method')}
            state['exact_slot'] = pick.get('exact_slot') if pick.get('exact_slot_established') is True else None
            row = connection.execute("SELECT value FROM metadata WHERE namespace='pick_range_history' AND key=?", (key,)).fetchone()
            prior = json.loads(row[0]) if row else {'events': [], 'discarded_transitions': 0}
            events = prior['events']
            previous = events[-1] if events else None
            if previous and previous['state'] == state:
                continue
            inputs = pick.get('range_evidence') or {}
            # Only explicit source revisions can establish causal reason codes.
            revisions = {k: inputs[k] for k in ('standings_revision', 'team_strength_revision',
                'playoff_revision', 'season_stage', 'data_complete', 'result_locked') if k in inputs}
            reasons = []
            if previous is None:
                reasons = ['INITIAL_OBSERVATION']
            elif previous['state']['range_method'] != state['range_method']:
                reasons = ['METHODOLOGY_CHANGED']
            else:
                for field, reason in (('standings_revision', 'STANDINGS_CHANGED'),
                    ('team_strength_revision', 'TEAM_STRENGTH_CHANGED'),
                    ('playoff_revision', 'PLAYOFF_POSITION_CHANGED'),
                    ('season_stage', 'SEASON_STAGE_ADVANCED'), ('data_complete', 'DATA_COVERAGE_CHANGED'),
                    ('result_locked', 'RESULT_LOCKED')):
                    if field in revisions and field in previous['source_revisions'] and revisions[field] != previous['source_revisions'][field]:
                        if field == 'result_locked' and revisions[field] is not True:
                            continue
                        if field == 'season_stage':
                            stages = {'preseason': 0, 'regular_season': 1, 'postseason': 2, 'complete': 3}
                            if stages.get(revisions[field], -1) <= stages.get(previous['source_revisions'][field], -1):
                                continue
                        reasons.append(reason)
                if state['exact_slot'] is not None and previous['state']['exact_slot'] != state['exact_slot']:
                    reasons.append('EXACT_SLOT_ESTABLISHED')
                if not reasons:
                    reasons = ['SEMANTIC_CHANGE_CAUSE_UNAVAILABLE']
            events.append({'state': state, 'observed_at': observed_at,
                           'source_revisions': revisions, 'reasons': reasons})
            overflow = max(0, len(events) - MAX_RANGE_TRANSITIONS)
            value = {'events': events[-MAX_RANGE_TRANSITIONS:],
                     'discarded_transitions': prior['discarded_transitions'] + overflow}
            connection.execute("INSERT INTO metadata(namespace,key,value) VALUES('pick_range_history',?,?) "
                               "ON CONFLICT(namespace,key) DO UPDATE SET value=excluded.value,updated_at=CURRENT_TIMESTAMP",
                               (key, json.dumps(value, sort_keys=True, separators=(',', ':'))))
            written += 1
    return written


def prepare_pick_context(data, store, *, observed_at):
    """Synchronization-only publication; request consumers stay read-only."""
    league_id = str((data.get('league') or {}).get('league_id') or '')
    if not league_id:
        raise ValueError('Pick preparation requires an active league')
    publish_pick_context(data)
    prepared = data.get('pick_ledger') or []
    count = record_range_history(store, prepared, league_id=league_id, observed_at=observed_at)
    return {'semantic_history_writes': count, 'picks': len(prepared), 'method': STANDINGS_METHOD}
