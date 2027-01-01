"""Front Office Intelligence page and API routes."""
from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any, Awaitable, Callable
from urllib.parse import parse_qsl, quote, urlencode

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from components.front_office_planning import VIEWS, navigation, render
from components.front_office_intelligence import front_office_center
from components.decision_history import decision_link
from services.front_office_intelligence import build_front_office_center
from src.core.intelligence.serialization import recommendation_contract
from src.core.request_execution import run_manager_read
from src.platform.account_context import current_account


def active_plan(data, account):
    membership = account.membership if account else None
    league = data.get("league") or {}
    season = str(league.get("season") or "")
    if not membership or not membership.roster_id:
        raise HTTPException(403, "Choose a connected league to open the offseason plan.")
    rid = membership.roster_id
    teams = [team for team in data.get("teams") or () if team.get("roster_id") == rid]
    if (str(league.get("league_id")) != membership.league_id or len(season) != 4
            or not season.isascii() or not season.isdecimal()
            or len(teams) != 1):
        raise HTTPException(409, "Open My Team for your active league and reopen the plan.")
    team = teams[0]
    if team.get("owner_id") and "co_owners" in team:
        owners = {str(team["owner_id"]), *map(str, team.get("co_owners") or ())}
        if str(membership.sleeper_user_id) not in owners:
            raise HTTPException(409, "Sleeper shows a different manager for this franchise. Reopen your league connection.")
    return rid, int(season)


def _planning_order(personal, data, market_reader):
    if not (personal or {}).get('market_order'):
        return personal
    from services.personal_rankings import build_universe, personal_values, PersonalRankingError
    order = []
    if market_reader:
        try:
            universe = build_universe(data, market_reader(), requested_ids=personal['order'])
            order = personal_values(personal, universe)['current_order']
        except PersonalRankingError:
            # The draft board can still show rookies without a verified rank.
            pass
    return {**personal, 'order': order}


