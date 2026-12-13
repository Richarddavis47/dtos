from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import json
import subprocess
from tempfile import TemporaryDirectory

from services.commissioner import comparable_pick_leader
from services.pick_watchlist import home_pick_movement, watchlist
from src.core.data_platform.pick_quotes import canonical_pick_market
from src.core.history_context.metadata import MinimalMetadataStore
from src.core.intelligence.pick_context import RANGE_METHOD, publish_pick_context, record_range_history
from src.core.valuation.normalization import prepare_market_normalization
from tests.test_pick_watch_and_roster_market import pick_fixture

CLOCK = datetime(2026, 12, 12, 22, tzinfo=timezone.utc)
TIMES = ['2026-12-09T18:00:00Z', '2026-12-10T18:00:00Z', '2026-12-11T18:00:00Z']
KEY = (2027, 1, 1)

def scope_pick(data, key=KEY):
    return next(row for row in data['pick_ledger'] if tuple(row[name] for name in (
        'season', 'round', 'original_roster_id')) == key)

def format_control(superflex):
    data = pick_fixture(superflex=superflex)
    pick = scope_pick(data)
    movement = watchlist(data, 1)[KEY]
    assert movement['previous_tier'] == 'Early' and pick['projected_range'] == 'LATE'
    price = canonical_pick_market(pick, data['market_data'])
    previous = canonical_pick_market({**pick, 'projected_range': 'EARLY'}, data['market_data'])
    assert price['normalized_market_price'] == previous['normalized_market_price']
    unchanged = [row for rid in range(1, 11) for row in watchlist(data, rid).values() if row['watch_change'].startswith('Tier unchanged')][0]
    unchanged_data = {**data, 'pick_ledger': [unchanged]}
    assert home_pick_movement(unchanged_data, unchanged['current_owner_id'], Path('/nonexistent/metadata.sqlite3'), now=CLOCK) == []
    data['pick_ledger'] = [pick]
    with TemporaryDirectory() as scratch:
        store = MinimalMetadataStore(Path(scratch) / 'metadata.sqlite3')
        assert home_pick_movement(data, 1, store.path, now=CLOCK)[0]['holder'] == 'Week3 is a bigger joke'
        assert home_pick_movement(data, 2, store.path, now=CLOCK) == []
        league_id = data['league']['league_id']
        record_range_history(store, [{**pick, 'range_method': RANGE_METHOD}], league_id=league_id, observed_at=TIMES[0])
        slots = {str(i): i for i in range(1, 11)}
        data['drafts'] = [{'league_id': league_id, 'draft_id': 'fixture-draft', 'season': '2027',
                           'type': 'linear', 'status': 'drafting', 'slot_to_roster_id': slots,
                           'settings': {'player_type': 1, 'rounds': 4, 'teams': 10}}]
        publish_pick_context(data)
        record_range_history(store, data['pick_ledger'], league_id=league_id, observed_at=TIMES[1])
        initial = home_pick_movement(data, 1, store.path, now=CLOCK)[0]
        assert initial['identity'] == 'PICK-2027-R1-ORIG1' and initial['change'] == 'Slot unconfirmed → confirmed slot 1.01'
        slots.update({'1': 2, '2': 1})
        publish_pick_context(data)
        record_range_history(store, data['pick_ledger'], league_id=league_id, observed_at=TIMES[2])
        corrected = home_pick_movement(data, 1, store.path, now=CLOCK)[0]
        assert corrected['identity'] == initial['identity'] and corrected['change'] == '1.01 → confirmed slot 1.02'
        assert corrected['holder'] == initial['holder']
        assert home_pick_movement(data, 1, store.path, now=datetime(2026, 12, 24, tzinfo=timezone.utc)) == []
    lead = comparable_pick_leader(data)
    if price['normalized_market_price'] is not None:
        assert lead['leaders'][0]['asset'] == initial['identity']
        assert lead['leaders'][0]['price'] == canonical_pick_market(scope_pick(data), data['market_data'])['normalized_market_price']
    absent = deepcopy(data)
    absent['market_data'] = {}
    assert comparable_pick_leader(absent) == {'reason': 'No common prepared Market price basis establishes a leading pick.'}
    zero = deepcopy(data)
    zero['market_data']['pick_quotes']['DynastyProcess'] = []
    for quote in zero['market_data']['pick_quotes']['FantasyCalc']:
        quote['value'] = 0
    prepare_market_normalization(zero['market_data'])
    zero_lead = comparable_pick_leader(zero)
    if price['normalized_market_price'] is not None:
        assert zero_lead['leaders'][0]['price'] == 0, zero_lead
    return dict(format='Superflex' if superflex else '1-QB', transferred_pick=initial['identity'],
                tier_before='Early', tier_after='Late', generic_points=price['normalized_market_price'],
                verified_exact_slot=initial['change'], corrected_exact_slot=corrected['change'],
                holder=corrected['holder'], commissioner=lead, missing_commissioner=comparable_pick_leader(absent),
                zero_commissioner=zero_lead, stale_alert_visible=False, unrelated_roster_alert_visible=False)

print(json.dumps({'source': subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                  'scope': 'Independent disposable prepared controls. No production account reads or writes.',
                  'formats':[format_control(True), format_control(False)]}, indent=2))
