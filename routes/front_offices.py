"""Front Office Intelligence page and API routes."""
from __future__ import annotations

from dataclasses import asdict
from typing import Any, Awaitable, Callable

from fastapi import APIRouter, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import HTMLResponse, JSONResponse

from components.front_office_intelligence import front_office_center
from services.front_office_intelligence import build_front_office_center
from src.core.intelligence.serialization import recommendation_contract
from src.core.request_execution import run_manager_read


def create_front_offices_router(*, ensure_fresh: Callable[[], Awaitable[None]], require_data: Callable[[], dict[str, Any]], page: Callable[[str, str], HTMLResponse]) -> APIRouter:
    router = APIRouter(tags=["front-office-intelligence"])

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
        return page(
            "Front Office Intelligence",
            '<p><a class="ds-action" href="/front-offices/shortlist">Trade shortlist</a></p>'
            + front_office_center(await view(request, front_office)),
        )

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
