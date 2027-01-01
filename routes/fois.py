"""Read-only FOIS General Manager Intelligence APIs and pages."""
from __future__ import annotations
from src.ui import customer_experience as cx

from dataclasses import asdict
from html import escape
from typing import Any, Callable

from fastapi import APIRouter, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import HTMLResponse
from starlette.responses import JSONResponse

from urllib.parse import urlencode
from components.manager_findings import peer_view
from services import manager_report
from components.manager_report import card as report_card, highlights
from app_metadata import BUILD_NUMBER, VERSION, deployment_metadata
from src.core.fois.category_findings import category_label, current_category_fields, earlier_assessment
from src.core.fois.configuration import DEFAULT_FOIS_CONFIGURATION
from src.core.fois.models import FOIS_MODEL_VERSION
from src.core.fois.registry import DEFAULT_METRIC_REGISTRY
from src.core.fois.render_cache import FOISRenderCache
from src.core.fois.service import FOISService, fois_enabled
from src.core.fois.state_delta import InvalidDeltaError
from src.ui.intelligence_presentation import exact_rank, human_status, technical_details
from src.ui.customer_experience import plain_reason, readable_time, source_details
from src.platform.account_context import current_account
from src.platform.league_context import current_league_context
from src.core.fois.process_execution import FOISExecutionBusy
from src.platform.fois_admission import FOISMemoryDeferred
from src.core.fois.history_execution import HistoryPublication, HistoryResponse
from src.platform.request_diagnostics import diagnosed, span

PageRenderer = Callable[[str, str], HTMLResponse]


def _generation_status(service):
    worker = service.status()
    context = current_league_context()
    if context is None:
        return worker
    status = context.runtime.lifecycle
    return {'state': status.get('fois_generation', 'waiting'),
            'evidence_state': context.fois_state, 'league_id': context.league_id,
            'last_run': status.get('fois_last_run'), 'last_duration_ms': status.get('fois_duration_ms'),
            'last_error': 'FOIS calculation is temporarily unavailable.' if status.get('fois_generation') == 'failed' else None,
            'worker_state': worker.get('state'), 'enabled': worker.get('enabled'),
            'model_version': worker.get('model_version')}


def _evidence_state(score):
    context = current_league_context()
    if score is not None and context is not None and context.fois_state != "ready":
        return 'retained_not_revalidated'
    return getattr(score, 'evidence_state', 'unavailable')


def _availability_notice(service):
    context = current_league_context()
    if context is not None and context.runtime.lifecycle.get('fois_generation') == 'deferred':
        return ('<p role="status">Manager-grade preparation is waiting to keep your league available. '
                'DTOS will check available memory again during preparation. '
                'Any saved grades are from the last calculation. '
                'Your league, roster, Market and Trade remain usable.</p>')
    if context is None or context.fois_state == 'ready':
        return ''
    status = _generation_status(service)
    message = ('The last manager-grade calculation failed.' if status['state'] == 'failed' else
               'Manager grades are being prepared.' if status['state'] == 'running' else
               'Manager grades are waiting to be prepared.' if context.fois_state == 'pending' else
               'DTOS could not verify a current manager grade.')
    if context.fois_state == 'retained':
        message += ' Any saved grades are from the last calculation.'
    return '<p role="status" class="muted" data-fois-availability="' + context.fois_state + '">' + message + ' Your league, roster, Market and Trade remain usable.</p>'


def _retained(score):
    return earlier_assessment(score, current_source=_evidence_state(score) != "retained_not_revalidated")


def _grade_status(score):
    calculated = readable_time(score.generated_at)
    date = calculated.split(' · ', 1)[0]
    when = 'Calculation date not recorded' if calculated == 'Time not recorded' else 'Last calculated ' + date
    if _retained(score):
        return 'Saved grade · ' + when
    status = 'Current grade' if not score.provisional else 'Current grade · Limited evidence'
    if score.overall_score is None:
        status = 'No overall grade yet'
    return status + ' · ' + when


def _grade_evidence_html(score):
    return (f'<p><b>{score.completeness:.0f}% evidence coverage.</b> How much of the grade’s evidence is available across its categories.</p>'
            f'<p><b>{score.confidence:.0f}% evidence confidence.</b> Based on the strength of supported categories, coverage and recorded seasons.</p>')


