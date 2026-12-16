"""Bounded exact target replay. Does not prepare a league or run a provider."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from resource import RUSAGE_SELF, getrusage
from statistics import median
import sys
from time import perf_counter

from src.core.trade_intelligence.engine.trade_generator import generate_proposals
from src.core.trade_intelligence.models import TradeAsset

label, output = sys.argv[1:]


def asset(key, owner, *, kind="player", price=100, pos="WR", age=28, round_number=None):
    return TradeAsset(key, kind, key, pos if kind == "player" else None, price,
                      None, price, None, 0, owner, trade_value=price,
                      round=round_number, age=age)


outgoing = tuple(asset(f"player-{p:02}", 1, price=70 + 5 * p) for p in range(12))
outgoing += tuple(asset(f"zz-first-{p}", 1, kind="pick", price=85 + 5 * p, round_number=1) for p in range(5))
target = asset("exact-target", 2, price=100)
incoming = (target,) + tuple(asset(f"return-{p}", 2, price=65 + 10 * p) for p in range(8))
options = {}
profile_bytes = 0
if label == "after":
    from src.core.fois.facts import TradeFact
    from src.core.gm_behavioral_intelligence.negotiation import repeated_patterns, trade_side_patterns
    now = datetime.now(timezone.utc)
    facts = [TradeFact(
        f"match-{i}", now.year, None, occurred_at=(now - timedelta(days=i + 1)).isoformat(),
        incoming_asset_ids=("PICK-2028-R1-ORIG2",), outgoing_asset_ids=("P100",),
        incoming_asset_types=("pick",), outgoing_asset_types=("player",),
        package_terms_complete=True, evidence_references=(f"fixture-{i}",),
    ) for i in range(6)]
    bounded = trade_side_patterns(facts, "2")
    profile_bytes = len(json.dumps(bounded, separators=(",", ":")).encode())
    options["construction_preference"] = repeated_patterns(
        {"trade_patterns": bounded}, as_of=now.date()
    ).match

samples, results = [], []
for _ in range(60):
    start = perf_counter()
    offers = generate_proposals(1, 2, outgoing, incoming, construction_only=True,
                               required_received_asset_id=target.asset_id, **options)
    samples.append(round((perf_counter() - start) * 1e3, 6))
    assert len(offers) and all(target in offer.assets_received for offer in offers)
    result = tuple((tuple(a.asset_id for a in offer.assets_sent),
                    tuple(a.asset_id for a in offer.assets_received)) for offer in offers)
    results.append(sha256(repr(result).encode()).hexdigest())
count = len(offers)
assert len(set(results)) == 1
first = offers[0]
assert sum(a.trade_value for a in first.assets_sent) == 100 == sum(a.trade_value for a in first.assets_received)
Path(output).write_text(json.dumps({
    "labels": label, "runs": len(samples), "provider_calls": 0,
    "construction_ms": {"median": median(samples), "min": min(samples), "max": max(samples)},
    "peak_rss_kib": getrusage(RUSAGE_SELF).ru_maxrss, "derived_profile_bytes": profile_bytes,
    "portfolio_scope": [len(outgoing), len(incoming)], "returned_packages": count,
    "exclusive_result_digest": results[0],
    "budget_scope": "pure construction only; no recommendation or eligibility inference",
    "package_shapes": dict(Counter(offer.package_type for offer in offers)),
    "first_owner_sends": [a.asset_id for a in first.assets_sent],
    "first_owner_receives": [a.asset_id for a in first.assets_received],
}, indent=2) + "\n")
