"""Read facts about a prepared lineup without filling missing projections."""

from services.trade_lineup_evidence import number
from src.core.intelligence import lineup_eligible_positions, lineup_slot_eligible


_PROJECTION_GAPS = {
    'NO_PLAYER_RECORD': 'Sleeper supplied no projection for this player and week',
    'NO_SCORING_STATISTICS': 'Sleeper supplied no usable scoring statistics',
    'MISSING_FIRST_DOWNS': 'Your league scores first downs, but Sleeper did not project them for this player.',
    'UNSUPPORTED_SCORING': 'No reported stat scores for this player under your league’s rules',
}


def player_gap(row):
    if not row:
        return 'No player-week projection is prepared'
    if row.get('compatible') is False:
        return 'The recorded player, week or scoring does not match'
    if row.get('missing_projection_reason') in _PROJECTION_GAPS:
        return _PROJECTION_GAPS[row['missing_projection_reason']]
    if not number(row.get('canonical_projection')):
        return 'The prepared record has no numerical projection'
    if not lineup_eligible_positions(row):
        return 'The prepared record has no verified lineup eligibility'
    return 'The recorded lineup calculation could not verify cover for this player'


def missing_cover(missing, players, identities, slots):
    """Name the missing input and candidate slots, without assigning a player."""
    for player_id in missing:
        row = players.get(player_id) or {}
        name = identities.get(player_id) or 'Player identity not resolved'
        positions = lineup_eligible_positions(row)
        eligible = tuple(dict.fromkeys(slot for slot in slots
                                       if any(lineup_slot_eligible(pos, slot) for pos in positions)))
        yield {
            'player_id': player_id, 'name': name, 'eligible_slots': eligible,
            'reason': player_gap(row),
        }


def coverage_reason(gap):
    slots = ', '.join(gap['eligible_slots'])
    return gap['name'] + (f' ({slots})' if slots else '') + ' — ' + gap['reason'] + '.'
