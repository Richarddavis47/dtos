"""Last-pass candidate construction using already prepared starter evidence.

No scoring, optimizer, provider calls or qualification decisions. The gauge band
prioritizes extra probes only. It never filters regular search results.
"""
from collections import Counter

from src.core.intelligence import TradeProposal


def _starts(team):
    weeks = team.get('weekly') or {}
    if not weeks or not all(row.get('available') for row in weeks.values()):
        return None
    return Counter(entry['asset_id'] for row in weeks.values() for entry in row['optimal']['entries'])


def _compensation(need, total, picks):
    """Nearest exact pick only where it narrows the gap into the raw 5% band."""
    if need <= 0 or not picks:
        return None
    pick = min(picks, key=lambda a: (abs(a.trade_value - need), a.asset_id))
    gap = abs(need - pick.trade_value)
    if gap < need and gap * 20 <= max(total, total - need + pick.trade_value):
        return pick, gap
    return None


def capital_swaps(outgoing, incoming, own_team, other_team, own_assets, other_assets, picks):
    """Cross-position pairs with more recipient opportunities than donor starts."""
    def spare(rows, team):
        starts = _starts(team)
        if starts is None:
            return []
        candidates = []
        for row in rows:
            if not row['position'] or len(row['weeks']) <= starts[row['asset_id']]:
                continue
            lift = sum(w['incoming_projection'] - w['baseline_projection'] for w in row['weeks'])
            candidates.append((lift, row))
        return sorted(candidates, key=lambda r: (-r[0], r[1]['asset_id']))[:12]

    offers = []
    sales, buys = spare(outgoing, own_team), spare(incoming, other_team)
    for their_gain, sale in sales:
        for our_gain, buy in buys:
            if sale['position'] == buy['position']:
                continue
            cost = other_assets[buy['asset_id']].trade_value
            give = own_assets[sale['asset_id']].trade_value
            match = _compensation(cost - give, cost, picks[:24])
            if match:
                pick, gap = match
                order = (-min(our_gain, their_gain), gap, sale['asset_id'], buy['asset_id'])
                offers.append((order, sale, buy, pick.asset_id))
    return sorted(offers, key=lambda r: r[0])[:2]


def spare_weeks(row, team):
    """Count demonstrated recipient gains on weeks the donor can sit this player."""
    weekly = team['weekly']
    return sum(not w['donor_optimal_starter'] and bool(
        (weekly.get(w['week']) or weekly.get(str(w['week'])) or {}).get('available'))
        for w in row['weeks'])


def tier_down(active, partner, sent, received, target, profile, admission):
    """Try two distinct depth positions within the final Trade For shortlists."""
    if not admission.capacity_supported or not profile or target.kind != 'player' or not target.position:
        return []
    own = _starts(profile['teams'].get(str(active), {}))
    other = _starts(profile['teams'].get(str(partner), {}))
    if not own or not other or not other[target.asset_id]:
        return []

    def players(pool, rid):
        return [a for a in pool if a.kind == 'player' and a.position and a.asset_id in admission.active[rid]]

    sellers = [a for a in players(sent, active) if a.position == target.position
               and own[a.asset_id] and a.trade_value > target.trade_value]
    if not sellers:
        return []
    anchor = min(sellers, key=lambda a: (-own[a.asset_id], -a.trade_value, a.asset_id))
    picks = [a for a in sent if a.kind == 'pick']
    rows = []
    for upgrade in players(received, partner):
        if not other[upgrade.asset_id] or upgrade.position == target.position:
            continue
        total = target.trade_value + upgrade.trade_value
        for spare in players(sent, active):
            if spare.position == target.position or own[spare.asset_id] >= other[upgrade.asset_id]:
                continue
            match = _compensation(total - anchor.trade_value - spare.trade_value, total, picks)
            if match:
                pick, gap = match
                order = (-other[upgrade.asset_id], -upgrade.trade_value, gap,
                         spare.asset_id, pick.asset_id, upgrade.asset_id)
                rows.append((order, spare, pick, upgrade))
    selected = []
    for _, spare, pick, upgrade in sorted(rows, key=lambda r: r[0]):
        if selected and spare.position == selected[0].assets_sent[1].position:
            continue
        give, take = (anchor, spare, pick), (target, upgrade)
        if admission.allows(active, partner, give, take):
            selected.append(TradeProposal(active, partner, give, take, 'Starter exchange with draft compensation'))
        if len(selected) == 2:
            break
    return selected


