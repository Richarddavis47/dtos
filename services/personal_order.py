"""Project saved intent onto a compatible publication without writing on reads."""

from src.core.accounts.personal_store import ABSOLUTE_METHOD


def linked_order(*, preserve):
    return {'version': 1, 'preserve': preserve, 'slots': {}, 'excluded': []}


def _fill(size, positions, rest):
    """Assign distinct ordered slots, moving a tail cluster up if the list shrank."""
    placed = {}
    previous = 0
    for i, (position, key) in enumerate(positions):
        slot = min(size - len(positions) + i + 1, max(previous + 1, position))
        placed[slot] = key
        previous = slot
    values = iter(rest)
    return [placed[i] if i in placed else next(values) for i in range(1, size + 1)]


def current_order(document, universe, method):
    """Leave unpriced identities parked. Never reserve an unknown price.

    An older order cannot identify deliberate moves. Keep its surviving sequence
    and interleave new identities at Market positions. For new lists only explicit
    moves constrain the remaining Market order. A Relative move keeps its place
    among surviving members, whereas an Absolute move requests a global rank.
    """
    intent = document['market_order']
    saved = document['order']
    members = set(saved)
    omitted = set(intent['excluded'])
    baseline = document['baseline']
    # An immutable publication cannot add identities under its own original ID.
    # Do not absorb an internally inconsistent extension until a new publication.
    same_source = (baseline.get('source_generation') == universe['source_generation']
                   and baseline.get('source_semantic_generation') == universe['source_semantic_generation'])
    market = [row['asset_id'] for row in universe['rows'] if row['asset_id'] not in omitted
              and (not same_source or row['asset_id'] in members)]
    active = set(market)
    slots = intent['slots']
    surviving = [key for key in saved if key in active]
    parked = [key for key in saved if key not in active]
    if intent['preserve']:
        inherited = [k for k in surviving if k not in slots]
        old = iter(inherited)
        rest = [next(old) if k in members else k for k in market if k not in slots]
    else:
        rest = [k for k in market if k not in slots]
    if method == ABSOLUTE_METHOD:
        anchors = [(slots[k], k) for k in surviving if k in slots]
        anchors.sort(key=lambda pair: pair[0])
        return _fill(len(market), anchors, rest), parked
    # New arrivals retain their Market positions, displacing the saved ranks.
    if intent['preserve']:
        ordered = surviving
    else:
        anchors = [(i, k) for i, k in enumerate(surviving, 1) if k in slots]
        ordered = _fill(len(surviving), anchors, [k for k in rest if k in members])
    old = iter(ordered)
    return [next(old) if k in members else k for k in market], parked


def remember_order(document, active, parked, moved=None):
    """Materialize only on an intentional edit. Keep absent identities and tiers."""
    previous = document['order']
    missing = set(parked)
    pending = [(i, k) for i, k in enumerate(previous, 1) if k in missing]
    order = _fill(len(active) + len(parked), pending, active)
    before = set(previous)
    document['baseline']['ids'].extend(k for k in active if k not in before)
    document['order'] = order
    if moved:
        slots = document['market_order']['slots']
        for rank, key in enumerate(active, 1):
            if key in slots or key == moved:
                slots[key] = rank
