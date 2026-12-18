"""One private, bounded Home review checkpoint per controlled franchise."""

from contextlib import closing
from datetime import datetime, timezone
import json
from uuid import uuid4


MAX_REVIEWS = 64
MAX_BYTES = 32_768


class ReviewConflict(ValueError):
    """An old form or a changed account scope cannot mark changes reviewed."""


def _key(account):
    member = account.membership
    return account.account_id, member.league_id, member.roster_id


def read(store, account, franchise_scope):
    with closing(store.connect()) as db:
        row = db.execute(
            """SELECT franchise_scope, revision, reviewed_at, evidence FROM account_home_reviews
               WHERE account_id=? AND league_id=? AND roster_id=?""",
            _key(account),
        ).fetchone()
    if row is None:
        return '', None
    if row['franchise_scope'] != franchise_scope:
        return row['revision'], None
    return row['revision'], dict(reviewed_at=row['reviewed_at'], evidence=json.loads(row['evidence']))


def save(store, account, franchise_scope, expected_revision, evidence, *, now=None):
    document = json.dumps(evidence, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    if len(document.encode()) > MAX_BYTES:
        raise ReviewConflict('There is too much evidence to save this review. Your earlier review is still available.')
    now = (now or datetime.now(timezone.utc)).isoformat()
    key = _key(account)
    with store.transaction() as db:
        live = db.execute(
            """SELECT 1 FROM accounts a JOIN account_sessions s USING(account_id)
               JOIN account_league_memberships m USING(account_id)
               WHERE a.account_id=? AND a.active_league_id=? AND a.status='active'
                 AND m.roster_id=? AND m.league_id=a.active_league_id AND m.status='active'
                 AND m.sleeper_user_id=? AND s.session_id=? AND s.revoked_at IS NULL AND s.expires_at>?""",
            (*key, account.membership.sleeper_user_id, account.session_id, now),
        ).fetchone()
        if not live:
            raise ReviewConflict('Your league or sign-in changed. Open Home to review your current franchise.')
        row = db.execute(
            'SELECT franchise_scope, revision, evidence FROM account_home_reviews WHERE account_id=? AND league_id=? AND roster_id=?',
            key,
        ).fetchone()
        if expected_revision != (row['revision'] if row else ''):
            raise ReviewConflict('A newer review was saved. Open Home to see the remaining changes.')
        if row and datetime.fromisoformat(json.loads(row['evidence'])['observed']) > datetime.fromisoformat(evidence['observed']):
            raise ReviewConflict('This league update is older than your saved review.')
        if row is None and db.execute(
            'SELECT count(*) FROM account_home_reviews WHERE account_id=?', (key[0],)
        ).fetchone()[0] >= MAX_REVIEWS:
            raise ReviewConflict('This account has reached its saved league review limit. Existing reviews were kept.')
        db.execute(
            """INSERT INTO account_home_reviews VALUES(?,?,?,?,?,?,?)
               ON CONFLICT(account_id,league_id,roster_id) DO UPDATE SET
               franchise_scope=excluded.franchise_scope, revision=excluded.revision,
               reviewed_at=excluded.reviewed_at, evidence=excluded.evidence""",
            (*key, franchise_scope, uuid4().hex, now, document),
        )
