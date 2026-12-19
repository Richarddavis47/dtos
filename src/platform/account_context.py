"""Authentication and league-scoped authorization at the ASGI boundary."""
from __future__ import annotations

from hashlib import sha256
import os
import re
from contextvars import ContextVar
from typing import Any
from urllib.parse import parse_qsl, urlencode

from starlette.responses import JSONResponse, RedirectResponse

from src.core.accounts import AccountContext, AccountService, LeagueMembership
from src.platform.inspection_security import inspection_authorized, operations_path
from src.platform.request_diagnostics import span

SESSION_COOKIE = "dtos_session"
_CURRENT_ACCOUNT: ContextVar[AccountContext | None] = ContextVar("dtos_account", default=None)


def current_account() -> AccountContext | None:
    return _CURRENT_ACCOUNT.get()


def lineup_recheck_subject(account: AccountContext | None) -> str | None:
    """Bind a recheck to the same session and selected franchise as the page."""
    membership = account.membership if account else None
    if not membership or membership.roster_id is None or not getattr(account, "csrf_token", None) or not getattr(account, "session_id", None):
        return None
    subject = f"{account.session_id}:{membership.league_id}:{membership.roster_id}"
    return sha256(subject.encode()).hexdigest()


def _cookies(scope: dict[str, Any]) -> dict[str, str]:
    headers = {key.lower(): value for key, value in scope.get("headers") or ()}
    raw = headers.get(b"cookie", b"").decode("latin-1")
    return dict(item.strip().split("=", 1) for item in raw.split(";") if "=" in item)


def _header(scope: dict[str, Any], name: bytes) -> str:
    return next((value.decode("latin-1") for key, value in scope.get("headers") or () if key.lower() == name), "")


# Shared operational state cannot be scoped to a manager by selecting a
# league runtime. Keep it behind the already established inspection credential.
OPERATOR_DIAGNOSTIC_PATHS = frozenset({
    "/api/platform/health", "/api/data/health", "/api/inspect/health",
})


# Exact registered static paths, not namespace/prefix exemptions. Authentication,
# active membership, CSRF and request scoping still apply to these endpoints.
# Unknown descendants must continue through the fail-closed league-ID check.
STATIC_LEAGUE_API_PATHS = frozenset({
    "/api/leagues/runtime",
    "/api/leagues/resources",
    "/api/leagues/resources/measure",
})


def league_path_identity(path: str) -> str | None:
    """Classify static routes before interpreting dynamic league segments."""
    # Match the router's single trailing-slash redirect, not arbitrary prefixes.
    canonical_path = path[:-1] if path.endswith("/") else path
    if canonical_path in STATIC_LEAGUE_API_PATHS:
        return None
    match = re.search(r"/(?:league|leagues)/([^/]+)", path)
    return match.group(1) if match else None


