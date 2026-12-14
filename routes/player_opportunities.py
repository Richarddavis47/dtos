"""Explicit account-bound player investigations. No refresh on entry."""

from urllib.parse import parse_qsl, quote
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from src.core.accounts import player_watch as watch
from src.core.accounts.personal_store import load_personal
from src.platform.league_context import current_league_context
from src.platform.account_context import current_account
from src.core.request_execution import run_manager_read
from services.strategy_session import COOKIE, selected_strategy
from services.player_opportunities import board
from services.franchise_planning import present_strength
from services.season_performance import season_performance
from routes.trade_shortlist import _account, _binding, _check_binding
from components.player_opportunities import PATH, PARAMS, render, card, url
from services.personal_rankings import (
    personal_values,
    build_universe,
    PersonalRankingError,
    RELATIVE_METHOD,
)


def query(fields):
    return {k: v.strip()[:72] for k, v in fields.items() if k in PARAMS}


def review(data, account, raw, **kwargs):
    m = account.membership
    lid, rid = m.league_id, m.roster_id
    league = data.get("league") or {}
    if (
        str(league.get("league_id")) != lid
        or sum(t.get("roster_id") == rid for t in data.get("teams") or []) != 1
    ):
        raise HTTPException(409, "Reopen Market in your active league.")
    runtime = current_league_context()
    service = runtime.projection if runtime and runtime.league_id == lid else None
    rows, ctx = board(data, rid, selected_strategy(raw, lid, rid), service, **kwargs)
    ctx["replacements"] = {
        str(p["id"]): p.get("name")
        for t in data["teams"]
        if t["roster_id"] == rid
        for p in t.get("players") or []
        if p.get("id")
    }
    return rows, ctx


def preferences(rows, personal):
    for row in rows:
        pid = row["pid"]
        flags = ((personal or {}).get("preferences") or {}).get("player:" + pid) or {}
        row["blocked"] = bool(
            flags.get(
                "protect" if row["ownership"]["state"] == "OWNED_BY_ME" else "avoid"
            )
        )
        if row["blocked"] and row["action"] in (
            "Sell High",
            "Trade Candidate",
            "Buy Low",
        ):
            row.update(
                action="Monitor",
                recheck="Review your saved preference in My DTOS if your plans change.",
                why="Your saved preference takes priority. This player is excluded from search.",
            )


def player_outlook(data, pid, raw, store=None):
    account = current_account()
    if (
        not account
        or not account.membership
        or not account.membership.roster_id
        or str(data["league"].get("league_id")) != account.membership.league_id
    ):
        return ""
    rows, ctx = review(data, account, raw, player=pid)
    if store:
        m = account.membership
        preferences(
            rows, load_personal(store(), account.account_id, m.league_id, m.roster_id)
        )
    if not rows:
        return ""
    return (
        '<link rel="stylesheet" href="/static/css/franchise-planning.css"><div class="fp op">'
        + card(rows[0], ctx, {}, brief=True)
        + "</div>"
    )


