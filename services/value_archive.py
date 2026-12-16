"""Bounded observations in the existing SQLite metadata store. Only sync writes."""

import json
import zlib
from datetime import datetime, timezone
from services.franchise_value import (
    instant,
    signature,
    signature_of_prices,
    snapshot,
    comparable,
    measure,
)

LIMIT = 64


def storage():
    from src.core.history_context.metadata import minimal_metadata_store

    return minimal_metadata_store


def scope(league, season):
    return "franchise-v1-" + signature([str(league), str(season)])


def pack(value):
    raw = json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()
    if len(raw) > 4 * 1024**2:
        raise ValueError("Observation exceeds evidence budget")
    return zlib.compress(raw, 4)


def unpack(raw):
    d = zlib.decompressobj()
    data = d.decompress(raw, 4 * 1024**2)
    if not d.eof or d.unused_data:
        raise ValueError("Incomplete observation")
    return json.loads(data)


def read(db, ns, k):
    row = db.execute(
        "SELECT value FROM metadata WHERE namespace=? AND key=?", (ns, k)
    ).fetchone()
    return unpack(row[0]) if row else None


def put(db, ns, k, value):
    db.execute(
        "INSERT INTO metadata(namespace,key,value) VALUES (?,?,?) ON CONFLICT(namespace,key) DO UPDATE SET value=excluded.value,updated_at=CURRENT_TIMESTAMP",
        (ns, k, pack(value)),
    )


def restore_lineups(data, store=None, *, week=None):
    from services.weekly_lineups import binding, digest

    league = data["league"]
    ns = scope(league["league_id"], league["season"])
    archive = data.get("season_matchups") or {}
    if not archive:
        return
    with (store or storage()).connection() as db:
        rows = (db.execute("SELECT key,value FROM metadata WHERE namespace=? AND key=?", (ns, f"week-{week}"))
                if week is not None else db.execute(
                    "SELECT key,value FROM metadata WHERE namespace=? AND key LIKE 'week-%' LIMIT 18", (ns,)))
        for key, raw in rows:
            w = key[5:]
            if not w.isdecimal() or not 1 <= int(w) <= 18:
                continue
            record = unpack(raw)
            context = record.get("context")
            if not context or context != binding(data, int(w)):
                continue
            # A partial restore can contain just one franchise for this week.
            # Fill missing franchises only. Never concatenate roster histories.
            current = (archive.get("lineup_evidence") or {}).get(w)
            if current is not None and current.get("context") != context:
                continue
            records = dict((current or {}).get("records", {}))
            for rid, history in record.get("records", {}).items():
                if rid in records or len(records) >= 32:
                    continue
                if (isinstance(history, list) and 1 <= len(history) <= 3 and
                        all(isinstance(pair, list) and len(pair) == 2 and isinstance(pair[1], dict)
                            and digest(context, rid, pair[1]) == pair[0] for pair in history)):
                    records[rid] = history
            if records:
                archive.setdefault("lineup_evidence", {})[w] = dict(context=context, records=records)


def save_lineups(data, at, store=None):
    """Persist whole week observations. Original hashes include the roster and rules."""
    from services.weekly_lineups import binding, digest

    league = data["league"]
    ns = scope(league["league_id"], league["season"])
    items = (data.get("season_matchups") or {}).get("lineup_evidence") or {}
    if not items:
        return
    with (store or storage()).connection() as db:
        db.execute("BEGIN IMMEDIATE")
        last = read(db, ns, "receipt-generation")
        if last and instant(last) >= instant(at):
            return
        for week in range(1, 19):
            row = items.get(str(week))
            if (
                not row
                or not row.get("context")
                or row["context"] != binding(data, week)
            ):
                continue
            key = f"week-{week}"
            old = read(db, ns, key)
            if old == row or old and old["context"] != row["context"]:
                continue
            records = dict((old or {}).get("records", {}))
            for rid, hist in row["records"].items():
                if (
                    not hist
                    or len(hist) > 3
                    or any(
                        code != digest(row["context"], rid, record)
                        for code, record in hist
                    )
                ):
                    continue
                prior = records.get(rid)
                if prior and (
                    hist[0] != prior[0]
                    or instant(hist[-1][1]["observed"])
                    <= instant(prior[-1][1]["observed"])
                ):
                    continue
                records[rid] = hist
            if records and len(records) <= 32:
                put(db, ns, key, dict(context=row["context"], records=records))
        put(db, ns, "receipt-generation", at)


