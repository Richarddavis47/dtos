"""Bounded private snapshots of completed Trade For offers."""
from contextlib import closing
from datetime import datetime, timezone
import json
from math import isfinite
from uuid import uuid4

MAX_OFFERS = 8
MAX_BYTES = 65_536
LINEUP_SUMMARY_BYTES = 12_000


def _lineup_summary(record, selected_week):
    """Keep only the versioned record from the completed evaluation."""
    if (not isinstance(record, dict) or set(record) != {'version', 'week', 'slots', 'sides'}
            or record['version'] != 1 or type(record['week']) is not int
            or record['week'] != selected_week or not 1 <= record['week'] <= 18
            or type(record['slots']) is not int or not 0 <= record['slots'] <= 32
            or not isinstance(record['sides'], dict) or set(record['sides']) != {'active', 'partner'}):
        raise ValueError
    for side in record['sides'].values():
        if not isinstance(side, dict) or set(side) != {'weeks', 'changes'}:
            raise ValueError
        if not isinstance(side['weeks'], list) or len(side['weeks']) > 18:
            raise ValueError
        changes = side['changes']
        if not isinstance(changes, dict) or set(changes) != {'entered', 'left'} or any(
                not isinstance(names, list) or len(names) > 6
                or any(not isinstance(name, str) or len(name) > 96 for name in names) for names in changes.values()):
            raise ValueError
        last = 0
        for row in side['weeks']:
            if not isinstance(row, list) or len(row) != 5:
                raise ValueError
            week, clock, state, before, after = row
            if (type(week) is not int or not last < week <= 18
                    or state not in (None, 'supported', 'provisional', 'unavailable', 'incompatible')
                    or clock is not None and (not isinstance(clock, str) or len(clock) > 40
                                               or datetime.fromisoformat(clock).tzinfo is None)):
                raise ValueError
            last = week
            for phase in (before, after):
                if not isinstance(phase, list) or len(phase) != 8:
                    raise ValueError
                starting, lineup, starters, depth, cover, covered, missing, quality = phase
                if (lineup not in ('complete', 'partial', 'unavailable')
                        or cover not in ('supported', 'partial', 'unavailable')
                        or quality not in (None, 'current', 'provisional', 'unavailable')
                        or any(v is not None and (type(v) not in (int, float) or not isfinite(v)) for v in (starting, depth))
                        or type(starters) is not int or not 0 <= starters <= record['slots']
                        or covered is not None and (type(covered) is not int or not 0 <= covered <= record['slots'])
                        or missing is not None and (type(missing) is not int or not 0 <= missing <= 128)):
                    raise ValueError
    if len(json.dumps(record, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()) > LINEUP_SUMMARY_BYTES:
        raise ValueError
    return record


def _scope(db, account):
    member = account.membership
    if not member or not member.roster_id or not account.csrf_token:
        raise PermissionError
    scope = account.account_id, member.league_id, member.roster_id
    if not db.execute(
        """SELECT 1 FROM account_league_memberships m JOIN accounts a USING(account_id)
           WHERE m.account_id=? AND m.league_id=? AND m.roster_id=? AND m.status='active'
           AND a.active_league_id=m.league_id AND a.status='active'""", scope
    ).fetchone():
        raise PermissionError
    return scope


def _snapshot(entry, scope):
    assets, proposal = entry["assets"], entry["proposal"]
    target, summary, context = entry["target"], entry["summary"], entry["context"]
    if entry["schema"] != 1 or entry["scope"]["league"] != scope[1] or entry["scope"]["roster"] != scope[2]:
        raise ValueError
    if proposal["active_roster_id"] != scope[2] or type(proposal["partner_roster_id"]) is not int or proposal["partner_roster_id"] <= 0 or proposal["partner_roster_id"] == scope[2]:
        raise ValueError
    clean_assets = {}
    for side in ("sent", "received"):
        items = assets[side]
        if not isinstance(items, list) or not 1 <= len(items) <= 32:
            raise ValueError
        if any(not isinstance(a["id"], str) or not 1 <= len(a["id"]) <= 256
               or not isinstance(a["label"], str) or not 1 <= len(a["label"]) <= 512 for a in items):
            raise ValueError
        ids = [a["id"] for a in items]
        if len(set(ids)) != len(ids) or ids != proposal["assets_" + side]:
            raise ValueError
        clean_assets[side] = [{k: a[k] for k in ("id", "label", "kind") if k in a} for a in items]
    if any(not isinstance(entry[key], dict) for key in ("baseline", "proposal", "summary", "context", "target")):
        raise ValueError
    if any(summary.get(key) is not None and not isinstance(summary[key], dict)
           for key in ("lineup", "depth", "capacity", "neutral", "personal", "windows", "personalContext")):
        raise ValueError
    if set(proposal["assets_sent"]) & set(proposal["assets_received"]):
        raise ValueError
    if not isinstance(summary["verdict"], str) or not isinstance(summary["partner"], str) or summary["mode"] not in {"neutral", "custom"}:
        raise ValueError
    if not any(target["id"] == a["id"] and target["label"] == a["label"] for a in clean_assets["received"]):
        raise ValueError
    identity = context["identity"]
    evaluation = context["evaluation"]
    evaluation_id = evaluation["provenance"]["evaluation_id"]
    if not isinstance(evaluation_id, str) or not 1 <= len(evaluation_id) <= 256 or identity["tradeForTarget"] != target["id"]:
        raise ValueError
    captured = datetime.fromisoformat(identity["captured_at"])
    if captured.tzinfo is None:
        raise ValueError
    clean = {k: entry[k] for k in ("schema", "baseline", "proposal", "summary", "id", "target", "tradeProtections")}
    if not isinstance(clean["id"], str) or len(clean["id"]) > 17_000:
        raise ValueError
    clean["assets"] = clean_assets
    if clean["tradeProtections"] is not None and (
        not isinstance(clean["tradeProtections"], dict)
        or set(clean["tradeProtections"]) != {"protectedAssets", "excludedAssets", "overrideSavedProtections"}
        or any(not isinstance(ids, list) or len(ids) > 128 or not all(isinstance(x, str) and len(x) <= 256 for x in ids)
               for ids in clean["tradeProtections"].values())
    ):
        raise ValueError
    clean["scope"] = {"league": scope[1], "roster": scope[2]}
    clean["context"] = {k: context[k] for k in ("identity", "recorded_lineup_text",
        "acquisition_comparison", "draft_capital_record", "exploration", "proposal_presentation", "stale_reason") if k in context}
    if context.get('recorded_lineup_summary') is not None:
        clean['context']['recorded_lineup_summary'] = _lineup_summary(context['recorded_lineup_summary'],
                                                                   clean['baseline'].get('week'))
        clean['context'].pop('recorded_lineup_text', None)
    clean["context"]["identity"] = {k: v for k, v in identity.items() if k not in {"binding", "personalization"}}
    # The comparison consumes recorded structured evidence. Raw HTML and
    # session-bound metadata never become part of the durable record.
    clean["context"]["evaluation"] = {k: evaluation[k] for k in ("provenance", "decision_context",
        "dimensions", "major_risks", "major_limitations", "package_adjustment") if k in evaluation}
    raw = json.dumps(clean, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    if len(raw.encode()) > MAX_BYTES:
        raise ValueError
    return evaluation_id, captured.astimezone(timezone.utc).isoformat(), raw


def save(store, account, entry):
    with store.transaction() as db:
        scope = _scope(db, account)
        evaluation, captured, raw = _snapshot(entry, scope)
        where = "account_id=? AND league_id=? AND roster_id=?"
        previous = db.execute("SELECT offer_id FROM account_trade_shortlist WHERE "
                              + where + " AND evaluation_id=?", (*scope, evaluation)).fetchone()
        if previous:
            return previous["offer_id"]
        if (db.execute("SELECT count(*) FROM account_trade_shortlist WHERE " + where, scope).fetchone()[0] >= MAX_OFFERS
                or db.execute("SELECT count(*) FROM account_trade_shortlist WHERE account_id=?", scope[:1]).fetchone()[0] >= 48):
            raise OverflowError
        identifier = uuid4().hex
        db.execute("INSERT INTO account_trade_shortlist VALUES(?,?,?,?,?,?,?)",
                   (*scope, identifier, evaluation, captured, raw))
        return identifier


def read(store, account, identifier=None):
    with closing(store.connect()) as db:
        db.execute("BEGIN")
        scope = _scope(db, account)
        sql = """SELECT offer_id,evaluated_at,document_json FROM account_trade_shortlist
                 WHERE account_id=? AND league_id=? AND roster_id=?"""
        if identifier is not None:
            sql += " AND offer_id=?"
            scope = (*scope, identifier)
        rows = db.execute(sql + " ORDER BY evaluated_at DESC,offer_id LIMIT ?", (*scope, MAX_OFFERS)).fetchall()
    return [dict(offer_id=r["offer_id"], evaluated_at=r["evaluated_at"],
                 snapshot=json.loads(r["document_json"])) for r in rows]


def remove(store, account, identifier):
    with store.transaction() as db:
        scope = _scope(db, account)
        return db.execute("""DELETE FROM account_trade_shortlist
            WHERE account_id=? AND league_id=? AND roster_id=? AND offer_id=?""", (*scope, identifier)).rowcount == 1
