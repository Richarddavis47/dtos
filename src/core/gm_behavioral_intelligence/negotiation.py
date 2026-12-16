"""Observed trade patterns for the already admitted manager and league."""
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from re import fullmatch

from src.core.history_context.timestamps import canonical_utc_timestamp


LATEST = 6
MIN_REPEATED = 3
MIN_SHARE = .60
RECENT_DAYS = 365
YOUNG = 24
VETERAN = 28
POSITION_LABELS = {"QB": "quarterback", "RB": "running back", "WR": "wide receiver", "TE": "tight end"}
PHRASES = {
    "first_in": "received a first-round pick",
    "first_out": "sent a first-round pick",
    "pick_in": "received a pick",
    "pick_out": "sent a pick",
    "picks_for_veteran": "sent a pick and received a player aged 28 or older",
    "veteran_for_picks": "sent a player aged 28 or older and received a pick",
    "young_in": "received a player aged 24 or younger",
    "veteran_in": "received a player aged 28 or older",
    "consolidate": "sent several assets and received one player",
    "diversify": "sent one player and received several assets",
    **{f"position_{key}": f"received a {value}" for key, value in POSITION_LABELS.items()},
}
OPPOSITE = {
    "first_in": "first_out", "first_out": "first_in",
    "pick_in": "pick_out", "pick_out": "pick_in",
    "picks_for_veteran": "veteran_for_picks", "veteran_for_picks": "picks_for_veteran",
    "young_in": "veteran_in", "veteran_in": "young_in",
    "consolidate": "diversify", "diversify": "consolidate",
}


def match_priority(keys):
    """Exact two-way structures lead, followed by named rounds and asset traits."""
    if set(keys) & {"picks_for_veteran", "veteran_for_picks", "consolidate", "diversify"}:
        return 0
    if set(keys) & {"first_in", "first_out"}:
        return 1
    return 2 if keys else 3


def trade_side_patterns(trades, roster_id=None):
    """Keep counts and up to twelve observations, never a second transaction log."""
    by_id = {}
    conflicts = set()
    for row in trades:
        if not row.transaction_id:
            continue
        previous = by_id.setdefault(row.transaction_id, row)
        if previous != row:
            conflicts.add(row.transaction_id)
    rows = [row for key, row in by_id.items() if key not in conflicts]
    dated = sorted((row for row in rows if row.occurred_at),
                   key=lambda row: (row.occurred_at, row.transaction_id))
    rounds = Counter()
    observations = []
    for row in dated:
        if row.package_terms_complete is not True:
            codes = ()
        else:
            codes = set()
            counts = {}
            for direction, ids, types in (
                ("in", row.incoming_asset_ids, row.incoming_asset_types),
                ("out", row.outgoing_asset_ids, row.outgoing_asset_types),
            ):
                picks = [
                    match.groups() for asset_id in ids
                    if (match := fullmatch(r"PICK-(\d{4})-R([1-9]\d*)-ORIG([1-9]\d*)", asset_id))
                ]
                counts[direction] = len(picks)
                if picks:
                    codes.add(f"pick_{direction}")
                if any(int(number) == 1 for _, number, _ in picks):
                    codes.add(f"first_{direction}")
                for year, number, original in picks:
                    horizon = "next" if int(year) <= row.season + 1 else "later"
                    rounds[f"{direction}_round_{number}"] += 1
                    rounds[f"{direction}_{horizon}"] += 1
                    if direction == "out" and original == roster_id:
                        rounds["out_original"] += 1
                if len({year for year, _, _ in picks}) < len(picks):
                    rounds[f"{direction}_multiple_same_draft"] += 1
            if row.incoming_asset_types == ("player",) and len(row.outgoing_asset_types) > 1:
                codes.add("consolidate")
            if row.outgoing_asset_types == ("player",) and len(row.incoming_asset_types) > 1:
                codes.add("diversify")
            if any(age <= YOUNG for age in row.incoming_ages):
                codes.add("young_in")
            if any(age >= VETERAN for age in row.incoming_ages):
                codes.add("veteran_in")
                if counts["out"]:
                    codes.add("picks_for_veteran")
            if counts["in"] and any(age >= VETERAN for age in row.outgoing_ages):
                codes.add("veteran_for_picks")
            codes.update(f"position_{p}" for p in row.incoming_positions if p in POSITION_LABELS)
        if len(observations) == LATEST * 2:
            observations.pop(0)
        observations.append({
            "at": row.occurred_at[:10],
            "terms": row.package_terms_complete is True,
            "codes": sorted(codes),
            "format": row.quarterback_format,
            "reference": row.evidence_references[0] if row.evidence_references else None,
        })
    return {
        "recorded": len(rows),
        "dated": len(dated),
        "unresolved_duplicates": len(conflicts),
        "rounds": dict(sorted(rounds.items())),
        "observations": observations,
    }