def create_opportunity_router(*, store, page, require_data, market_reader=None):
    router = APIRouter()

    async def scoped(fn):
        try:
            return await run_manager_read(fn)
        except PermissionError as exc:
            raise HTTPException(403, "Select your active league again.") from exc
        except OverflowError as exc:
            raise HTTPException(
                409,
                "Your watchlist holds 80 players. Remove one before adding another.",
            ) from exc

    @router.get(PATH, response_class=HTMLResponse)
    async def opportunities(request: Request):
        account = _account()
        m = account.membership
        q = query(request.query_params)
        if q.get("league", m.league_id) != m.league_id:
            raise HTTPException(409, "League changed. Return to Market.")
        q["league"] = m.league_id

        def build():
            db = store()
            saved = watch.read(db, account)
            data = require_data()
            rows, ctx = review(
                data,
                account,
                request.cookies.get(COOKIE),
                watch=saved,
                watched_only=q.get("scope") == "watch",
                query=q.get("q", ""),
                player=q.get("player", ""),
            )
            ctx.update(csrf=account.csrf_token, binding=_binding(account))
            personal = load_personal(db, account.account_id, m.league_id, m.roster_id)
            preferences(rows, personal)
            for row in rows:
                pid = row["pid"]
                if pid in saved:
                    row["changes"] = watch.changes(saved[pid], row, ctx)
            if q.get("format") == "personal":
                ctx["custom_error"] = True
                if personal and market_reader:
                    try:
                        prices = personal_values(
                            personal,
                            build_universe(
                                data,
                                market_reader(),
                                requested_ids=personal.get("order") or [],
                            ),
                        )
                        ctx.update(
                            custom=prices["values"],
                            personal_label="Relative Priced-Order"
                            if prices["method"] == RELATIVE_METHOD
                            else "Absolute Slot",
                            custom_error=False,
                        )
                    except PersonalRankingError:
                        pass
            from services.franchise_planning import capital

            holdings = [p for p in capital(data, m.roster_id) if p["owned"]]
            ctx["picks"] = len(holdings)
            ctx["pick_prices"] = sum(p["value"] is not None for p in holdings)
            ctx["strategy"] = present_strength(season_performance(data, m.roster_id))
            return render(rows, ctx, q, saved)

        response = page(
            "My watchlist" if q.get("scope") == "watch" else "Market opportunities",
            await scoped(build),
        )
        response.headers["Cache-Control"] = "private, no-store"
        return response

    @router.post(PATH + "/watch")
    async def watch_change(request: Request):
        account = _account()
        raw = await request.body()
        if len(raw) > 4096:
            raise HTTPException(413, "Reopen the player review.")
        fields = dict(parse_qsl(raw.decode("utf-8", errors="replace")))
        _check_binding(account, fields.get("binding"))
        pid = fields.get("pid", "")
        op = fields.get("op")
        q = query(fields)
        if q.get("league") != account.membership.league_id:
            raise HTTPException(409, "Reopen the watchlist in this league.")

        def apply():
            data = require_data()
            m = account.membership
            if str(data["league"].get("league_id")) != m.league_id:
                raise PermissionError
            ctx = dict(league=m.league_id, rid=m.roster_id)
            row = None
            if op != "remove":
                if pid not in (data.get("players") or {}) and not any(
                    str(p.get("id")) == pid
                    for t in data["teams"]
                    for p in t.get("players") or []
                ):
                    raise HTTPException(
                        404, "Player identity is not verified in this league."
                    )
                rows, ctx = review(
                    data, account, request.cookies.get(COOKIE), player=pid
                )
                preferences(
                    rows,
                    load_personal(
                        store(), account.account_id, m.league_id, m.roster_id
                    ),
                )
                row = next((r for r in rows if r["pid"] == pid), None)
            try:
                watch.change(store(), account, pid, op, fields.get("intent"), row, ctx)
            except ValueError as exc:
                raise HTTPException(
                    400, "Reopen the player and choose a watchlist action."
                ) from exc

        await scoped(apply)
        return RedirectResponse(
            url(**q) + ("#op-" + quote(pid, safe="") if op != "remove" else ""),
            status_code=303,
        )

    return router


def highlights(data, store, rid=None):
    """Read at most one account's watched quotes. No lineup or historical work."""
    from datetime import datetime, timezone
    from html import escape
    from services.player_opportunities import quote_details
    from src.core.market_trends.current import current_comparison
    from src.core.player_ownership import PlayerOwnershipIndex
    from src.core.valuation.calibration import cached_market_facts

    account = current_account()
    member = account.membership if account else None
    lid = str((data.get("league") or {}).get("league_id"))
    if not member or lid != member.league_id or rid not in (None, member.roster_id):
        return ""
    try:
        saved = watch.read(store, account)
    except PermissionError:
        return ""
    previous = {
        pid: d["checks"][lid]["entry"] for pid, d in saved.items() if lid in d["checks"]
    }
    if not previous:
        return ""
    index = PlayerOwnershipIndex(data)
    facts = cached_market_facts(data.get("market_data") or {}, previous)
    now = datetime.now(timezone.utc)
    for pid, old in previous.items():
        info = index.resolve(pid, member.roster_id)
        fact = facts.get(pid)
        comparison = (
            current_comparison(data, "player:" + pid, fact.value)
            if fact and fact.value is not None
            else None
        )
        new = quote_details(fact, now, comparison)
        new["observed"] = new.get("observation")
        move = watch.price_change(old, new)
        change = ""
        if "UNKNOWN" not in (info["state"], old["state"]) and old["owner"] != (
            info["owner"] or {}
        ).get("roster_id"):
            change = "Now " + info["label"]
        elif old["price"] is None and new["price"] is not None and new["current"]:
            change = "A price is now available. No gain established."
        elif old["price"] is not None and new["price"] is None:
            change = "Price missing. No loss established."
        elif (
            new["current"]
            and move
            and abs(move) >= max(25, (old["price"] + new["price"]) * 0.015)
        ):
            change = f"Neutral Market {move:+g} since review"
        if change:
            name = (data.get("players", {}).get(pid) or {}).get(
                "full_name"
            ) or "Watched player"
            return f'<p><a class="ds-action" href="{escape(url(scope="watch", league=lid))}">Watchlist · {escape(name)} · {escape(change)}</a></p>'
    return ""