class AccountContextMiddleware:
    def __init__(self, app: Any, *, service: AccountService, required: bool,
                 public_welcome: bool = False) -> None:
        self.app = app
        self.service = service
        self.required = required
        self.public_welcome = public_welcome

    def _inspection_context(self, scope: dict[str, Any]) -> AccountContext | None:
        if not inspection_authorized(scope):
            return None
        league_id = os.getenv("DTOS_INSPECTION_LEAGUE_ID", "").strip()
        roster_value = os.getenv("DTOS_INSPECTION_ROSTER_ID", "").strip()
        if not league_id or not roster_value.isdigit():
            return None
        roster_id = int(roster_value)
        membership = LeagueMembership(
            account_id="inspection-account",
            league_id=league_id,
            sleeper_user_id="inspection-sleeper",
            roster_id=roster_id,
            status="active",
            mapping_source="inspection_fixture",
            league_name=os.getenv("DTOS_INSPECTION_LEAGUE_NAME", "Inspection League").strip(),
            franchise_name=os.getenv("DTOS_INSPECTION_FRANCHISE_NAME", "Inspection Franchise").strip(),
            season=None,
        )
        return AccountContext(
            account_id="inspection-account",
            username="inspection",
            display_name="Inspection",
            sleeper_user_id="inspection-sleeper",
            sleeper_username=None,
            sleeper_link_state="inspection_fixture",
            active_league_id=league_id,
            membership=membership,
            csrf_token="",
            session_id="inspection-session",
        )

    async def __call__(self, scope: dict[str, Any], receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        path, method = str(scope.get("path") or "/"), str(scope.get("method") or "GET").upper()
        if operations_path(path):
            # Operational boundary and router require the same token. Do not
            # read sessions, fabricate accounts, or rewrite league parameters.
            await self.app(scope, receive, send)
            return
        token = _cookies(scope).get(SESSION_COOKIE, "")
        with span('account_context'):
            context = self.service.store.context_for_session(token) if token else None
            inspection_context = self._inspection_context(scope)
        if context is None and inspection_context is not None:
            context = inspection_context
        inspection = inspection_context is not None
        operator_diagnostic = path.rstrip("/") in OPERATOR_DIAGNOSTIC_PATHS
        diagnostic = (path == "/api/inspect" or path.startswith("/api/inspect/")
                      or operator_diagnostic or path.rstrip("/") == "/api/market/health")
        if operator_diagnostic and inspection_context is None:
            await JSONResponse({"status": "inspection_authorization_required"},
                               status_code=403 if context is not None else 401,
                               headers={"Cache-Control": "no-store, private",
                                        "Vary": "Cookie, X-DTOS-Inspection-Auth"})(scope, receive, send)
            return
        if diagnostic and inspection_context is not None:
            # The existing operator credential stays within its configured
            # league even if a browser also supplies an unrelated session.
            context = inspection_context
        private_api = path.startswith("/api/") and not (
            path in {"/api/status", "/api/status/"} or path.startswith("/api/account")
        )
        denial_headers = {"Cache-Control": "no-store, private", "Vary": "Cookie, X-DTOS-Inspection-Auth"}
        if context is not None and method not in {"GET", "HEAD", "OPTIONS"} and not path.startswith(("/account", "/api/inspect")):
            supplied = _header(scope, b"x-csrf-token")
            body = b""
            if not supplied:
                while True:
                    message = await receive()
                    body += message.get("body", b"")
                    if not message.get("more_body"):
                        break
                supplied = dict(parse_qsl(body.decode("utf-8", errors="replace"), keep_blank_values=True)).get("csrf_token", "")
                sent = False
                async def replay() -> dict[str, Any]:
                    nonlocal sent
                    if sent:
                        return {"type": "http.request", "body": b"", "more_body": False}
                    sent = True
                    return {"type": "http.request", "body": body, "more_body": False}
                receive = replay
            if not self.service.store.verify_csrf(token, supplied):
                response = JSONResponse({"status": "csrf_rejected"}, status_code=403, headers=denial_headers)
                await response(scope, receive, send)
                return
        recheck = _header(scope, b"x-dtos-lineup-recheck") if method == "POST" and path == "/sync" else ""
        if recheck:
            subject = lineup_recheck_subject(context)
            if not subject or not re.fullmatch(subject + r":[0-9]{4}:[0-9]{1,2}", recheck):
                await JSONResponse({"status": "scope_changed"}, status_code=409,
                                   headers=denial_headers)(scope, receive, send)
                return
            scope["dtos_lineup_recheck"] = recheck
        if diagnostic and context is not None and context.membership is not None:
            membership = context.membership
            query_items = parse_qsl(scope.get("query_string", b"").decode("latin-1"), keep_blank_values=True)
            wrong_league = any(key in {"league", "league_id"} and value != membership.league_id
                               for key, value in query_items)
            subject = re.fullmatch(r"/api/inspect/(?:team|front-office)/([^/]+)/?", path)
            wrong_franchise = not inspection and (
                (subject is not None and subject.group(1) != str(membership.roster_id))
                or any(key == "front_office" and value != str(membership.roster_id)
                       for key, value in query_items)
            )
            if wrong_league or wrong_franchise:
                await JSONResponse({"status": "unauthorized_scope"}, status_code=403,
                                   headers=denial_headers)(scope, receive, send)
                return
        if context is not None and context.membership is not None:
            account_league_action = method == "POST" and (
                path == "/account/leagues/import"
                or bool(re.fullmatch(r"/account/leagues/[0-9]+(?:/activate)?", path))
            )
            league_id = None if account_league_action else league_path_identity(path)
            if league_id is not None and league_id != context.membership.league_id:
                response = JSONResponse({"status": "unauthorized_league"}, status_code=403, headers=denial_headers)
                await response(scope, receive, send)
                return
            pairs = parse_qsl(scope.get("query_string", b"").decode("latin-1"), keep_blank_values=True)
            # Preserve ordered planner actions and both send fields (including
            # an empty optional second asset). Scope keys remain single-valued
            # and are always bound to the authenticated membership below.
            repeated = {"move", "give", "get"} if path == "/front-offices/roster-space" else set()
            query = {key: value for key, value in pairs if key not in repeated}
            query["league"] = context.membership.league_id
            if "league_id" in query:
                query["league_id"] = context.membership.league_id
            if private_api or path.startswith(("/trades", "/front-offices", "/market", "/players")) or path in {"/", "/teams"}:
                query["front_office"] = str(context.membership.roster_id)
            ordered = [(key, value) for key, value in pairs if key in repeated]
            scope["query_string"] = urlencode([*query.items(), *ordered]).encode()
            scope["dtos_authorized_league"] = context.membership.league_id
            if path == "/teams":
                scope["path"] = f"/teams/{context.membership.roster_id}"
                scope["raw_path"] = scope["path"].encode()
        private_html = path == "/" or path.startswith((
            "/teams", "/trades", "/league", "/market", "/front-offices", "/fois",
            "/matchups", "/transactions", "/picks", "/settings", "/brain", "/valuation",
            "/players", "/history", "/commissioner", "/search", "/reports", "/sync",
        ))
        if self.public_welcome and context is None and not inspection and path == "/" and method in {"GET", "HEAD"}:
            await RedirectResponse(
                "/welcome", status_code=303,
                headers={"Cache-Control": "no-store", "Vary": "Cookie"},
            )(scope, receive, send)
            return
        if (self.required or diagnostic) and context is None and not inspection and (private_api or private_html):
            response = (
                JSONResponse({"status": "authentication_required", "reason": "Sign in to access this DTOS league context."}, status_code=401, headers=denial_headers)
                if private_api or path.startswith("/api/")
                else RedirectResponse(f"/account/sign-in?next={path}", status_code=303)
            )
            await response(scope, receive, send)
            return
        if (self.required or diagnostic) and context is not None and context.membership is None and not inspection and (private_api or private_html):
            response = (
                JSONResponse({"status": "active_league_required"}, status_code=403, headers=denial_headers)
                if private_api
                else RedirectResponse("/account/leagues", status_code=303)
            )
            await response(scope, receive, send)
            return
        private_response = bool(context is not None and (private_api or private_html or path.startswith(("/account", "/api/account"))))
        original_send = send
        response_started = False
        if private_response:
            async def private_send(message: dict[str, Any]) -> None:
                nonlocal response_started
                if message.get("type") == "http.response.start":
                    response_started = True
                    headers = [(key, value) for key, value in message.get("headers", []) if key.lower() not in {b"cache-control", b"vary"}]
                    headers.extend(((b"cache-control", b"no-store, private"), (b"vary", b"Cookie, X-DTOS-Inspection-Auth" if diagnostic else b"Cookie")))
                    message = {**message, "headers": headers}
                await original_send(message)
            send = private_send
        marker = _CURRENT_ACCOUNT.set(context)
        try:
            await self.app(scope, receive, send)
        except Exception:
            if not diagnostic or response_started:
                raise
            # Never return a raw diagnostic exception (including debug traces)
            # or a cacheable failure. Do not intercept cancellation/shutdown.
            await JSONResponse({"status": "diagnostic_unavailable"}, status_code=500,
                               headers=denial_headers)(scope, receive, original_send)
        finally:
            _CURRENT_ACCOUNT.reset(marker)