def header(s):
    return dict(
        s,
        teams={
            rid: {k: v for k, v in t.items() if k != "assets"}
            for rid, t in s["teams"].items()
        },
    )


def record(s, store=None):
    """Atomic append. A duplicate still advances the write watermark against late workers."""
    ns = scope(s["league"], s["season"])
    stamp = signature_of_prices(s)
    with (store or storage()).connection() as db:
        db.execute("BEGIN IMMEDIATE")
        last = read(db, ns, "head")
        if last and instant(last["at"]) >= instant(s["at"]):
            return False
        put(db, ns, "head", dict(at=s["at"], digest=stamp))
        if last and last["digest"] == stamp:
            return False
        keys = read(db, ns, "index") or []
        at = s["at"]
        put(db, ns, "assets-" + at, s)
        put(db, ns, "summary-" + at, header(s))
        keys.append(at)
        if len(keys) > LIMIT:
            # Keep the first observation, recent detail, and thin dense older dates.
            dates = [instant(k) for k in keys]
            idx = min(
                range(1, len(keys) - 16), key=lambda i: dates[i + 1] - dates[i - 1]
            )
            removed = keys.pop(idx)
            db.executemany(
                "DELETE FROM metadata WHERE namespace=? AND key=?",
                [(ns, p + removed) for p in ("assets-", "summary-")],
            )
        put(db, ns, "index", keys)
    return True


def history(lid, year, store=None, limit=LIMIT):
    ns = scope(lid, year)
    with (store or storage()).connection() as db:
        db.execute("BEGIN")
        keys = read(db, ns, "index") or []
        return [read(db, ns, "summary-" + date) for date in keys[-limit:]]


def detail(head, store=None):
    if not head:
        return None
    if "assets" in next(iter(head["teams"].values())):
        return head
    with (store or storage()).connection() as db:
        return read(db, scope(head["league"], head["season"]), "assets-" + head["at"])


def prepare(data, at, store=None):
    s = snapshot(data, at)
    if record(s, store):
        data["value_observed_at"] = s["at"]
    else:
        latest = history(s["league"], s["season"], store, limit=1)
        if latest and instant(latest[0]["at"]) <= instant(s["at"]):
            data["value_observed_at"] = latest[0]["at"]


def current(data, store=None):
    league = data["league"]
    rows = history(league["league_id"], league["season"], store)
    when = data.get("value_observed_at")
    if when:
        rows = [r for r in rows if r["at"] <= when]
    latest = rows[-1] if rows else None
    if (
        latest
        and latest.get("clock_revision") == 2
        and latest["at"] == when
        and latest["generation"] == (data.get("market_data") or {}).get("generation")
    ):
        obj = detail(latest, store)
        if obj:
            return rows[:-1] + [obj]
    # Upgraded caches without the new generation have a read-only current view.
    # No historical point is persisted by opening a page.
    live = snapshot(data, datetime.now(timezone.utc).isoformat())
    if latest:
        prior = detail(latest, store)
        if prior and signature_of_prices(prior) == signature_of_prices(live):
            return rows[:-1] + [prior]
    live["preview"] = True
    return [r for r in rows if r["at"] < live["at"]] + [live]


def prior_seasons(data, first, store=None):
    """Require an unbroken verified Sleeper chain and unique, matching owner/seat pairs."""
    if not first.get("previous") or first["previous"] == "0":
        return []
    from services.season_review import archives

    previous = first["previous"]
    owners = {k: t["owner"] for k, t in first["teams"].items()}
    if not all(owners.values()) or len(set(owners.values())) != len(owners):
        return []
    result = []
    for year in archives(data)[:9]:
        rows = history(previous, year, store)
        if not rows or owners != {k: t["owner"] for k, t in rows[-1]["teams"].items()}:
            break
        # Keep only a sparse cross-season reference on ordinary chart reads.
        sparse = rows[:: max(1, len(rows) // 6)]
        if sparse[-1] != rows[-1]:
            sparse.append(rows[-1])
        result = sparse + result
        previous = rows[0]["previous"]
        if previous in ("", "0"):
            break
    return result


def home_change(data, rid):
    league = data.get("league") or {}
    if not data.get("value_observed_at"):
        return None
    rows = history(league["league_id"], league["season"], limit=2)
    if (
        len(rows) == 2
        and rows[-1]["at"] == data["value_observed_at"]
        and comparable(*rows, rid)
    ):
        return measure(rows[-1], rid) - measure(rows[0], rid)