def _metadata(score: Any | None = None) -> dict[str, Any]:
    deployment = deployment_metadata()
    return {
        "application_version": VERSION,
        "application_build": BUILD_NUMBER,
        "commit": deployment["commit"],
        "fois_model_version": FOIS_MODEL_VERSION,
        "brain_snapshot_id": getattr(score, "brain_snapshot_id", None),
        "brain_version": getattr(score, "brain_version", None),
        "generation_timestamp": getattr(score, "generated_at", None),
        "confidence": getattr(score, "confidence", 0.0),
        "completeness": getattr(score, "completeness", 0.0),
        "evidence_state": _evidence_state(score),
    }


def _summary(score: Any) -> dict[str, Any]:
    return {
        "gm_id": score.gm_id,
        "gm_name": score.gm_name,
        "franchise_id": score.franchise_id,
        "franchise_name": score.franchise_name,
        "tenure_id": score.tenure_id,
        "executive_score": score.overall_score,
        "grade": score.overall_letter_grade,
        "confidence": score.confidence,
        "completeness": score.completeness,
        "supported_weight": score.supported_weight,
        "evaluation_kind": score.evaluation_kind,
        "confidence_model_version": score.confidence_model_version,
        "evidence_state": "retained_not_revalidated" if _retained(score) else _evidence_state(score),
        "current_team_score": score.current_team_score,
        "management_momentum": score.management_momentum,
        **current_category_fields(score, current_source=not _retained(score)),
        "tendencies": score.tendencies,
        "unavailable_tendencies": score.unavailable_tendencies,
        "trade_partner_count": score.trade_partner_count,
    }


