"""DTOS draft pick routes."""
from __future__ import annotations

from html import escape
from typing import Any, Awaitable, Callable

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from src.core.data_platform.pick_quotes import canonical_pick_market, pick_price_text
from src.core.intelligence.pick_context import assess_pick_range
from src.core.historical_memory.graph import canonical_pick_id

EnsureFresh = Callable[[], Awaitable[None]]
RequireData = Callable[[], dict[str, Any]]
PageRenderer = Callable[[str, str], HTMLResponse]


def create_draft_router(
    *,
    ensure_fresh: EnsureFresh,
    require_data: RequireData,
    page: PageRenderer,
) -> APIRouter:
    """Create the Draft Picks router using shared app dependencies."""
    router = APIRouter()

    @router.get("/picks", response_class=HTMLResponse)
    async def picks_page() -> HTMLResponse:
        await ensure_fresh()
        data = require_data()
        roster_names = {
            str(team["roster_id"]): team["team_name"] for team in data["teams"]
        }
        rows = []
        cards: dict[tuple[str, str], list[str]] = {}
        historical_cards = []
        sorted_picks = sorted(
            data["traded_picks"],
            key=lambda item: (
                item.get("season", ""),
                item.get("round", 0),
                item.get("roster_id", 0),
            ),
        )
        league_id = str((data.get("league") or {}).get("league_id") or "")
        def identity(pick: dict[str, Any]) -> tuple[str, str, str]:
            return (str(pick.get("year", pick.get("season"))), str(pick.get("round")),
                    str(pick.get("original_roster_id", pick.get("roster_id"))))
        source_season = str((data.get('league') or {}).get('season') or '')
        prepared = {}
        duplicate_rights = set()
        for row in data.get('pick_ledger') or []:
            if row.get('league_id') in (None, league_id):
                key = identity(row)
                if key in prepared:
                    duplicate_rights.add(key)
                prepared[key] = row
        for pick in sorted_picks:
            year = str(pick.get('season') or '')
            current_right = (identity(pick) in prepared and identity(pick) not in duplicate_rights and source_season.isdigit()
                             and year.isdigit() and (int(year) > int(source_season)
                             or int(year) == int(source_season) and prepared[identity(pick)].get('exact_slot_established') is True))
            canonical = prepared.get(identity(pick), pick)
            canonical = {**canonical,
                         "original_roster_id": canonical.get("original_roster_id", canonical.get("roster_id")),
                         "year": canonical.get("year", canonical.get("season"))}
            scoped = assess_pick_range(canonical, league_id=league_id)
            market = canonical_pick_market(scoped, data.get("market_data") or {})
            from services.asset_explanations import pick_explanation
            from src.ui.explanations import explanation_panel
            shared_explanation = explanation_panel(pick_explanation(
                scoped, market, league_id=league_id, franchise_names=roster_names))
            price = market["normalized_market_price"]
            price_text = "No compatible price" if price is None else str(price)
            quote = market.get("quote") or {}
            provider = escape(str(quote.get("provider") or "Source not recorded"))
            market_summary = ('<span>' + provider + '</span>') if price is not None and quote.get('provider') else ''
            market_gap = ('<p class="muted">No compatible Market quote is available for this exact pick.</p>') if price is None else ''
            tier_summary = (f"<p>{escape(scoped['pick_tier_label'])} · {escape(pick_price_text(market))}</p>"
                            if current_right and scoped.get('pick_tier_label') else '')
            range_text = escape(str(scoped["projected_range"]).title())
            confidence = escape(str(scoped["projected_range_confidence"]).title())
            exact = escape(str(scoped.get("exact_slot"))) if scoped.get("exact_slot_established") is True else "No confirmed slot"
            from src.ui.market_facts import market_reference_format, market_quote_clock_text
            basis = escape(pick_price_text(market))
            range_notes = {
                'NO_SUPPORTED_DRAFT_ORDER_INTERVAL': 'DTOS could not verify a draft order or standings estimate',
                'RANGE_EVIDENCE_IDENTITY_OR_GENERATION_UNAVAILABLE': 'The saved standings could not be matched to this pick',
                'DRAFT_ORDER_OR_COVERAGE_UNSUPPORTED': 'The draft order or standings coverage is incomplete',
                'NOT_DRAFT_ORDER_EVIDENCE': 'The available standings do not establish this draft order',
                'SEASON_STAGE_UNSUPPORTED': 'The current season stage does not support an estimate',
                'INTERVAL_CROSSES_RANGE_BOUNDARY': 'The possible slots span more than one tier',
                'RESULT_LOCKED': 'The recorded result fixes the draft position',
                'PROJECTED_INTERVAL_NOT_LOCKED': 'The reported range can still change',
                'SLEEPER_CONFIRMED_SLOT': 'Sleeper confirmed the exact slot',
                'ORIGINAL_FRANCHISE_STANDING_UNVERIFIED': 'The original franchise’s rank could not be verified',
                'STANDINGS_TIE_CROSSES_TIER_BOUNDARY': 'An unresolved standings tie crosses the tier boundary',
                'CURRENT_STANDINGS_ESTIMATE': 'The current standings support this estimate',
            }
            range_note = ' · '.join(range_notes[reason] for reason in scoped["range_reasons"] if reason in range_notes)
            details = (
                '<details><summary>Price sources</summary>' + (
                    f'<p>{basis} · {escape(market_reference_format(quote.get("market_format")))}.</p>'
                    f'<p>{escape(market_quote_clock_text(quote.get("source_updated_at"), quote.get("retrieved_at")))}.</p>'
                    if quote else f'<p>{basis}.</p>') + (f'<p>{escape(range_note)}.</p>' if range_note else '') + '</details>'
            )
            roster_id = str(canonical.get("original_roster_id"))
            owner_id = str(canonical.get("current_owner_id", canonical.get("owner_id")))
            pick_id = canonical_pick_id(
                pick.get("season", "UNKNOWN"), pick.get("round", "UNKNOWN"), roster_id,
            )
            def franchise(identity: str) -> str:
                label = escape(roster_names.get(identity, "Ownership unavailable"))
                return f'<a href="/teams/{int(identity)}">{label}</a>' if identity in roster_names and identity.isdigit() else label

            card = (
                f'<article class="card pick-asset-card"><a class="pick-asset-title" href="/picks/{escape(pick_id)}">'
                f'<span class="pick-emblem" aria-hidden="true">R{escape(str(pick.get("round", "?")))}</span>'
                f'<span><b>{escape(str(pick.get("season", "")))} Round {escape(str(pick.get("round", "")))}</b><small>View pick details →</small></span></a>'
                f'<p class="pick-owner"><span>{"Current owner" if current_right else "Owner in recorded transfer"}</span>{franchise(owner_id)}</p>'
                f'<p class="pick-owner"><span>Original franchise</span>{franchise(roster_id)}</p>'
                f'<div class="pick-outlook"><b>Market price: {price_text}</b>{market_summary}</div>{tier_summary}{market_gap}'
                '<details><summary>Range and value</summary>'
                f'<p class="muted">Projected range: {range_text} · Confidence: {confidence} · Exact slot: {exact}</p>{details}{shared_explanation}</details></article>'
            )
            if current_right:
                cards.setdefault((year, str(pick.get("round"))), []).append(card)
            else:
                historical_cards.append(card)
            rows.append(
                f'<tr><td><a href="/picks/{escape(pick_id)}">{escape(str(pick.get("season", "")))}</a></td>'
                f'<td>{escape(str(pick.get("round", "")))}</td>'
                f'<td>{escape(roster_names.get(roster_id, "Original franchise not confirmed"))}</td>'
                f'<td>{escape(roster_names.get(owner_id, "Owner not confirmed"))}</td>'
                f'<td><b>{price_text}</b><br><small>{basis}</small></td>'
                f'<td>{range_text} · {confidence}</td><td>{exact}</td></tr>'
            )

        grouped_picks = "".join(
            f'<section class="pick-round-group" id="rights-{i}"><h3>{escape(season)} · Round {escape(round_number)}</h3>'
            f'<div class="pick-asset-grid">{"".join(picks)}</div></section>'
            for i, ((season, round_number), picks) in enumerate(cards.items())
        )
        # The league ledger counts transferred rights, not all owned selections.
        rounds = ''.join(
            f'<a href="#rights-{i}">{escape(season)} R{escape(number)} <b>{len(items)}</b></a>'
            for i, ((season, number), items) in enumerate(cards.items())
        )
        jump = f'<nav class="club-rounds" aria-label="Current transfers by round">{rounds}</nav>' if rounds else ''
        body = (
            '<section class="club-ledger">' + jump +
            '<p>Current traded picks are separate from past transfers. Your full owned inventory is in My Team draft capital.</p><h2>Current traded picks</h2>'
            + (grouped_picks or '<div class="ds-empty"><b>No current traded picks are established here.</b>View My Team for supported owned picks.</div>')
            + ('<details class="cx-evidence"><summary>Past or unconfirmed pick transfers · ' + str(len(historical_cards)) + '</summary><p>These recorded transfers do not establish a currently tradable pick. Open its history to check conversion and ownership.</p><div class="pick-asset-grid">' + ''.join(historical_cards) + '</div></details>' if historical_cards else '')
            + '<details class="technical-details"><summary>Compare all pick evidence</summary><div class="card ds-table-wrap"><table><thead>'
            '<tr><th>Season</th><th>Round</th><th>Original Team</th>'
            '<th>Current Owner</th><th>Market price</th><th>Projected range / confidence</th><th>Exact slot</th></tr></thead><tbody>'
            + "".join(rows)
            + "</tbody></table></div></details></section>"
        )
        return page("Draft Picks", body)

    return router
