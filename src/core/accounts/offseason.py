"""Bounded, private offseason choices. Team evidence is resolved at read time."""

import json
from contextlib import closing

from .store import _now
from .trade_shortlist import _scope

MAX_CHOICES = 180
ASSET_CHOICES = {"protect", "open", "review"}
TASK_CHOICES = {"working", "done", "deferred", "dismissed"}


class StalePlan(ValueError):
    """A different browser or league publication changed the available choices."""


def _read(db, scope):
    row = db.execute(
        """SELECT revision,choices FROM account_offseason_choices
           WHERE account_id=? AND league_id=? AND roster_id=? AND season=?""", scope,
    ).fetchone()
    return (row["revision"], json.loads(row["choices"])) if row else (0, {})


def read(store, account, year):
    with closing(store.connect()) as db:
        db.execute("BEGIN")
        return _read(db, (*_scope(db, account), year))


def change(store, account, year, revision, key, state, *, condition=""):
    states = TASK_CHOICES if key.startswith("task:") else ASSET_CHOICES
    if state not in states | {"restore"} or not 1 <= len(key) <= 64 or len(condition) > 32:
        raise ValueError("Choose a planning action from the list.")
    with store.transaction() as db:
        scope = (*_scope(db, account), year)
        if not db.execute(
            """SELECT 1 FROM account_sessions WHERE session_id=? AND account_id=?
               AND revoked_at IS NULL AND expires_at>?""",
            (account.session_id, account.account_id, _now()),
        ).fetchone():
            raise PermissionError
        current, choices = _read(db, scope)
        if current != revision:
            raise StalePlan("This plan changed in another tab. Reopen it before updating.")
        if state == "restore":
            choices.pop(key, None)
        else:
            choices[key] = {"state": state, "condition": condition}
        if len(choices) > MAX_CHOICES:
            raise ValueError("Restore an older planning choice before adding another.")
        db.execute(
            """INSERT INTO account_offseason_choices VALUES (?,?,?,?,?,?)
               ON CONFLICT(account_id,league_id,roster_id,season)
               DO UPDATE SET revision=excluded.revision, choices=excluded.choices""",
            (*scope, current + 1, json.dumps(choices, separators=(",", ":"))),
        )