def targeted_probes(data, workspace, reader, intent, target, partner, outgoing, incoming, diagnostics):
    from services.trade_candidate_admission import CandidateAdmission
    from src.core.intelligence import resolve_trade_strategy
    from src.core.intelligence.team_strength import compatible_profile

    if target.kind != 'player' or resolve_trade_strategy(intent)['strategy'] != 'WIN NOW':
        return []
    snapshot = reader.snapshot()
    profile = compatible_profile(data, snapshot)
    if not profile:
        return []
    admission = CandidateAdmission(data, workspace, snapshot)
    active = workspace['active_roster_id']
    ids = diagnostics.get('shortlisted_asset_ids', {})
    sent = [a for a in outgoing if a.asset_id in ids.get('sent', ()) and admission.owned(a, active)]
    received = [a for a in incoming if a.asset_id in ids.get('received', ()) and admission.owned(a, partner)]
    if target not in received:
        return []
    return tier_down(active, partner, sent, received, target, profile, admission)


def complement_id(player_price, pick, opportunities, assets, donor):
    """Try the remaining cost of a supported starter after one exact pick.

    This uses the existing construction band only to propose an extra player.
    A spare week is a possible use on the receiving team, never a net gain.
    """
    gap = player_price - pick.trade_value
    if gap <= 0:
        return None
    choices = []
    for row in opportunities:
        asset = assets[row['asset_id']]
        if asset.trade_value is None or asset.trade_value <= 0:
            continue
        residual = abs(gap - asset.trade_value)
        if residual >= gap or residual * 20 > max(player_price, pick.trade_value + asset.trade_value):
            continue
        weeks = spare_weeks(row, donor)
        if weeks:
            choices.append((residual, -weeks, asset.asset_id))
    return min(choices)[2] if choices else None


def ordered_swaps(complementary, reserves):
    """Preserve the strongest two-sided opportunities before reserve probes.

    A club may receive only a few slots in the round-robin. An extra reserve
    idea must not push an existing complementary pair beyond that cutoff.
    """
    seen = set()
    for row in (*complementary, *reserves):
        _, sale, buy, pick = row
        key = sale['asset_id'], buy['asset_id'], pick
        if key not in seen:
            seen.add(key)
            yield row


def reserve_upgrades(outgoing, incoming, own, other, assets, targets, picks):
    """Probe unused depth plus an exact pick, including same-position trades.

    A spare price alone is insufficient. Look for a slot the seller can use
    or a target the seller doesn't project to start. Neither establishes
    insurance, actual post-trade production or willingness to trade.
    """
    ours, theirs = _starts(own), _starts(other)
    if not ours or not theirs or not picks:
        return []

    def lift(row):
        return sum(w['incoming_projection'] - w['baseline_projection'] for w in row['weeks'])

    buys = sorted(incoming, key=lambda row: (-lift(row), row['asset_id']))[:12]
    sales = sorted((a for a in assets.values() if a.kind == 'player' and a.trade_value
                    and a.position in ('QB', 'RB', 'WR', 'TE') and not ours[a.asset_id]),
                   key=lambda a: (-a.trade_value, a.asset_id))[:12]
    utility = {r['asset_id']: r for r in outgoing}
    offers = []
    for buy in buys:
        target = targets[buy['asset_id']]
        options = []
        for asset in sales:
            sale = utility.get(asset.asset_id)
            if not sale and theirs[target.asset_id]:
                continue
            match = _compensation(target.trade_value - asset.trade_value, target.trade_value, picks[:24])
            if not match:
                continue
            pick, gap = match
            order = (not sale, -len(buy['weeks']), -lift(buy), gap, -lift(sale) if sale else 0,
                     asset.asset_id, target.asset_id, pick.asset_id)
            options.append((order, sale or {'asset_id': asset.asset_id, 'position': asset.position, 'weeks': []},
                            buy, pick.asset_id))
        if options:
            offers.append(min(options, key=lambda x: x[0]))
    return sorted(offers, key=lambda x: x[0])[:2]