def create_front_offices_router(*, store=None, market_reader=None, ensure_fresh: Callable[[], Awaitable[None]], require_data: Callable[[], dict[str, Any]], page: Callable[[str, str], HTMLResponse]) -> APIRouter:
    router = APIRouter(tags=["front-office-intelligence"])
    if store:
        from routes.roster_space import create_roster_space_router
        router.include_router(create_roster_space_router(store=store, page=page, require_data=require_data, market_reader=market_reader))
        from routes.scenarios import create_scenario_router
        router.include_router(create_scenario_router(storage=store, page=page, require_data=require_data, market_reader=market_reader))
        from routes.player_opportunities import create_opportunity_router
        router.include_router(create_opportunity_router(store=store, page=page, require_data=require_data, market_reader=market_reader))

    @router.get("/static/css/franchise-planning.css", include_in_schema=False)
    def planning_styles() -> Response:
        css = Path(__file__).resolve().parents[1] / "static/css/franchise-planning.css"
        return Response(css.read_bytes(), media_type="text/css", headers={"Cache-Control": "no-cache"})

    async def view(request: Request, roster_id: int | None):
        from services.strategy_session import COOKIE
        raw = request.cookies.get(COOKIE)
        try:
            return await run_manager_read(
                lambda: build_front_office_center(require_data(), roster_id, **({"strategy_cookie": raw} if raw else {})),
            )
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc

    @router.get("/front-offices", response_class=HTMLResponse)
    async def front_offices_page(request: Request, front_office: int | None = None) -> HTMLResponse:
        await ensure_fresh()
        from routes.player_opportunities import highlights
        notice = await run_manager_read(lambda: highlights(require_data(),store(),front_office)) if store else ""
        from src.ui.league_board import reports_nav
        response = page(
            "Front Office Intelligence",
            reports_nav() + front_office_center(await view(request, front_office))
            + '<p><a class="ds-action" href="/front-offices/shortlist">Trade shortlist</a></p>'
            + decision_link()
            + navigation()
            + notice,
        )
        response.headers["Cache-Control"] = "private, no-store"
        return response

    @router.get("/front-offices/decisions", response_class=HTMLResponse)
    async def decisions(
        league: str = Query(default="", alias="history_league", max_length=40),
        roster: int | None = Query(default=None, ge=1, le=64),
        seasons: str = Query(default="", pattern=r"^(?:[0-9]{4}(?:,[0-9]{4}){0,2})?$"),
        kind: str = Query(default="", max_length=24),
        asset: str = Query(default="", pattern=r"^[A-Za-z0-9_-]{0,64}$"),
        week: int | None = Query(default=None, ge=1, le=22),
        page_number: int = Query(default=1, alias="page", ge=1, le=10000),
    ) -> HTMLResponse:
        from components.decision_history import render_decisions
        from services.decision_history import KINDS, decision_history
        from src.core.historical_memory.read_model import historical_graph
        from src.core.history_context import canonical_history_store
        from src.platform.account_context import current_account

        account = current_account()
        membership = account.membership if account else None
        if not membership or league not in ("", membership.league_id):
            raise HTTPException(404, "Open Decision History in your active league.")
        if kind and kind not in KINDS:
            raise HTTPException(400, "Choose a decision type from the list.")
        lid, rid = membership.league_id, roster or membership.roster_id
        selected = tuple(sorted({int(year) for year in seasons.split(",") if year}, reverse=True))

        def build():
            data = require_data()
            source = data.get("league") or {}
            teams = data.get("teams") or []
            if (str(source.get("league_id")) != lid or not str(source.get("season")).isdigit()
                    or sum(t.get("roster_id") == rid for t in teams) != 1
                    or sum(t.get("roster_id") == membership.roster_id for t in teams) != 1):
                raise HTTPException(409, "Your selected league or franchise needs to finish loading.")
            model = historical_graph(canonical_history_store, lid, data)
            view = decision_history(model, data, rid, seasons=selected, kind=kind, asset=asset,
                                    page=page_number, week=week)
            view["own_team"] = rid == membership.roster_id
            return render_decisions(view)

        response = page("Decision History", await run_manager_read(build))
        response.headers["Cache-Control"] = "private, no-store"
        return response

    @router.get("/front-offices/planning", response_class=HTMLResponse)
    async def planning(request: Request) -> HTMLResponse:
        from services.strategy_session import COOKIE, selected_strategy
        from src.core.accounts.personal_store import load_personal

        query = dict(request.query_params)
        key = query.get("view", "plan")
        account = current_account()
        membership = account.membership if account else None
        if (key not in VIEWS and key != "dynasty") or not membership:
            raise HTTPException(404, "Choose a connected franchise to open a plan.")

        def build():
            data = require_data()
            league = data.get("league") or {}
            lid, rid = membership.league_id, membership.roster_id
            if (not lid or str(league.get("league_id")) != lid or not str(league.get("season") or "").isdigit()
                    or query.get("league", lid) != lid or query.get("front_office", str(rid)) != str(rid)
                    or sum(t.get("roster_id") == rid for t in data.get("teams") or []) != 1):
                raise HTTPException(409, "Open My Team for your active league and choose a plan again.")
            personal = load_personal(store(), account.account_id, lid, rid) if store and key in ("draft", "plan", "value") else None
            if key in ("value", "dynasty"):
                from components.franchise_value import render_value
                return render_value(data, rid, query, personal, market_reader)
            personal = _planning_order(personal, data, market_reader)
            choices = controls = None
            if store and key == "plan":
                from routes.trade_shortlist import _binding
                from src.core.accounts import offseason

                _, year = active_plan(data, account)
                if account.csrf_token:
                    try:
                        revision, choices = offseason.read(store(), account, year)
                    except PermissionError as exc:
                        raise HTTPException(409, "The active franchise changed. Reopen the plan.") from exc
                    controls = dict(csrf_token=account.csrf_token, binding=_binding(account), season=year, revision=revision)
            return render(data, rid, selected_strategy(request.cookies.get(COOKIE), lid, rid), personal, query,
                          choices=choices, controls=controls)

        response = page(VIEWS.get(key, "Dynasty Value"), await run_manager_read(build))
        response.headers["Cache-Control"] = "private, no-store"
        return response

    if store:
        @router.post("/front-offices/planning/preferences")
        async def offseason_preference(request: Request):
            from services import franchise_planning as planning, offseason_plan
            from services.strategy_session import COOKIE, selected_strategy
            from routes.trade_shortlist import _binding
            from src.core.accounts import offseason
            from src.core.accounts.personal_store import load_personal

            if not request.headers.get("content-type", "").startswith("application/x-www-form-urlencoded"):
                raise HTTPException(415, "Use the offseason plan to update a choice.")
            raw = bytearray()
            async for chunk in request.stream():
                if len(raw) + len(chunk) > 4096:
                    raise HTTPException(413, "This planning choice is too large.")
                raw.extend(chunk)
            try:
                parsed = parse_qsl(raw.decode(), keep_blank_values=True, max_num_fields=8)
                fields = dict(parsed)
                key, state, revision = fields["choice"], fields["state"], int(fields["revision"])
                if len(parsed) != len(fields) or not 1 <= len(key) <= 64 or not 0 <= revision < 2**53:
                    raise ValueError
            except (ValueError, KeyError) as exc:
                raise HTTPException(400, "Choose a planning action from the list.") from exc
            account = current_account()

            def change():
                data = require_data()
                rid, year = active_plan(data, account)
                if fields.get("binding") != _binding(account) or fields.get("season") != str(year):
                    raise offseason.StalePlan("The active league or season changed. Reopen the plan.")
                db = store()
                picks = planning.capital(data, rid)
                _, choices = offseason.read(db, account, year)
                condition = ""
                if key.startswith("task:") and not (key in choices and state == "restore"):
                    ctx = planning.league_context(data, rid)
                    ctx["goal"] = selected_strategy(request.cookies.get(COOKIE), account.membership.league_id, rid)
                    own = planning.current_strength(data, ctx)
                    personal = load_personal(db, account.account_id, account.membership.league_id, rid)
                    draft = planning.draft_room(data, _planning_order(personal, data, market_reader))
                    assets = offseason_plan.control_assets(data, rid, picks)
                    cap = offseason_plan.capacity(data, ctx, draft, assets)
                    structure = offseason_plan.structure_for_plan(data, ctx, own, assets)
                    tasks, _ = offseason_plan.priorities(ctx, own, structure, cap, offseason_plan.phase(data, ctx, draft))
                    row = next((t for t in tasks if t["key"] == key), None)
                    if not row or row["condition"] != fields.get("condition"):
                        raise offseason.StalePlan("That priority changed. Reopen the plan to review it.")
                    condition = row["condition"]
                elif not key.startswith("task:") and not (key in choices and state == "restore"):
                    if key not in offseason_plan.control_assets(data, rid, picks):
                        raise offseason.StalePlan("Your team no longer holds that exact asset. Reopen the plan.")
                offseason.change(db, account, year, revision, key, state, condition=condition)

            try:
                await run_manager_read(change)
            except offseason.StalePlan as exc:
                raise HTTPException(409, str(exc)) from exc
            except PermissionError as exc:
                raise HTTPException(403, "Sign in again to update this plan.") from exc
            except ValueError as exc:
                raise HTTPException(400, str(exc)) from exc
            return RedirectResponse("/front-offices/planning?" + urlencode(dict(view="plan", saved="yes", choice=key))
                                    + "#" + quote(key, safe=":"), status_code=303,
                                    headers={"Cache-Control": "private, no-store"})

        @router.get("/api/offseason-plan/protections")
        async def offseason_protections(binding: str = Query(max_length=128)):
            from routes.trade_shortlist import _binding
            from services.franchise_planning import capital
            from services.offseason_plan import control_assets, trade_key
            from src.core.accounts import offseason

            account = current_account()

            def protections():
                data = require_data()
                rid, year = active_plan(data, account)
                if binding != _binding(account):
                    raise HTTPException(409, "Your league changed. Open a new trade search.")
                _, choices = offseason.read(store(), account, year)
                assets = control_assets(data, rid, capital(data, rid))
                return sorted(trade_key(key) for key, choice in choices.items()
                              if key in assets and choice["state"] == "protect")

            try:
                result = await run_manager_read(protections)
            except PermissionError as exc:
                raise HTTPException(403, "Sign in again to use your plan protections.") from exc
            return JSONResponse({"assets": result, "binding": binding}, headers={"Cache-Control": "private, no-store"})

    @router.get("/api/front-offices", response_class=JSONResponse)
    async def front_offices_api(request: Request, front_office: int | None = None) -> JSONResponse:
        await ensure_fresh()
        result = await view(request, front_office)
        history = {
            roster_id: {
                "franchise_id": item["franchise_id"],
                "identity_records": len(item["identities"]),
                "standing_records": len(item["standings"]),
                "transaction_records": len(item["transactions"]),
                "partial_historical_families": item.get("partial_historical_families", []),
                "detail_url": f'/api/history/franchises/{roster_id}',
            }
            for roster_id, item in result["franchise_histories"].items()
        }
        payload = {"active_front_office": result["active"].roster_id, "organizations": [asdict(item) for item in result["reports"]], "compatibilities": [item.discovery_payload() for item in result["compatibilities"]], "relationships": result["relationships"], "historical_contract_version": result["historical_contract_version"], "franchise_history": history, "fois": result["fois"], **recommendation_contract(result["unified_recommendation"], result.get("brain_recommendation"))}
        return JSONResponse(jsonable_encoder(payload))

    return router
