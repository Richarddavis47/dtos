"""Transactional SQLite account storage with no provider or market payloads."""
from __future__ import annotations

import hashlib
import hmac
import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from .models import AccountContext, LeagueMembership

ACCOUNT_SCHEMA_VERSION = 6


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _token_digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS account_schema_migrations(
  version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS accounts(
  account_id TEXT PRIMARY KEY, username TEXT NOT NULL COLLATE NOCASE UNIQUE,
  display_name TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  active_league_id TEXT
);
CREATE TABLE IF NOT EXISTS account_credentials(
  account_id TEXT PRIMARY KEY REFERENCES accounts(account_id) ON DELETE CASCADE,
  password_hash TEXT NOT NULL, recovery_hashes TEXT NOT NULL DEFAULT '[]',
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sleeper_identities(
  account_id TEXT PRIMARY KEY REFERENCES accounts(account_id) ON DELETE CASCADE,
  sleeper_user_id TEXT NOT NULL UNIQUE, sleeper_username TEXT,
  display_name TEXT, link_state TEXT NOT NULL,
  linked_at TEXT NOT NULL, last_resolved_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS account_league_memberships(
  account_id TEXT NOT NULL REFERENCES accounts(account_id) ON DELETE CASCADE,
  league_id TEXT NOT NULL, sleeper_user_id TEXT NOT NULL,
  roster_id INTEGER, status TEXT NOT NULL, mapping_source TEXT NOT NULL,
  league_name TEXT, franchise_name TEXT, season INTEGER,
  created_at TEXT NOT NULL, last_verified_at TEXT NOT NULL,
  PRIMARY KEY(account_id, league_id)
);
CREATE INDEX IF NOT EXISTS account_membership_league ON account_league_memberships(league_id);
CREATE TABLE IF NOT EXISTS account_league_series(
  account_id TEXT NOT NULL REFERENCES accounts(account_id) ON DELETE CASCADE,
  series_id TEXT NOT NULL, current_league_id TEXT NOT NULL,
  league_name TEXT, current_season INTEGER,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  PRIMARY KEY(account_id,series_id)
);
CREATE INDEX IF NOT EXISTS account_series_current ON account_league_series(account_id,current_league_id);
CREATE TABLE IF NOT EXISTS account_league_series_seasons(
  account_id TEXT NOT NULL REFERENCES accounts(account_id) ON DELETE CASCADE,
  series_id TEXT NOT NULL, league_id TEXT NOT NULL, season INTEGER,
  previous_league_id TEXT, roster_id INTEGER, franchise_name TEXT,
  created_at TEXT NOT NULL, last_verified_at TEXT NOT NULL,
  PRIMARY KEY(account_id,league_id)
);
CREATE INDEX IF NOT EXISTS account_series_seasons ON account_league_series_seasons(account_id,series_id,season);
CREATE TABLE IF NOT EXISTS account_sessions(
  session_digest TEXT PRIMARY KEY, session_id TEXT NOT NULL UNIQUE,
  account_id TEXT NOT NULL REFERENCES accounts(account_id) ON DELETE CASCADE,
  csrf_token TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL,
  last_seen_at TEXT NOT NULL, revoked_at TEXT
);
CREATE INDEX IF NOT EXISTS account_sessions_account ON account_sessions(account_id);
CREATE TABLE IF NOT EXISTS account_auth_audit(
  audit_id INTEGER PRIMARY KEY AUTOINCREMENT, occurred_at TEXT NOT NULL,
  account_id TEXT, event_type TEXT NOT NULL, result TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS account_personal_rankings(
  account_id TEXT NOT NULL REFERENCES accounts(account_id) ON DELETE CASCADE,
  league_id TEXT NOT NULL, roster_id INTEGER NOT NULL CHECK(roster_id>0),
  document_json TEXT NOT NULL CHECK(length(CAST(document_json AS BLOB))<=524288),
  revision INTEGER NOT NULL CHECK(revision>0),
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  PRIMARY KEY(account_id,league_id,roster_id)
);
CREATE TABLE IF NOT EXISTS account_ranking_intent(
  account_id TEXT NOT NULL, league_id TEXT NOT NULL, roster_id INTEGER NOT NULL,
  revision INTEGER NOT NULL CHECK(revision>0),
  intent_json TEXT NOT NULL CHECK(length(CAST(intent_json AS BLOB))<=524288),
  PRIMARY KEY(account_id,league_id,roster_id),
  FOREIGN KEY(account_id,league_id,roster_id)
    REFERENCES account_personal_rankings(account_id,league_id,roster_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS account_franchise_goals(
  account_id TEXT NOT NULL REFERENCES accounts(account_id) ON DELETE CASCADE,
  league_id TEXT NOT NULL, roster_id INTEGER NOT NULL CHECK(roster_id>0),
  strategy TEXT NOT NULL CHECK(strategy IN ('','WIN NOW','RETOOL','REBUILD')),
  revision INTEGER NOT NULL CHECK(revision>0), updated_at TEXT NOT NULL,
  PRIMARY KEY(account_id,league_id,roster_id)
);
CREATE TABLE IF NOT EXISTS account_scenarios(
  account_id TEXT NOT NULL REFERENCES accounts(account_id) ON DELETE CASCADE,
  league_id TEXT NOT NULL, roster_id INTEGER NOT NULL, season TEXT NOT NULL,
  sid TEXT NOT NULL, revision INTEGER NOT NULL, name TEXT NOT NULL, updated TEXT NOT NULL,
  document TEXT NOT NULL CHECK(length(CAST(document AS BLOB))<=98304), previous TEXT,
  PRIMARY KEY(account_id,league_id,roster_id,season,sid)
);
CREATE TABLE IF NOT EXISTS account_player_watch(
  account_id TEXT NOT NULL REFERENCES accounts(account_id) ON DELETE CASCADE,
  player_id TEXT NOT NULL, document_json TEXT NOT NULL CHECK(length(CAST(document_json AS BLOB))<=24576),
  PRIMARY KEY(account_id,player_id)
);
CREATE TABLE IF NOT EXISTS account_trade_shortlist(
  account_id TEXT NOT NULL, league_id TEXT NOT NULL,
  roster_id INTEGER NOT NULL CHECK(roster_id>0),
  offer_id TEXT NOT NULL, evaluation_id TEXT NOT NULL, evaluated_at TEXT NOT NULL,
  document_json TEXT NOT NULL CHECK(length(CAST(document_json AS BLOB))<=65536),
  PRIMARY KEY(account_id,league_id,roster_id,offer_id),
  UNIQUE(account_id,league_id,roster_id,evaluation_id),
  FOREIGN KEY(account_id,league_id) REFERENCES account_league_memberships(account_id,league_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS account_offseason_choices(
  account_id TEXT NOT NULL, league_id TEXT NOT NULL,
  roster_id INTEGER NOT NULL CHECK(roster_id>0), season INTEGER NOT NULL,
  revision INTEGER NOT NULL CHECK(revision>0),
  choices TEXT NOT NULL CHECK(length(CAST(choices AS BLOB))<=16384),
  PRIMARY KEY(account_id,league_id,roster_id,season),
  FOREIGN KEY(account_id,league_id) REFERENCES account_league_memberships(account_id,league_id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS account_home_reviews(
  account_id TEXT NOT NULL, league_id TEXT NOT NULL,
  roster_id INTEGER NOT NULL CHECK(roster_id>0),
  franchise_scope TEXT NOT NULL, revision TEXT NOT NULL,
  reviewed_at TEXT NOT NULL,
  evidence TEXT NOT NULL CHECK(length(CAST(evidence AS BLOB))<=32768),
  PRIMARY KEY(account_id,league_id,roster_id),
  FOREIGN KEY(account_id,league_id) REFERENCES account_league_memberships(account_id,league_id) ON DELETE CASCADE
);
"""


class AccountStore:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.migrate()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        return connection

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        connection = self.connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def migrate(self) -> None:
        with self.transaction() as connection:
            connection.executescript(SCHEMA)
            for version in range(1, ACCOUNT_SCHEMA_VERSION + 1):
                connection.execute(
                    "INSERT OR IGNORE INTO account_schema_migrations(version,applied_at) VALUES(?,?)",
                    (version, _now()),
                )

    def account_by_username(self, username: str) -> sqlite3.Row | None:
        with closing(self.connect()) as connection:
            return connection.execute(
                "SELECT a.*,c.password_hash,c.recovery_hashes FROM accounts a JOIN account_credentials c USING(account_id) WHERE a.username=? AND a.status='active'",
                (username.strip(),),
            ).fetchone()

    def recent_auth_failures(self, event_type: str, client_digest: str, *, minutes: int = 15) -> int:
        cutoff = (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()
        with closing(self.connect()) as connection:
            return int(connection.execute(
                "SELECT count(*) FROM account_auth_audit WHERE event_type=? AND result='failure' AND detail=? AND occurred_at>=?",
                (event_type, json.dumps({"client": client_digest}, separators=(",", ":")), cutoff),
            ).fetchone()[0])

    def record_auth_result(self, account_id: str | None, event_type: str, result: str, client_digest: str) -> None:
        detail = json.dumps({"client": client_digest}, separators=(",", ":"))
        with self.transaction() as connection:
            cutoff = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat()
            connection.execute("DELETE FROM account_auth_audit WHERE occurred_at<?", (cutoff,))
            connection.execute(
                "INSERT INTO account_auth_audit(occurred_at,account_id,event_type,result,detail) VALUES(?,?,?,?,?)",
                (_now(), account_id, event_type, result, detail),
            )

    def create_account(self, account_id: str, username: str, display_name: str, password_hash: str, recovery_hashes: list[str]) -> None:
        timestamp = _now()
        with self.transaction() as connection:
            connection.execute(
                "INSERT INTO accounts(account_id,username,display_name,created_at,updated_at) VALUES(?,?,?,?,?)",
                (account_id, username.strip(), display_name.strip(), timestamp, timestamp),
            )
            connection.execute(
                "INSERT INTO account_credentials(account_id,password_hash,recovery_hashes,updated_at) VALUES(?,?,?,?)",
                (account_id, password_hash, json.dumps(recovery_hashes), timestamp),
            )

    def create_session(self, *, account_id: str, token: str, session_id: str, csrf_token: str, ttl_hours: int) -> None:
        timestamp = datetime.now(timezone.utc)
        with self.transaction() as connection:
            connection.execute(
                "DELETE FROM account_sessions WHERE expires_at<=? OR (revoked_at IS NOT NULL AND revoked_at<=?)",
                (timestamp.isoformat(), (timestamp - timedelta(days=30)).isoformat()),
            )
            connection.execute(
                "INSERT INTO account_sessions(session_digest,session_id,account_id,csrf_token,created_at,expires_at,last_seen_at) VALUES(?,?,?,?,?,?,?)",
                (_token_digest(token), session_id, account_id, csrf_token, timestamp.isoformat(), (timestamp + timedelta(hours=ttl_hours)).isoformat(), timestamp.isoformat()),
            )

    def revoke_session(self, token: str) -> None:
        with self.transaction() as connection:
            connection.execute(
                "UPDATE account_sessions SET revoked_at=? WHERE session_digest=? AND revoked_at IS NULL",
                (_now(), _token_digest(token)),
            )

    def recover_account(self, username: str, recovery_digest: str, password_hash: str, replacement_hashes: list[str]) -> str | None:
        """Consume one recovery code, rotate credentials, and revoke every session atomically."""
        timestamp = _now()
        with self.transaction() as connection:
            row = connection.execute(
                """SELECT a.account_id,c.recovery_hashes FROM accounts a
                JOIN account_credentials c USING(account_id)
                WHERE a.username=? AND a.status='active'""",
                (username.strip(),),
            ).fetchone()
            if row is None:
                return None
            stored = json.loads(row["recovery_hashes"] or "[]")
            matched = next((value for value in stored if hmac.compare_digest(value, recovery_digest)), None)
            if matched is None:
                return None
            account_id = str(row["account_id"])
            connection.execute(
                "UPDATE account_credentials SET password_hash=?,recovery_hashes=?,updated_at=? WHERE account_id=?",
                (password_hash, json.dumps(replacement_hashes), timestamp, account_id),
            )
            connection.execute(
                "UPDATE account_sessions SET revoked_at=? WHERE account_id=? AND revoked_at IS NULL",
                (timestamp, account_id),
            )
            connection.execute(
                "INSERT INTO account_auth_audit(occurred_at,account_id,event_type,result) VALUES(?,?,?,?)",
                (timestamp, account_id, "credential_recovery", "success"),
            )
            return account_id

    def context_for_session(self, token: str) -> AccountContext | None:
        now = _now()
        with closing(self.connect()) as connection:
            row = connection.execute(
                """SELECT s.session_id,s.csrf_token,a.account_id,a.username,a.display_name,a.active_league_id,
                i.sleeper_user_id,i.sleeper_username,i.link_state
                FROM account_sessions s JOIN accounts a USING(account_id)
                LEFT JOIN sleeper_identities i USING(account_id)
                WHERE s.session_digest=? AND s.revoked_at IS NULL AND s.expires_at>? AND a.status='active'""",
                (_token_digest(token), now),
            ).fetchone()
            if row is None:
                return None
            membership_row = None
            if row["active_league_id"]:
                membership_row = connection.execute(
                    "SELECT m.*,g.strategy AS franchise_goal,g.revision AS goal_revision "
                    "FROM account_league_memberships m LEFT JOIN account_franchise_goals g "
                    "ON g.account_id=m.account_id AND g.league_id=m.league_id AND g.roster_id=m.roster_id "
                    "WHERE m.account_id=? AND m.league_id=? AND m.status='active'",
                    (row["account_id"], row["active_league_id"]),
                ).fetchone()
            membership = LeagueMembership(**{
                key: membership_row[key] for key in (
                    "account_id", "league_id", "sleeper_user_id", "roster_id",
                    "status", "mapping_source", "league_name", "franchise_name", "season",
                )
            }) if membership_row else None
            return AccountContext(
                account_id=row["account_id"], username=row["username"], display_name=row["display_name"],
                sleeper_user_id=row["sleeper_user_id"], sleeper_username=row["sleeper_username"],
                sleeper_link_state=row["link_state"], active_league_id=row["active_league_id"] if membership else None,
                membership=membership, csrf_token=row["csrf_token"], session_id=row["session_id"],
                franchise_goal=membership_row['franchise_goal'] if membership_row else None,
                franchise_goal_revision=int(membership_row['goal_revision'] or 0) if membership_row else 0,
            )

    def verify_csrf(self, token: str, submitted: str) -> bool:
        with closing(self.connect()) as connection:
            row = connection.execute(
                "SELECT csrf_token FROM account_sessions WHERE session_digest=? AND revoked_at IS NULL AND expires_at>?",
                (_token_digest(token), _now()),
            ).fetchone()
        return bool(row and hmac.compare_digest(row["csrf_token"], submitted))

    def link_sleeper(self, account_id: str, *, sleeper_user_id: str, username: str | None, display_name: str | None) -> None:
        timestamp = _now()
        with self.transaction() as connection:
            connection.execute(
                """INSERT INTO sleeper_identities(account_id,sleeper_user_id,sleeper_username,display_name,link_state,linked_at,last_resolved_at)
                VALUES(?,?,?,?,?,?,?) ON CONFLICT(account_id) DO UPDATE SET sleeper_user_id=excluded.sleeper_user_id,
                sleeper_username=excluded.sleeper_username,display_name=excluded.display_name,link_state='resolved',last_resolved_at=excluded.last_resolved_at""",
                (account_id, sleeper_user_id, username, display_name, "resolved", timestamp, timestamp),
            )

    def upsert_membership(self, account_id: str, league: dict[str, Any], sleeper_user_id: str, roster_id: int | None, franchise_name: str | None, status: str) -> None:
        with self.transaction() as connection:
            self._write_membership(connection, account_id, league, sleeper_user_id, roster_id, franchise_name, status, _now())

    @staticmethod
    def _write_membership(connection, account_id, league, sleeper_user_id, roster_id, franchise_name, status, timestamp):
        league_id = str(league.get("league_id") or "")
        connection.execute(
            """INSERT INTO account_league_memberships(account_id,league_id,sleeper_user_id,roster_id,status,mapping_source,league_name,franchise_name,season,created_at,last_verified_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(account_id,league_id) DO UPDATE SET sleeper_user_id=excluded.sleeper_user_id,
            roster_id=excluded.roster_id,status=excluded.status,mapping_source=excluded.mapping_source,league_name=excluded.league_name,
            franchise_name=CASE WHEN account_league_memberships.sleeper_user_id=excluded.sleeper_user_id
                AND account_league_memberships.roster_id=excluded.roster_id AND account_league_memberships.season=excluded.season
                AND excluded.status='active' THEN coalesce(excluded.franchise_name,account_league_memberships.franchise_name)
                ELSE excluded.franchise_name END,season=excluded.season,last_verified_at=excluded.last_verified_at""",
            (account_id, league_id, sleeper_user_id, roster_id, status, "sleeper_roster_association", league.get("name"), franchise_name, int(league.get("season") or 0) or None, timestamp, timestamp),
        )

    def remember_franchise_names(self, data: dict[str, Any], observed_at: str) -> None:
        """Retain only the confirmed name for matching existing memberships."""
        league = data.get("league") or {}
        league_id, year = str(league.get("league_id") or ""), str(league.get("season") or "")
        if not league_id or len(year) != 4 or not year.isascii() or not year.isdecimal():
            return
        from src.core.history_context.timestamps import canonical_utc_timestamp

        stamp = canonical_utc_timestamp(observed_at)
        if stamp is None:
            return
        teams = {}
        for row in data.get("teams") or ():
            rid = row.get("roster_id")
            if type(rid) is int and rid > 0:
                teams[rid] = None if rid in teams else row
        stamp = stamp.replace("Z", "+00:00")
        updates = []
        ownership = {}
        for rid, row in teams.items():
            if row is None:
                return  # Ambiguous roster association in this publication.
            owners = {str(owner) for owner in (row.get("owner_id"), *(row.get("co_owners") or ())) if owner}
            for owner in owners:
                ownership.setdefault(owner, set()).add(rid)
        for owner, owned in ownership.items():
            if len(owned) != 1:
                continue
            rid = next(iter(owned))
            name = teams[rid].get("verified_franchise_name")
            if not isinstance(name, str) or not name.strip():
                continue
            updates.append((name.strip(), stamp, league_id, int(year), rid, owner, stamp, name.strip(), stamp))
        if updates:
            with self.transaction() as connection:
                connection.executemany("""
                    UPDATE account_league_memberships SET franchise_name=?,last_verified_at=max(last_verified_at,?)
                    WHERE league_id=? AND season=? AND roster_id=? AND sleeper_user_id=? AND status='active'
                    AND (franchise_name IS NULL OR last_verified_at<=?)
                    AND (franchise_name IS NOT ? OR last_verified_at<?)
                """, updates)

    def upsert_series(self, account_id: str, *, series_id: str, current_league: dict[str, Any],
                      seasons: tuple[dict[str, Any], ...], roster_id: int | None,
                      franchise_name: str | None) -> None:
        """Persist a series and its season identities without loading runtimes."""
        with self.transaction() as connection:
            self._write_series(connection, account_id, series_id, current_league, seasons, roster_id, franchise_name, _now())

    @staticmethod
    def _write_series(connection, account_id, series_id, current_league, seasons, roster_id, franchise_name, timestamp):
        current_id = str(current_league.get("league_id") or "")
        current_season = int(current_league.get("season") or 0) or None
        connection.execute(
            """INSERT INTO account_league_series(account_id,series_id,current_league_id,league_name,current_season,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?) ON CONFLICT(account_id,series_id) DO UPDATE SET
            current_league_id=excluded.current_league_id,league_name=excluded.league_name,
            current_season=excluded.current_season,updated_at=excluded.updated_at""",
            (account_id, series_id, current_id, current_league.get("name"), current_season, timestamp, timestamp),
        )
        for row in seasons:
            league_id = str(row.get("league_id") or "")
            if not league_id:
                continue
            season = int(row.get("season") or 0) or None
            is_current = league_id == current_id
            connection.execute(
                """INSERT INTO account_league_series_seasons(account_id,series_id,league_id,season,previous_league_id,roster_id,franchise_name,created_at,last_verified_at)
                VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(account_id,league_id) DO UPDATE SET
                series_id=excluded.series_id,season=excluded.season,previous_league_id=excluded.previous_league_id,
                roster_id=CASE WHEN excluded.roster_id IS NOT NULL THEN excluded.roster_id ELSE account_league_series_seasons.roster_id END,
                franchise_name=CASE WHEN excluded.franchise_name IS NOT NULL THEN excluded.franchise_name ELSE account_league_series_seasons.franchise_name END,
                last_verified_at=excluded.last_verified_at""",
                (account_id, series_id, league_id, season, row.get("previous_league_id"), roster_id if is_current else None, franchise_name if is_current else None, timestamp, timestamp),
            )

    def commit_import(self, account_id: str, *, session_token: str, expected_account_revision: str,
                      sleeper_user_id: str, league: dict[str, Any], series_id: str,
                      seasons: tuple[dict[str, Any], ...], roster_id: int,
                      franchise_name: str | None) -> bool:
        """Commit prepared intent once, after rechecking authority and revision.

        No provider calls or runtime preparation occur under this write lock.
        Rejection precedes every mutation; later SQL failures roll back all rows.
        """
        league_id = str(league.get('league_id') or '')
        if not league_id or not series_id or roster_id is None:
            return False
        with self.transaction() as connection:
            timestamp = _now()
            authorized = connection.execute(
                """SELECT a.updated_at FROM accounts a JOIN account_sessions s USING(account_id)
                JOIN sleeper_identities i USING(account_id)
                WHERE a.account_id=? AND a.status='active' AND a.updated_at=?
                AND s.session_digest=? AND s.revoked_at IS NULL AND s.expires_at>?
                AND i.sleeper_user_id=?""",
                (account_id, expected_account_revision, _token_digest(session_token), timestamp, sleeper_user_id),
            ).fetchone()
            if authorized is None:
                return False
            self._write_membership(connection, account_id, league, sleeper_user_id, roster_id, franchise_name, 'active', timestamp)
            self._write_series(connection, account_id, series_id, league, seasons, roster_id, franchise_name, timestamp)
            connection.execute('UPDATE accounts SET active_league_id=?,updated_at=? WHERE account_id=?',
                               (league_id, timestamp, account_id))
        return True

    def series(self, account_id: str) -> list[dict[str, Any]]:
        with closing(self.connect()) as connection:
            rows = connection.execute(
                """SELECT s.*,m.roster_id,m.franchise_name,m.status,
                (SELECT count(*) FROM account_league_series_seasons x WHERE x.account_id=s.account_id AND x.series_id=s.series_id) AS season_count
                FROM account_league_series s LEFT JOIN account_league_memberships m
                ON m.account_id=s.account_id AND m.league_id=s.current_league_id
                WHERE s.account_id=? ORDER BY s.current_season DESC,s.league_name,s.series_id""",
                (account_id,),
            ).fetchall()
            represented = {
                str(row["league_id"])
                for row in connection.execute(
                    "SELECT league_id FROM account_league_series_seasons WHERE account_id=?",
                    (account_id,),
                ).fetchall()
            }
            fallbacks = connection.execute(
                "SELECT * FROM account_league_memberships WHERE account_id=? AND status='active' ORDER BY season DESC,league_name,league_id",
                (account_id,),
            ).fetchall()
        result = [dict(row) for row in rows]
        result.extend({
            "account_id": row["account_id"], "series_id": row["league_id"],
            "current_league_id": row["league_id"], "league_name": row["league_name"],
            "current_season": row["season"], "roster_id": row["roster_id"],
            "franchise_name": row["franchise_name"], "status": row["status"],
            "season_count": 1,
        } for row in fallbacks if str(row["league_id"]) not in represented)
        return sorted(result, key=lambda row: (-(int(row.get("current_season") or 0)), str(row.get("league_name") or ""), str(row["series_id"])))

    def series_seasons(self, account_id: str, series_id: str) -> list[dict[str, Any]]:
        with closing(self.connect()) as connection:
            rows = connection.execute(
                "SELECT * FROM account_league_series_seasons WHERE account_id=? AND series_id=? ORDER BY season DESC,league_id",
                (account_id, series_id),
            ).fetchall()
        return [dict(row) for row in rows]

    def memberships(self, account_id: str) -> list[LeagueMembership]:
        with closing(self.connect()) as connection:
            rows = connection.execute(
                "SELECT * FROM account_league_memberships WHERE account_id=? ORDER BY season DESC,league_name,league_id",
                (account_id,),
            ).fetchall()
        return [LeagueMembership(**{key: row[key] for key in LeagueMembership.__dataclass_fields__}) for row in rows]

    def activate(self, account_id: str, league_id: str, *, expected_account_revision: str | None = None) -> LeagueMembership | None:
        with self.transaction() as connection:
            if expected_account_revision is not None:
                account = connection.execute("SELECT updated_at FROM accounts WHERE account_id=?", (account_id,)).fetchone()
                if account is None or account["updated_at"] != expected_account_revision:
                    return None
            historical = connection.execute(
                """SELECT 1 FROM account_league_series_seasons x
                JOIN account_league_series s ON s.account_id=x.account_id AND s.series_id=x.series_id
                WHERE x.account_id=? AND x.league_id=? AND s.current_league_id<>x.league_id""",
                (account_id, league_id),
            ).fetchone()
            if historical is not None:
                return None
            row = connection.execute(
                "SELECT * FROM account_league_memberships WHERE account_id=? AND league_id=? AND status='active' AND roster_id IS NOT NULL",
                (account_id, league_id),
            ).fetchone()
            if row is None:
                return None
            connection.execute("UPDATE accounts SET active_league_id=?,updated_at=? WHERE account_id=?", (league_id, _now(), account_id))
        return LeagueMembership(**{key: row[key] for key in LeagueMembership.__dataclass_fields__})

    def health(self) -> dict[str, Any]:
        with closing(self.connect()) as connection:
            counts = {
                name: connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                for name, table in (("accounts", "accounts"), ("sleeper_links", "sleeper_identities"), ("memberships", "account_league_memberships"), ("league_series", "account_league_series"), ("season_references", "account_league_series_seasons"), ("active_sessions", "account_sessions WHERE revoked_at IS NULL AND expires_at > datetime('now')"))
            }
        return {"status": "healthy", "schema_version": ACCOUNT_SCHEMA_VERSION, "counts": counts, "bytes": self.path.stat().st_size if self.path.exists() else 0}
