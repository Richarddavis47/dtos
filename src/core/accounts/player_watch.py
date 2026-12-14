"""Account interest with explicit, bounded per-league review checkpoints."""

from contextlib import closing
from datetime import datetime, timezone
import json
import re
from src.core.accounts.trade_shortlist import _scope
from services.franchise_value import instant
from services.player_opportunities import METHOD

INTENT = ("Monitor", "Acquire", "Consider selling", "Rookie target")
CAP = 80


def read(store, account):
    with closing(store.connect()) as db:
        db.execute("BEGIN")
        aid, _, _ = _scope(db, account)
        rows = db.execute(
            "SELECT player_id, document_json FROM account_player_watch WHERE account_id=? ORDER BY player_id LIMIT ?",
            (aid, CAP),
        )
        return {pid: json.loads(blob) for pid, blob in rows}


def mark(row, context):
    owner = row["ownership"]
    p = row["production"]
    return dict(
        league=context["league"],
        rid=context["rid"],
        owner=(owner.get("owner") or {}).get("roster_id"),
        state=owner["state"],
        name=owner["label"][:100],
        team=row.get("team"),
        date=row["date"],
        observed=row.get("observation", row["date"]),
        price=row["price"],
        source=row["source"],
        basis=row["basis"],
        recent=p.get("recent"),
        week=p.get("week"),
        action=row["action"],
        goal=context["goal"],
        signal=row["signal"],
        season=context["season"],
        scoring=context["scoring"],
        method=METHOD,
        shift=row["shift"],
        position=row.get("position"),
        fit=row["fit"],
        scores=p.get("values"),
        weeks=p.get("weeks"),
        metrics=p.get("usage", {}).get("metrics"),
        peer=row.get("peer"),
        status=row.get("availability"),
    )


def change(store, account, pid, op, intent, row, context):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", pid) or op not in (
        "add",
        "remove",
        "review",
    ):
        raise ValueError
    now = datetime.now(timezone.utc).isoformat()
    with store.transaction() as db:
        aid, lid, rid = _scope(db, account)
        if (lid, rid) != (context["league"], context["rid"]):
            raise PermissionError
        key = (aid, pid)
        if op == "remove":
            db.execute(
                "DELETE FROM account_player_watch WHERE account_id=? AND player_id=?",
                key,
            )
            return
        saved = db.execute(
            "SELECT document_json FROM account_player_watch WHERE account_id=? AND player_id=?",
            key,
        ).fetchone()
        if not row or pid != row["pid"]:
            raise ValueError
        item = mark(row, context)
        if op == "add":
            if saved:
                return
            if intent not in INTENT:
                raise ValueError
            if (
                db.execute(
                    "SELECT COUNT(*) FROM account_player_watch WHERE account_id=?",
                    (aid,),
                ).fetchone()[0]
                >= CAP
            ):
                raise OverflowError
            doc = dict(
                added=now,
                intent=intent,
                original=item,
                first=item if item["price"] is not None else None,
                checks={},
            )
        else:
            if not saved:
                raise ValueError
            doc = json.loads(saved[0])
            if not doc.get("first") and item["price"] is not None:
                doc["first"] = item
        doc["checks"][lid] = dict(at=now, entry=item)
        if len(doc["checks"]) > 8:
            del doc["checks"][min(doc["checks"], key=lambda k: doc["checks"][k]["at"])]
        raw = json.dumps(doc, separators=(",", ":"), allow_nan=False)
        if len(raw) > 24576:
            raise ValueError
        db.execute(
            "INSERT INTO account_player_watch VALUES(?,?,?) ON CONFLICT(account_id,player_id) DO UPDATE SET document_json=excluded.document_json",
            (*key, raw),
        )


def price_change(old, new):
    if (
        old["price"] is None
        or new["price"] is None
        or not new["basis"]
        or old["basis"] != new["basis"]
    ):
        return None
    before, after = (
        instant(old.get("observed", old["date"])),
        instant(new.get("observed", new["date"])),
    )
    if before and after and before < after:
        return new["price"] - old["price"]
    return None


def changes(doc, row, ctx):
    check = doc["checks"].get(ctx["league"])
    if not check:
        return []
    old = check["entry"]
    new = mark(row, ctx)
    result = []
    if old["price"] is not None and new["price"] is None:
        result.append("Current price missing. No value loss established.")
    if old["price"] is None and new["price"] is not None:
        result.append("A quote is available. No gain established from the gap.")
    move = price_change(old, new)
    if move:
        result.append(f"Market {move:+g} since review")
    if (
        new["state"] != "UNKNOWN"
        and old["state"] != "UNKNOWN"
        and old["owner"] != new["owner"]
    ):
        result.append(f"Ownership changed from {old['name']} to {new['name']}.")
    if old["team"] and new["team"] and old["team"] != new["team"]:
        result.append(f"NFL team changed from {old['team']} to {new['team']}.")
    if all(
        old.get(k) == new[k] for k in ("rid", "scoring", "season", "position", "method")
    ):
        if (
            old["week"]
            and new["week"]
            and old["week"] < new["week"]
            and old["recent"] is not None
            and new["recent"] is not None
            and new["recent"] != old["recent"]
        ):
            result.append(
                f"Three-game median {old['recent']:g} → {new['recent']:g} points."
            )
        if old["action"] != new["action"] and old["goal"] == new["goal"]:
            result.append(f"Review changed from {old['action']} to {new['action']}.")
    return result
