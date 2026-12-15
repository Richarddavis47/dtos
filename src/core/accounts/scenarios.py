"""Private planning documents. One reversible revision per scenario, no league writes."""

from contextlib import closing
import json
import secrets
from src.core.accounts.trade_shortlist import _scope

CAP = 12
LIMIT = 98304


class Conflict(ValueError):
    pass


def read(store, account, season, ids=()):
    with closing(store.connect()) as db:
        db.execute("BEGIN")
        scope = (*_scope(db, account), str(season))
        base = " FROM account_scenarios WHERE account_id=? AND league_id=? AND roster_id=? AND season=?"
        if not ids:
            return [
                dict(row)
                for row in db.execute(
                    "SELECT sid,name,revision,updated, EXISTS (SELECT 1 FROM json_each(document,'$.moves') "
                    "WHERE json_extract(value,'$.kind')='trade') AS has_trade"
                    + base
                    + " ORDER BY updated DESC,sid LIMIT ?",
                    (*scope, CAP),
                )
            ]
        if len(ids) > 3 or len(set(ids)) != len(ids):
            raise Conflict("Choose up to three different plans.")
        docs = []
        for sid in ids:
            row = db.execute(
                "SELECT revision,document,previous IS NOT NULL AS undo"
                + base
                + " AND sid=?",
                (*scope, sid),
            ).fetchone()
            if not row:
                raise PermissionError
            docs.append(
                dict(
                    json.loads(row["document"]),
                    sid=sid,
                    revision=row["revision"],
                    undo=bool(row["undo"]),
                )
            )
        return docs


def write(store, account, season, doc, *, sid="", revision=0, operation="save", stamp):
    with store.transaction() as db:
        scope = (*_scope(db, account), str(season))
        where = " WHERE account_id=? AND league_id=? AND roster_id=? AND season=? AND sid=? AND revision=?"
        key = (*scope, sid, revision)
        if sid:
            old = db.execute(
                "SELECT document,previous FROM account_scenarios" + where, key
            ).fetchone()
            if not old:
                raise Conflict(
                    "This plan changed in another tab. Open the latest copy before editing."
                )
            if operation == "delete":
                db.execute("DELETE FROM account_scenarios" + where, key)
                return ""
            if operation == "undo":
                if not old["previous"]:
                    raise Conflict("There is no earlier edit to restore.")
                doc = json.loads(old["previous"])
        if (
            doc["league"] != scope[1]
            or str(doc["rid"]) != str(scope[2])
            or str(doc["season"]) != scope[3]
        ):
            raise PermissionError
        blob = json.dumps(
            {k: v for k, v in doc.items() if k not in ("revision", "undo", "sid")},
            allow_nan=False,
            separators=(",", ":"),
        )
        if len(blob.encode()) > LIMIT:
            raise Conflict(
                "This plan is too large to save. Keep the current version and try a shorter plan."
            )
        if sid:
            db.execute(
                "UPDATE account_scenarios SET previous=document,document=?,name=?,updated=?,revision=revision+1"
                + where,
                (blob, doc["name"], stamp, *key),
            )
        else:
            if (
                db.execute(
                    "SELECT COUNT(*) FROM account_scenarios WHERE account_id=? AND league_id=? AND roster_id=? AND season=?",
                    scope,
                ).fetchone()[0]
                >= CAP
            ):
                raise Conflict(
                    "You have 12 plans for this season. Delete one before saving another."
                )
            sid = secrets.token_hex(12)
            db.execute(
                "INSERT INTO account_scenarios(account_id,league_id,roster_id,season,sid,revision,name,updated,document) VALUES(?,?,?,?,?,1,?,?,?)",
                (*scope, sid, doc["name"], stamp, blob),
            )
        return sid