@dataclass(frozen=True)
class RepeatedPatterns:
    recent: tuple[dict, ...]
    earlier: tuple[dict, ...]
    eligible: frozenset[str]

    @staticmethod
    def package_terms(partner_receives, partner_sends):
        """Describe the direction and exact asset kinds without using prices."""
        incoming = tuple(partner_receives)
        outgoing = tuple(partner_sends)
        picks_in = tuple(a for a in incoming if a.kind == "pick")
        picks_out = tuple(a for a in outgoing if a.kind == "pick")
        current = set()
        if picks_in:
            current.add("pick_in")
        if picks_out:
            current.add("pick_out")
        if any(a.round == 1 for a in picks_in):
            current.add("first_in")
        if any(a.round == 1 for a in picks_out):
            current.add("first_out")
        if len(incoming) == 1 and incoming[0].kind == "player" and len(outgoing) > 1:
            current.add("consolidate")
        if len(outgoing) == 1 and outgoing[0].kind == "player" and len(incoming) > 1:
            current.add("diversify")
        if any(a.kind == "player" and a.age is not None and a.age >= VETERAN for a in outgoing) and picks_in:
            current.add("veteran_for_picks")
        for asset in incoming:
            if asset.kind != "player":
                continue
            if asset.position in POSITION_LABELS:
                current.add(f"position_{asset.position}")
            if asset.age is not None and 16 <= asset.age <= YOUNG:
                current.add("young_in")
            if asset.age is not None and asset.age >= VETERAN:
                current.add("veteran_in")
                if picks_out:
                    current.add("picks_for_veteran")
        return current

    def match(self, partner_receives, partner_sends):
        return self.matches_for_terms(self.package_terms(partner_receives, partner_sends))

    def matches_for_terms(self, terms):
        keys = (key for key in self.eligible if key in terms)
        return tuple(sorted(keys, key=lambda key: (match_priority((key,)), key)))

    def contrasts_for_terms(self, terms):
        contrasts = tuple(key for key in PHRASES if key in self.eligible
                          and key not in terms and OPPOSITE.get(key) in terms)
        return contrasts

    def describe(self, keys=()):
        keys = keys or tuple(key for key in PHRASES if key in self.eligible)
        lines = []
        for key in keys[:2]:
            rows = [row for row in self.recent if key in row["codes"]]
            if not rows:
                continue
            line = (f"They {PHRASES[key]} in {len(rows)} of {len(self.recent)} recent recorded deals "
                    f"({self.recent[0]['at']} to {self.recent[-1]['at']}).")
            opposite = OPPOSITE.get(key)
            prior = sum(opposite in r["codes"] and key not in r["codes"] for r in self.earlier)
            if prior >= MIN_REPEATED and prior >= MIN_SHARE * len(self.earlier):
                line += f" In {prior} of {len(self.earlier)} earlier recorded deals, they {PHRASES[opposite]}."
            lines.append(line)
        return " ".join(lines)


def repeated_patterns(profile, *, as_of: date, quarterback_format=None):
    """Join only a qualified profile. An incomplete or old history stays neutral."""
    sample = (profile or {}).get("trade_patterns") or {}
    cutoff = (as_of - timedelta(days=RECENT_DAYS)).isoformat()
    rows = [
        r for r in (sample.get("observations") or ())[-LATEST * 2:]
        if (stamp := canonical_utc_timestamp(r["at"] + "T00:00:00Z"))
        and stamp[:10] <= as_of.isoformat()
    ]
    recent = tuple(
        r if quarterback_format and r.get("format") == quarterback_format else
        {**r, "codes": [code for code in r["codes"] if code != "position_QB"]}
        for r in rows[-LATEST:] if r["at"] >= cutoff
    )
    earlier = tuple(rows[:-LATEST])
    eligible = set()
    if len(recent) >= MIN_REPEATED and not sample.get("unresolved_duplicates"):
        for key in PHRASES:
            count = sum(r["terms"] and key in r["codes"] for r in recent)
            if count >= MIN_REPEATED and count >= MIN_SHARE * len(recent):
                eligible.add(key)
    # A first-round match carries more useful information than generic picks.
    if "first_in" in eligible:
        eligible.discard("pick_in")
    if "first_out" in eligible:
        eligible.discard("pick_out")
    return RepeatedPatterns(recent, earlier, frozenset(eligible))


def quarterback_format(positions):
    """Compare QB behavior only in matching QB and Superflex slot formats."""
    normalized = tuple(str(pos).upper().replace("_", "") for pos in positions or ())
    qb = normalized.count("QB")
    flex = normalized.count("SUPERFLEX")
    return f"{qb}QB/{flex}SF" if qb or flex else None