def create_fois_router(
    *,
    service: FOISService,
    require_data: Callable[[], dict[str, Any]],
    page: PageRenderer | None = None,
    generate: Callable | None = None,
) -> APIRouter:
    router = APIRouter(tags=["fois"])
    render_cache = FOISRenderCache()

    def require_enabled() -> None:
        if not fois_enabled():
            raise HTTPException(404, "FOIS is disabled.")

    def league_scores(league_id: str):
        require_enabled()
        return service.repository.league(league_id, FOIS_MODEL_VERSION)

    def gm_score(league_id: str, gm_id: str):
        require_enabled()
        with span('fois_profile_lookup'):
            score = service.repository.score_for_gm(league_id, gm_id, FOIS_MODEL_VERSION)
        if score is None:
            raise HTTPException(404, "No FOIS score exists for this GM tenure.")
        return score

    @router.get("/api/fois")
    async def root() -> dict[str, Any]:
        return {**_metadata(), "status": _generation_status(service),
                "render_cache": render_cache.health(), "links": {
            "status": "/api/fois/status", "model": "/api/fois/model",
        }}

    @router.get("/api/fois/status")
    async def status() -> dict[str, Any]:
        return {**_metadata(), **_generation_status(service), "render_cache": render_cache.health()}

    @router.get("/api/fois/model")
    async def model() -> dict[str, Any]:
        require_enabled()
        return {**_metadata(), "configuration": jsonable_encoder(asdict(DEFAULT_FOIS_CONFIGURATION)),
                "metrics": jsonable_encoder([asdict(metric) for metric in DEFAULT_METRIC_REGISTRY])}

    @router.post("/api/fois/leagues/{league_id}/calculate")
    async def calculate(league_id: str):
        require_enabled()
        data = require_data()
        actual_id = str((data.get("league") or {}).get("league_id") or league_id)
        if actual_id != league_id:
            raise HTTPException(404, "The requested league is not loaded.")
        try:
            scores = await (generate or service.generate)(data)
        except FOISExecutionBusy:
            scores = None
        except FOISMemoryDeferred:
            return JSONResponse({'league_id': league_id, 'generation_status': 'deferred',
                'detail': 'Manager-grade preparation is waiting to keep your league available. Retry after other preparation finishes and memory is available. Previous grades remain RETAINED / NOT REVALIDATED.'},
                status_code=503, headers={'Retry-After': '60'})
        except Exception:
            return JSONResponse({'league_id': league_id, 'generation_status': 'failed',
                'detail': 'FOIS calculation is temporarily unavailable. Your league remains usable; previous evidence has not been revalidated.'}, status_code=503)
        if scores is None:
            return JSONResponse({'league_id': league_id, 'generation_status': 'pending',
                'detail': 'FOIS preparation is pending or already running. Your league remains usable.'}, status_code=202)
        return {**_metadata(scores[0] if scores else None), "league_id": league_id,
                "scores": jsonable_encoder(scores)}

    @router.get("/api/fois/leagues/{league_id}")
    async def league(league_id: str) -> dict[str, Any]:
        scores = league_scores(league_id)
        return {**_metadata(scores[0] if scores else None), "league_id": league_id,
                **service.repository.canonical_health(league_id, FOIS_MODEL_VERSION),
                "gms": [_summary(score) for score in scores]}

    @router.get("/api/fois/leagues/{league_id}/rankings")
    async def rankings(league_id: str) -> dict[str, Any]:
        scores = sorted(league_scores(league_id), key=lambda row: (
            -(row.overall_score if row.overall_score is not None else -1), -row.confidence,
            row.gm_id or "",
        ))
        peers = manager_report.comparisons(scores, _retained)
        return {**_metadata(scores[0] if scores else None), "league_id": league_id,
                **service.repository.canonical_health(league_id, FOIS_MODEL_VERSION),
                "rankings": [{"rank": index if score.overall_score is not None else None,
                              "rank_scope": "league_current_overall_fois",
                              "comparison_rank": peers[score.gm_id].get(None, {}).get("rank"),
                              "comparison_size": peers[score.gm_id].get(None, {}).get("size"),
                              **_summary(score)}
                             for index, score in enumerate(scores, 1)]}

    @router.get("/api/fois/leagues/{league_id}/gms")
    async def gms(league_id: str) -> dict[str, Any]:
        return await league(league_id)

    @router.get("/api/fois/leagues/{league_id}/gms/{gm_id}")
    async def gm(league_id: str, gm_id: str) -> dict[str, Any]:
        return full_history_response(league_id, gm_id, 'profile')

    @router.get("/api/fois/leagues/{league_id}/gms/{gm_id}/timeline")
    async def timeline(league_id: str, gm_id: str) -> dict[str, Any]:
        return full_history_response(league_id, gm_id, 'timeline')

    def full_history_response(league_id, gm_id, kind):
        require_enabled()
        context = current_league_context()
        return HistoryResponse(database=service.repository.path, league_id=league_id,
            gm_id=gm_id, kind=kind, metadata=_metadata(),
            retained=context is not None and context.fois_state != 'ready',
            publication=HistoryPublication(context, league_id))

    @router.get("/api/fois/leagues/{league_id}/health")
    async def league_health(league_id: str) -> dict[str, Any]:
        require_enabled()
        return {
            **_metadata(),
            "league_id": league_id,
            "generation_status": _generation_status(service).get("state"),
            "generation_duration": _generation_status(service).get("last_duration_ms"),
            **service.repository.canonical_health(league_id, FOIS_MODEL_VERSION),
        }

    async def category(league_id: str, gm_id: str, category_key: str) -> dict[str, Any]:
        score = gm_score(league_id, gm_id)
        row = next((item for item in score.category_scores if item.category_key == category_key), None)
        if row is None:
            raise HTTPException(404, "FOIS category is unavailable.")
        return {**_metadata(score), "category": jsonable_encoder(row)}

    @router.get("/api/fois/leagues/{league_id}/gms/{gm_id}/results")
    async def results(league_id: str, gm_id: str):
        return await category(league_id, gm_id, "results")

    @router.get("/api/fois/leagues/{league_id}/gms/{gm_id}/trading")
    async def trading(league_id: str, gm_id: str):
        return await category(league_id, gm_id, "trading_asset_management")

    @router.get("/api/fois/leagues/{league_id}/gms/{gm_id}/roster-construction")
    async def roster(league_id: str, gm_id: str):
        return await category(league_id, gm_id, "roster_construction")

    @router.get("/api/fois/leagues/{league_id}/gms/{gm_id}/drafting")
    async def drafting(league_id: str, gm_id: str):
        return await category(league_id, gm_id, "drafting_talent_evaluation")

    @router.get("/api/fois/leagues/{league_id}/gms/{gm_id}/evidence")
    async def evidence(league_id: str, gm_id: str):
        score = gm_score(league_id, gm_id)
        return {**_metadata(score), "evidence_references": score.evidence_references,
                "warnings": score.warnings}

    @router.get("/api/fois/leagues/{league_id}/gms/{gm_id}/resume")
    async def resume(league_id: str, gm_id: str):
        score = gm_score(league_id, gm_id)
        results_row = next(row for row in score.category_scores if row.category_key == "results")
        details = results_row.details or {}
        return {**_metadata(score), "gm_id": gm_id, "achievements": {
            "championships": details.get("championships"),
            "playoff_appearances": details.get("playoff_appearances"),
            "competitive_cycles": details.get("competitive_cycles", []),
        }, "superlatives": [], "limitations": [
            "We highlight strengths only when enough comparable records support them."
        ]}

    @router.get("/api/fois/leagues/{league_id}/franchises/{franchise_id}/history")
    async def franchise_history(league_id: str, franchise_id: str):
        tenures = service.repository.tenures(league_id, franchise_id=franchise_id)
        return {**_metadata(), "league_id": league_id, "franchise_id": franchise_id,
                "tenures": jsonable_encoder(tenures)}

    @router.get("/api/fois/leagues/{league_id}/compare")
    async def compare(league_id: str, gm_id: list[str] = Query(default=[])):
        if len(gm_id) < 2:
            raise HTTPException(422, "At least two gm_id values are required.")
        scores = [gm_score(league_id, item) for item in gm_id]
        return {**_metadata(scores[0]), "comparisons": [_summary(score) for score in scores],
                "disclosure": "GM quality and current team quality are separate measures."}

    # v1.6 compatibility adapters.
    @router.get("/api/fois/leagues/{league_id}/franchises/{franchise_id}")
    async def franchise(league_id: str, franchise_id: str):
        score = service.repository.get(league_id, franchise_id, FOIS_MODEL_VERSION)
        if score is None:
            raise HTTPException(404, "No FOIS score exists for this franchise.")
        return jsonable_encoder(score)

    @router.get("/api/fois/leagues/{league_id}/franchises/{franchise_id}/categories")
    async def categories(league_id: str, franchise_id: str):
        score = await franchise(league_id, franchise_id)
        return {"categories": score["category_scores"]}

    @router.get("/api/fois/leagues/{league_id}/franchises/{franchise_id}/metrics")
    async def metrics(league_id: str, franchise_id: str):
        score = await franchise(league_id, franchise_id)
        return {"metrics": [metric for row in score["category_scores"] for metric in row["metric_scores"]]}

    @router.get("/api/fois/leagues/{league_id}/franchises/{franchise_id}/results")
    async def legacy_results(league_id: str, franchise_id: str):
        score = await franchise(league_id, franchise_id)
        row = next((item for item in score["category_scores"] if item["category_key"] == "results"), None)
        if row is None:
            raise HTTPException(404, "No Results score exists for this franchise.")
        return row

    @router.get("/api/fois/leagues/{league_id}/completeness")
    async def completeness(league_id: str):
        scores = league_scores(league_id)
        return {**_metadata(scores[0] if scores else None), "league_id": league_id,
                "franchises": [{"franchise_id": row.franchise_id,
                                 "completeness": row.completeness,
                                 "confidence": row.confidence,
                                 "provisional": row.provisional} for row in scores]}

    def build_fois_page(league_id: str, data: dict[str, Any]) -> HTMLResponse:
        loaded_league = data.get("league") or {}
        loaded_league_id = str(loaded_league.get("league_id") or "")
        requested_league_id = league_id.strip()
        persisted_leagues = service.repository.league_ids(FOIS_MODEL_VERSION)
        selected_league_id = (
            requested_league_id
            or loaded_league_id
            or (persisted_leagues[0] if len(persisted_leagues) == 1 else "")
        )
        scores = (
            service.repository.league(selected_league_id, FOIS_MODEL_VERSION)
            if selected_league_id else ()
        )
        valid_selection = bool(
            selected_league_id
            and (scores or selected_league_id == loaded_league_id)
        )
        if not valid_selection:
            scores = ()

        peers = manager_report.comparisons(scores, _retained)
        ranked_scores = sorted(scores, key=lambda row: (
            peers[row.gm_id].get(None, {}).get("rank", len(scores) + 1),
            (row.gm_name or "").casefold(), row.gm_id or "",
        ))
        shared_retained = bool(ranked_scores) and all(_retained(row) for row in ranked_scores)
        common_date = (shared_retained and len({_grade_status(row) for row in ranked_scores}) == 1)
        cards = "".join(
            f'<article class="card fois-leader" data-fois-current="true" data-fois-rank="{comparison.get("rank", "unavailable")}" data-fois-gm="{escape(score.gm_id or "")}">'
            f'<div class="fois-rank"><span>Peer rank</span><b>{exact_rank(comparison.get("rank"), comparison.get("size"))}</b></div>'
            f'<div><p>{"Saved grade" if common_date else escape(_grade_status(score))}</p><h3><a href="/fois/gms/{escape(score.gm_id or "")}?league_id={escape(score.league_id)}">{escape(score.gm_name or "GM")}</a></h3>'
            f'<p class="muted">{escape(score.franchise_name or "Current franchise")}</p>'
            + ('<p class="muted">DTOS has not checked this grade against current evidence.</p>'
               if _retained(score) and not shared_retained else '')
            + '</div>'
            f'<div class="fois-score"><b>{score.overall_score if score.overall_score is not None else "—"}</b><span>{escape(score.overall_letter_grade or "Insufficient evidence")}</span></div>'
            + source_details(_grade_evidence_html(score) + (
                '<p>RETAINED / NOT REVALIDATED</p>'
                if _retained(score) else ''),
                summary="Grade evidence")
            + (f'<div class="lb-insight">{highlights(score, False)}</div>' if not _retained(score) else '')
            + f'<a class="ds-action" href="/fois/gms/{escape(score.gm_id or "")}?league_id={escape(score.league_id)}" data-api-profile="/api/fois/leagues/{escape(score.league_id)}/gms/{escape(score.gm_id or "")}">Open Executive Profile</a></article>'
            for score in ranked_scores
            for comparison in [peers[score.gm_id].get(None, {})]
        )
        status = _generation_status(service)
        if not selected_league_id:
            content = ('<section class="empty-state" data-dtos-component="empty-state">'
                       '<h2>Choose a league first</h2><p>Connect or select a league to see its manager grades.</p><a href="/account/leagues">Your leagues</a></section>')
        elif not valid_selection:
            content = ('<section class="empty-state" data-dtos-component="empty-state">'
                       '<h2>League unavailable</h2><p>Manager profiles are not ready for the requested league.</p></section>')
        elif status.get("state") == "running" and not scores:
            content = ('<section class="empty-state" data-dtos-component="empty-state">'
                       '<h2>Manager profiles are being prepared</h2><p>Profiles will appear when preparation completes. Your team, Market and Trade remain separate.</p></section>')
        elif status.get("state") == "waiting" and not scores:
            content = ('<section class="empty-state" data-dtos-component="empty-state">'
                       '<h2>Manager profiles are not prepared yet</h2><p>No saved manager profiles are available for this league yet. Review your roster, Market and Trade separately.</p></section>')
        elif not scores:
            content = ('<section class="empty-state" data-dtos-component="empty-state">'
                       '<h2>Manager grades are not available</h2><p>No saved manager profiles are available for this league yet.</p></section>')
        else:
            health = service.repository.canonical_health(selected_league_id, FOIS_MODEL_VERSION)
            content = (
                ('<p class="lb-note">Earlier assessments only. DTOS has not checked these grades against current evidence.</p>' if shared_retained and (current_league_context() is None or current_league_context().fois_state == 'ready') else '')
                + (f'<p class="lb-note">{escape(_grade_status(ranked_scores[0]))} · applies to every manager below.</p>' if common_date else '')
                + f'<p class="fois-count" data-fois-leaderboard-count="{len(ranked_scores)}">Manager profiles shown · <b>{len(ranked_scores)}</b></p>'
                f'<section id="executive-profiles" class="fois-leaderboard">{cards}</section>'
                '<details class="technical-details"><summary>Profile coverage and integrity</summary>'
                f'<p>Duplicate current profiles: {health["duplicate_current_count"]}</p>'
                f'<p>Historical snapshots: {health["historical_snapshot_count"]}</p></details>'
            )

        profile_link = '<a href="#executive-profiles">Manager profiles</a>' if ranked_scores else ''
        from src.ui.league_board import reports_nav
        body = (
            '<style>.fois-leader:not([data-fois-rank=unavailable]) .fois-rank b{'
            'display:block;width:auto;height:auto;border:0;white-space:nowrap;font-size:16px}'
            '.fois-leader .fois-rank span{overflow-wrap:anywhere}'
            '@media(min-width:761px){.fois-leader:not([data-fois-rank=unavailable]){'
            'grid-template-columns:96px minmax(0,1.2fr) max-content minmax(0,1fr)}}</style>'
            '<nav class="ds-breadcrumbs manager-grade-nav" aria-label="Manager grade sections">'
            f'<a href="#gm-rankings">Manager rankings</a>{profile_link}'
            '<a href="/history">Franchise and manager history</a></nav>'
            '<section id="gm-rankings"><h2>Manager grades in this league</h2>'
            '<details class="lb-rules"><summary>How these grades compare</summary>'
            '<p class="muted">Manager Report Cards compare matching seasons, graded areas and samples. Ties share a rank. League standings are separate.</p></details>'

            f'{content}</section>' + reports_nav()
        )
        return HTMLResponse(body)

    def cached_fois_page(
        league_id: str, data: dict[str, Any], generation: str,
    ) -> bytes:
        loaded_league_id = str(((data.get("league") or {}).get("league_id") or ""))
        selected_hint = league_id.strip() or loaded_league_id
        key = (
            "current-leaderboard", selected_hint, generation,
            DEFAULT_FOIS_CONFIGURATION.model_version, VERSION, BUILD_NUMBER,
        )
        return render_cache.get_or_build(
            key, generation, lambda: build_fois_page(league_id, data).body,
        )

    @router.get("/fois", response_class=HTMLResponse)
    def fois_page(league_id: str = Query(default=""), area: str = "", period: str = "history") -> HTMLResponse:
        account = current_account()
        if account is not None and account.membership is not None:
            # Missing/warming data must not activate the single-persisted-league
            # fallback for a different authenticated membership.
            league_id = account.membership.league_id
        status_value = _generation_status(service)
        try:
            data = require_data()
        except HTTPException as exc:
            if exc.status_code != 503:
                raise
            data = {}
        context = current_league_context()
        generation = str((status_value.get("last_run") or "persisted-cold", status_value.get('state'),
                          status_value.get('evidence_state'), context.fois_state if context else None))
        selected = league_id.strip() or str((data.get("league") or {}).get("league_id") or "")
        if area and selected:
            roster = getattr(getattr(account, "membership", None), "roster_id", None)
            content = _availability_notice(service) + peer_view(
                data, league_scores(selected), _retained, selected, area, period, roster)
            return page("Compare managers", content) if page else HTMLResponse(content)
        body = cached_fois_page(league_id, data, generation)
        if selected:
            target = escape(urlencode(dict(league_id=selected, area="overall")))
            body = f'<a class="ds-action" href="/fois?{target}">Compare managers</a>'.encode() + body
        body = _availability_notice(service).encode() + body
        # Only league evidence is shared; account/session chrome is request-local.
        return page("Manager grades", body.decode("utf-8")) if page else HTMLResponse(body)

    @router.get("/fois/gms/{gm_id}", response_class=HTMLResponse)
    @diagnosed('fois_profile', activate=True, memory=True)
    async def gm_profile_page(gm_id: str, league_id: str = Query(default=""), area: str = "", period: str = "history") -> HTMLResponse:
        with span('fois_profile_context'):
            data = require_data()
            selected_league = league_id.strip() or str((data.get("league") or {}).get("league_id") or "")
        account = current_account()
        if account is not None and account.membership is not None:
            selected_league = account.membership.league_id
        score = gm_score(selected_league, gm_id)
        with span('fois_profile_aggregation'):
            from services.team_fois_explanations import fois_explanation, strengths_context
            from src.ui.explanations import explanation_panel
            retained = _retained(score)
            explanation_html = explanation_panel(fois_explanation(score, league_id=selected_league, retained=retained))
            with span('fois_profile_history'):
                try:
                    history = tuple(row for row in service.repository.timeline_summary(selected_league, gm_id)
                                    if row.evaluation_kind != "current_canonical")
                except InvalidDeltaError:
                    history = None
                with span('fois_profile_rankings'):
                    peers = manager_report.comparisons(league_scores(selected_league), _retained)[gm_id]
                    comparison = peers.get(None, {})
                    rank = comparison.get("rank")
            categories = "".join(
                f'<article class="card"><h3>{escape(category_label(item))}</h3>'
                f'<p class="score">{item.normalized_score if item.normalized_score is not None else "No grade yet"} {escape(item.letter_grade or "")}</p>'
                f'<p>{escape(plain_reason(item.explanation))}</p>'
                f'<details><summary>How much information was used?</summary><p>{item.completeness:.0f}% of the records needed for this category. {item.confidence:.0f}% confidence in the records that could be used.</p></details></article>'
                for item in score.category_scores
            )
            strengths_summary = escape(strengths_context(score))
            details = technical_details((("Last calculated", readable_time(score.generated_at)),
                                         ("League grade rank", exact_rank(rank, comparison.get("size"))),
                                         ("Evidence coverage", f"{score.completeness:.0f}%"),
                                         ("Weight supported by evidence", f"{score.supported_weight:.0f}%")),
                                        summary="Grade calculations and sources")
            activity_html = '<p>This saved profile has no links to individual moves. <a href="/history">Review league history</a>.</p>'
            with span('fois_profile_activity'):
                if str((data.get('league') or {}).get('league_id')) == selected_league:
                    from src.core.history_context import canonical_history_store
                    from src.core.historical_memory.read_model import historical_graph
                    history_graph = historical_graph(canonical_history_store, selected_league, data)
                    activity = []
                    seen = set()
                    for reference in score.evidence_references[:25]:
                        resolved = history_graph.trade_reference(str(reference))
                        if not resolved or resolved['transaction_id'] in seen:
                            continue
                        if score.franchise_id not in resolved['participating_franchises']:
                            continue
                        seen.add(resolved['transaction_id'])
                        activity.append('<li><a class="ds-action" href="' + escape(resolved['url'], quote=True) + '">' + escape(resolved['label']) + '</a></li>')
                    if activity:
                        activity_html = '<p>Supported completed trades from up to 25 retained profile references. Historical actors follow season observations; exact takeover timing is not inferred. Activity links do not revalidate grades; retained historical assessments remain NOT REVALIDATED.</p><ul>' + ''.join(activity) + '</ul>'
            historical_rows = "".join(
                f'<li data-fois-history="true"><b>HISTORICAL SNAPSHOT</b> · {escape(cx.eastern_day(row.generated_at))} · '
                f'{row.overall_score if row.overall_score is not None else "Not assessed"} {escape(row.overall_letter_grade or "")}</li>'
                for row in reversed(history or ())
            ) or "<li>No earlier manager grades were saved.</li>"
            history_html = (
                '<p class="notice" role="status">Earlier manager grades could not be verified. '
                'Those grades have not been revalidated.</p>'
                if history is None else
                f'<details class="card" data-fois-history-count="{len(history)}">'
                f'<summary>Earlier manager grades · {len(history)}</summary><ul>{historical_rows}</ul></details>'
            )
            from src.core.gm_behavioral_intelligence.models import GM_BEHAVIOR_METHOD_VERSION
            roster_id = score.franchise_id.rsplit(":", 1)[-1]
            from src.core.intelligence.league_scope import scoped_evidence
            team = manager_report.current_team(data, score)
            current_profile = scoped_evidence(data, "gm_behavioral_intelligence").rows.get(roster_id) if team else None
            profile = current_profile or score.gm_behavioral_profile or {}
            behavioral_html = '<p>A trading pattern needs completed deals linked to this manager. Current holdings do not establish trading preferences.</p>'
            if profile and not current_profile:
                behavioral_html = '<p>Retained manager observations · NOT REVALIDATED against current ownership or sources.</p>'
            with span('fois_profile_behavior'):
                if (profile.get("league_id") == selected_league
                        and profile.get("gm_id") == score.gm_id
                        and profile.get("method_version") == GM_BEHAVIOR_METHOD_VERSION):
                    from src.core.history_context import canonical_history_store
                    from src.core.historical_memory.read_model import historical_graph
                    from src.ui.trade_timeline import readable_trade_reference
                    history_graph = historical_graph(canonical_history_store, selected_league, data)
                    rows = []
                    for dimension in profile.get("dimensions") or ():
                        references = "".join(f'<li>{readable_trade_reference(reference, history_graph)}</li>'
                                             for reference in dimension.get("evidence_references") or ())
                        counts = "; ".join(f'{str(key).replace("_", " ")}: {value}'
                                           for key, value in (dimension.get("supporting_counts") or {}).items())
                        if dimension.get("key") == "bilateral_relationships":
                            counts = "Trades by partner · " + ", ".join(map(str, sorted(
                                (dimension.get("supporting_counts") or {}).values(), reverse=True)))
                        assets = "; ".join(f'{str(key).replace("_", " ")}: {value}'
                                           for key, value in (dimension.get("supporting_asset_counts") or {}).items())
                        rows.append(f'<details class="fois-behavior"><summary>{escape(str(dimension.get("key") or "").replace("_", " ").title())} · {escape(str(dimension.get("confidence") or "low"))} evidence confidence</summary>'
                                    f'<p>{escape(str(dimension.get("explanation") or "Recorded transactions do not establish a pattern for this category."))}</p>'
                                    f'<p>{dimension.get("sample_count", 0)} independent supported transactions · coverage {dimension.get("coverage", 0):.0%}</p>'
                                    f'<p>{escape(counts)}</p>' + (f'<p>Assets within those transactions: {escape(assets)}</p>' if assets else '')
                                    + f'<ul>{references}</ul></details>')
                    behavioral_html = ('<p>Retained manager observations · NOT REVALIDATED against current ownership or sources.</p>' if not current_profile else '') + '<p>League-specific observations describe supported actions, not personality, skill or acceptance probabilities. Historical habits do not override your selected strategy.</p>' + "".join(rows)
            with span('fois_profile_validation'):
                availability_html = _availability_notice(service)
                preservation = ('<p class="notice" role="status">DTOS has not checked this grade against current evidence.</p>'
                                if retained else '')
                evidence_details = source_details(
                    _grade_evidence_html(score) + ('<p>RETAINED / NOT REVALIDATED</p>' if retained else '') + details,
                    summary="About this grade")
            current = manager_report.current_results(data, team)
            own_team = bool(team and account and account.membership
                            and account.membership.league_id == score.league_id
                            and str(account.membership.roster_id) == str(team["roster_id"]))
            report = report_card(data, score, peers, current, retained, own_team=own_team)
            query = dict(league_id=selected_league)
            if area:
                query.update(area=area, period=period)
            back = "Compare managers" if area else "GM Leaderboard"
            from src.ui.league_board import mark
            badge = mark({"team": score.franchise_name or score.gm_name})
            body = f'''<a class="back" href="/fois?{escape(urlencode(query))}">← {back}</a><header class="lb-profile">{badge}<div><p class="eyebrow">MANAGER PROFILE</p><h2>{escape(score.gm_name or "General Manager")}</h2><p>{escape(score.franchise_name or "Current franchise")}</p></div></header>
    <p>{escape(_grade_status(score))}</p>{preservation}
    <div class="summary-grid"><article class="metric"><b>{exact_rank(rank, comparison.get("size")) if rank is not None else "Not ranked"}</b><span>Comparable managers</span></article><article class="metric"><b>{score.overall_score if score.overall_score is not None else "Not graded"} {escape(score.overall_letter_grade or "")}</b><span>Overall manager grade</span>{'<p>More past results are needed for an overall grade.</p>' if score.overall_score is None else ''}</article></div>
    {report}<section class="card"><h3>Executive Summary</h3><p>{escape(_grade_status(score))}. See the category grades above.</p><p><b>Management momentum:</b> {escape(human_status(score.management_momentum))}</p><p class="muted">Completed seasons alone do not establish movement. A comparable historical momentum assessment is required.</p></section>{explanation_html}
    {source_details('<div class="card-grid">' + categories + '</div>', summary="Category grades and supporting evidence")}<section class="card" data-fois-strengths><h3>Comparing category grades</h3><p>{strengths_summary}</p></section>{history_html}{evidence_details}'''
            negotiation_html = ""
            if current_profile:
                from datetime import datetime, timezone
                from src.core.gm_behavioral_intelligence.negotiation import quarterback_format, repeated_patterns
                from src.core.intelligence.trade_window import trade_window_reason
                from services.trade_workspace_context import workspace_binding

                league = data.get("league") or {}
                slots = quarterback_format(league.get("roster_positions") or data.get("roster_positions"))
                recent = repeated_patterns(current_profile, as_of=datetime.now(timezone.utc).date(),
                                           quarterback_format=slots)
                pattern = recent.describe()
                notes = (escape(pattern) + " " if pattern else "")
                notes += "Past packages show possible structures to discuss. Review the current roster before proposing one."
                body_link = f'<a class="ds-action" href="/teams/{int(roster_id)}">Review their roster and picks</a>'
                own = account.membership if account else None
                if (own and own.league_id == selected_league and own.roster_id != int(roster_id)
                        and not trade_window_reason(league, data.get("week"))):
                    params = urlencode(dict(front_office=own.roster_id, partner=roster_id,
                                            partner_league=selected_league,
                                            partner_context=workspace_binding(selected_league, own.roster_id)))
                    body_link += f'<a class="ds-action" href="/trades/recommended?{escape(params)}">Set up trade search</a>'
                negotiation_html = (f'<section class="card"><h3>Trading with this manager</h3><p>{notes}</p>'
                                    + body_link + '</section>')
            from components.manager_seasons import season_panel
            outcomes_html = (season_panel(data, roster_id, manager_id=score.gm_id, sample=current["sample"])
                             if current.get("sample") else "")
            body = (availability_html + '<style>.manager-report summary{min-height:44px;cursor:pointer;padding-block:10px}.manager-report summary:focus-visible{outline:2px solid var(--accent)}.manager-report{overflow-wrap:anywhere}.fois-profile{min-width:0}.fois-profile .dtos-explanation li,.fois-profile .fois-behavior p,.fois-profile .fois-behavior code{overflow-wrap:anywhere;word-break:normal}.fois-behavior summary{min-height:44px;cursor:pointer}.fois-behavior summary:focus-visible{outline:2px solid var(--accent);outline-offset:3px}</style>'
                    + '<div class="fois-profile">' + body
                    + negotiation_html + outcomes_html + '<section class="card"><h3>Activity · completed trade evidence</h3>' + activity_html + '</section>'
                    + source_details(behavioral_html, summary="Observed management activity and limits") + '</div>')
        with span('fois_profile_render'):
            return page(f"{score.gm_name or 'GM'} — Executive Profile", body) if page else HTMLResponse(body)

    return router
