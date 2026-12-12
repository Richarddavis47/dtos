"""Small, read-only add-one comparisons against the prepared weekly optimum."""
from dataclasses import asdict
from datetime import datetime, timezone
from types import SimpleNamespace

from src.core.intelligence.lineup_review import METHOD, player_kickoff
from src.core.intelligence.roster_diagnostics import _bounded, _qualification
from src.core.player_ownership import PlayerOwnershipIndex
from src.core.projection_intelligence.service import player_availability, projection_row_compatible
from src.core.trade_intelligence.actionable_week import _processing_time, resolve_weeks
from src.core.trade_intelligence.lineup import optimal_legal_lineup
from src.core.valuation.calibration import cached_market_facts


def targets(data, rid, profile, service, *, now=None):
    """Use at most two weekly pools and twelve add-one solves per pool."""
    now = now or datetime.now(timezone.utc)
    league = data['league']
    settings = league.get('settings') or {}
    week = data['week']
    if settings.get('disable_trades') == 1:
        return [], 'Trading is disabled in this league.'
    slots = league.get('roster_positions') or []
    pools = {str(t['roster_id']): t.get('players') or [] for t in data['teams']}
    mine = (profile.get('teams') or {}).get(str(rid))
    if not mine or not _bounded(slots, pools):
        return [], 'A matching Sleeper lineup projection is needed.'
    ownership = PlayerOwnershipIndex(data)
    if not ownership.complete:
        return [], 'League ownership is incomplete.'
    pinned = service.snapshot()
    if not pinned or not _qualification(data, pinned, slots)['calculation_supported']:
        return [], 'League scoring or slot rules could not be verified.'
    cache = {}
    def read(w, *, generation_snapshot):
        if w not in cache:
            cache[w] = service.week_snapshot(w, generation_snapshot=pinned)
        return cache[w]
    reader = SimpleNamespace(snapshot=lambda: pinned, week_snapshot=read, timing_evidence={})
    schedule = profile.get('lineup_review_schedule') or {}
    review = settings.get('trade_review_days')
    clears = _processing_time(now, review) if type(review) is int and 0 <= review <= 14 else None
    if (schedule.get('method') != METHOD or schedule.get('season') != pinned.get('season')
            or not clears or type(settings.get('trade_deadline')) is not int
            or settings.get('disable_trades') != 0 or type(settings.get('last_scored_leg')) is not int):
        return [], 'Trade timing or kickoff times could not be verified.'
    deadline = settings['trade_deadline']
    if 1 <= deadline <= 18 and (week > deadline or settings['last_scored_leg'] >= deadline):
        return [], 'The league trade deadline has passed.'
    if not 1 <= deadline <= 18:
        return [], 'The league trade window could not be verified.'
    found = {}
    reason = 'No verified upgrade in the checked pool. Missing projections or lock times can limit this list.'
    weeks = [week]
    for _ in range(2):
        if not weeks:
            break
        w = weeks.pop()
        if w == week and settings['last_scored_leg'] >= week:
            # Even when the finished week has no projections, resolve the next
            # playing week from the same calendar and playoff bye evidence.
            from services.matchup_season import trade_timing_evidence
            calendar = profile['calendar']
            later = sorted(set(calendar['regular_season_weeks'] or ()) |
                           {n for group in calendar['playoff_rounds'] or () for n in group})
            w = next((n for n in later if n > week and trade_timing_evidence(
                data, n, roster_id=rid).get('postseason') != 'bye'), None)
            if not w:
                break
        publication = read(w, generation_snapshot=pinned)
        if not publication or publication.get('week') != w or any(
                publication.get(k) != pinned.get(k) for k in ('league_id', 'season', 'scoring_profile_id', 'horizon_generation')):
            continue
        rows = publication['players']
        before = mine['weekly'].get(w) or {}
        base = (before.get('optimal') or {}).get('projected_points')
        owned, options = [], []
        for owner, players in pools.items():
            byes = profile['teams'][owner]['weekly'].get(w, {}).get('known_bye_player_ids') or ()
            for player in players:
                pid = str(player['id'])
                row = rows.get(pid) or {}
                score = row.get('canonical_projection')
                if (score is None or pid in byes or player.get('roster_slot') in ('IR', 'Taxi', 'Reserve')
                        or player.get('lineup_eligible') is False or row.get('source_freshness') not in ('Fresh', 'Aging')
                        or not projection_row_compatible(publication, pid, row)):
                    continue
                item = dict(id=pid, position=row.get('position'), fantasy_positions=row.get('fantasy_positions'),
                            projected_points=score)
                if owner == str(rid):
                    if row.get('availability') == 'active' and player_availability(player, row) == 'active':
                        owned.append(item)
                elif (row.get('availability') == 'active' and player_availability(player, row) == 'active'
                      and 'TRADE_FOR' in ownership.resolve(pid, rid)['actions']):
                    options.append((item, player, int(owner)))
        # Do not inflate a gain by dropping uncertain starters from the baseline.
        if base is not None and not {e['asset_id'] for e in before['optimal']['entries']} <= {p['id'] for p in owned}:
            base = None
        # Round-robin the highest projected players by position so a long
        # list of quarterbacks cannot hide a need at RB, WR or TE.
        ranked = []
        counts = {}
        for option in sorted(options, key=lambda x: (-x[0]['projected_points'], x[0]['id'])):
            pos = option[0]['position']
            ranked.append((counts.get(pos, 0), option))
            counts[pos] = counts.get(pos, 0) + 1
        for _, (item, player, owner) in sorted(ranked, key=lambda x: x[0])[:12]:
            pid = item['id']
            proposal = SimpleNamespace(active_roster_id=rid, partner_roster_id=owner, assets_sent=(),
                assets_received=(SimpleNamespace(kind='player', asset_id=pid),))
            after = optimal_legal_lineup([*owned, item], slots, week=w) if base is not None else None
            comparison = {'pre': before, 'post': {'optimal': asdict(after)} if after else {}}
            timing = resolve_weeks(data, proposal, profile, {'active': {week: comparison} if w == week else {}},
                                   reader, now=now)['sides'].get('active', {})
            if timing.get('state') == 'closed':
                return [], timing['reason']
            if w == week and timing.get('state') == 'later' and not weeks and timing.get('week'):
                weeks.append(timing['week'])
            if timing.get('week') != w or not after or not after.available or after.projected_points <= base:
                continue
            kickoff = player_kickoff(data, schedule, w, pid, rows[pid], player)
            if not clears or not kickoff or kickoff <= clears:
                continue
            if timing['state'] == 'unverified' and settings.get('best_ball') != 1:
                continue
            entry = next((e for e in after.entries if e.asset_id == pid), None)
            name = player.get('name') or player.get('full_name')
            gain = round(after.projected_points - base, 2)
            if entry and name and gain > 0:
                found[pid] = dict(pid=pid, name=name, week=w, slot=entry.slot, gain=gain,
                                  ownership=ownership.resolve(pid, rid), before=base, after=after.projected_points)
        if found:
            break
    result = sorted(found.values(), key=lambda r: (-r['gain'], r['pid']))[:3]
    if result:
        facts = cached_market_facts(data.get('market_data') or {}, [r['pid'] for r in result])
        for row in result:
            fact = facts.get(row['pid'])
            row['price'] = fact.value if fact else None
    return result, '' if result else reason
