from collections import Counter
from src.core.intelligence import TradeProposal
def tier_down(active,partner,sent,received,target,profile,admission):
    """Only broaden a requested purchase using the existing final shortlist."""
    if not admission.capacity_supported or not profile or target.kind != 'player' or not target.position:
        return []
    def starts(rid):
        weeks = profile['teams'].get(str(rid), {}).get('weekly', {})
        return Counter(e['asset_id'] for w in weeks.values() if w.get('available')
                       for e in w['optimal']['entries'])
    own, other = starts(active), starts(partner)
    if not other[target.asset_id]:
        return []
    def players(pool,rid):
        return [a for a in pool if a.kind == 'player' and a.position and a.asset_id in admission.active[rid]]
    sellers = [a for a in players(sent,active) if a.position == target.position
               and own[a.asset_id] and a.trade_value > target.trade_value]
    if not sellers:
        return []
    anchor = min(sellers, key=lambda a:(-own[a.asset_id], -a.trade_value, a.asset_id))
    picks = [a for a in sent if a.kind == 'pick']
    rows = []
    for upgrade in players(received, partner):
        if not other[upgrade.asset_id] or upgrade.position == target.position:
            continue
        total = target.trade_value + upgrade.trade_value
        for spare in players(sent, active):
            if spare.position == target.position or own[spare.asset_id] >= other[upgrade.asset_id]:
                continue
            need = total - anchor.trade_value - spare.trade_value
            if need <= 0 or not picks:
                continue
            pick = min(picks, key=lambda p:(abs(p.trade_value - need), p.asset_id))
            gap = abs(need - pick.trade_value)
            if gap >= need or gap * 20 > max(total,total-need+pick.trade_value):
                continue
            rows.append(((-other[upgrade.asset_id],-upgrade.trade_value,gap,spare.asset_id,pick.asset_id,upgrade.asset_id),spare,pick,upgrade))
    selected = []
    for _,spare,pick,upgrade in sorted(rows,key=lambda r:r[0]):
        if selected and spare.position == selected[0].assets_sent[1].position:
            continue
        give, take = (anchor,spare,pick),(target,upgrade)
        if admission.allows(active,partner,give,take):
            selected.append(TradeProposal(active,partner,give,take,'Starter exchange with draft compensation'))
        if len(selected)==2:break
    return selected
