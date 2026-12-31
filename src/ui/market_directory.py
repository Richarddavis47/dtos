"""Compact presentation of already prepared Market results."""

from datetime import datetime
from src.ui.customer_experience import EASTERN
from src.ui.club import portrait
from html import escape

from src.core.market_trends.models import has_comparable_movement
from src.ui.market_roster_relevance import relevance_reason
from src.ui.market_movement import price_movement


POSITIONS = (("", "All"), ("QB", "QB"), ("RB", "RB"), ("WR", "WR"), ("TE", "TE"), ("PICK", "Picks"))


def mode_links(neutral_url, personal_url):
    return (
        '<link rel="stylesheet" href="/static/css/market_directory.css">'
        '<nav class="market-mode market-mode-switch" aria-label="Valuation views">'
        f'<a class="ds-action" href="{escape(neutral_url)}" aria-current="page">Neutral Market</a>'
        f'<a class="ds-action" href="{escape(personal_url)}">My DTOS</a></nav>'
    )


def _window(trend):
    if trend.get("comparison_start_at") and trend.get("comparison_end_at"):
        try:
            start, end = (datetime.fromisoformat(trend[key].replace("Z", "+00:00"))
                          for key in ("comparison_start_at", "comparison_end_at"))
            start, end = (stamp.astimezone(EASTERN) if stamp.tzinfo else stamp for stamp in (start, end))
            return f"{start:%b} {start.day}–{end:%b} {end.day}"
        except (ValueError, TypeError, AttributeError):
            pass
    return "Dates in details"


def result_row(*, asset_id, name, metadata, price, has_price, rank, query, selected, trend,
               projection_html="", evidence_link="", player_link="", status=""):
    active = selected == asset_id
    avatar = ""
    if player_link:
        # Keep the evidence expander as the row's single primary link.
        avatar = (f'<span class="market-photo"><a href="{escape(player_link)}" '
                  f'aria-label="Open {escape(name)} profile">{portrait(asset_id[7:])}</a></span>')
    elif asset_id.startswith("pick:"):
        avatar = '<span class="market-ticket" aria-hidden="true">PICK</span>'
    badge = f'<small class="market-status">{escape(status)}</small>' if status else ''
    if has_comparable_movement(trend, asset_id):
        amount = trend["magnitude"]
        change = f"{amount:+,.2f}".rstrip("0").rstrip(".") if amount else "0"
        comparison_label = 'Saved · ' if trend.get('comparison_scope') == 'history_only' else ''
        movement = f'<b class="market-change-{("up" if amount > 0 else "down" if amount < 0 else "flat")}">{change}</b><small>{comparison_label}{escape(_window(trend))}</small>'
    else:
        movement = '<small class="market-visually-hidden">No change data</small><b aria-hidden="true">—</b>'
    href = f'/market?{escape(query)}' + ("#market-open-row" if not active else "#market-results")
    focus = ' id="market-open-row"' if active else ''
    active_evidence = (
        f'<div class="market-row-detail" id="market-row-detail">'
        f'<!--market-active-relevance-->{projection_html}{evidence_link}</div>' if active else ''
    )
    return (
        f'<article class="market-result" data-asset-id="{escape(asset_id)}"{focus}>{avatar}'
        f'<a class="market-asset market-row" href="{href}" '
        f'aria-expanded="{str(active).lower()}"{" aria-controls=\"market-row-detail\"" if active else ""}>'
        f'<span class="market-row-name"><b>{escape(name)}</b><small>{escape(metadata)}</small>{badge}'
        f'<span class="market-rank market-visually-hidden">Result #{rank}</span></span>'
        f'<span class="market-row-price" data-availability="{str(has_price).lower()}">'
        f'<span class="market-visually-hidden">Value: </span>{escape(price)}</span>'
        f'<span class="market-row-change"><span class="market-visually-hidden">Observed change: </span>{movement}</span>'
        '<span class="market-row-chevron" aria-hidden="true"></span></a>'
        f'{active_evidence}</article>'
    )


def row_evidence(view, ownership_reason=""):
    card = view["selected_card"]
    need = view["need"]
    if card and card["related"]:
        fit = (f"Matches your supported {need['position']} {need['kind']} need. "
               "A weekly lineup gain still needs to be checked.")
    elif need:
        fit = "This player has no confirmed fit for the roster need shown."
    else:
        fit = relevance_reason(view["reason"])
    movement = '<p>An earlier comparable Market price is missing. Open the price history for details.</p>'
    action = ""
    if card:
        trend = card["trend"]
        qualification = escape(str(trend.get("current_qualification") or ""))
        movement = (
            f'<p>{price_movement(trend, card["asset_id"])}</p>'
            '<details class="market-row-sources"><summary>Movement sources and limits</summary>'
            f'<p>{escape(card["source"])} · {escape(card["age"])}. {qualification}</p>'
            f'<p>{escape(str(trend.get("checkpoint_count", "Unknown")))} saved checkpoints. '
            'They do not establish daily prices between the dates.</p></details>'
        )
        if card["href"]:
            action = (f'<a class="ds-action primary market-trade-action" href="{escape(card["href"])}">'
                      f'Trade For {escape(card["name"])}</a>'
                      '<small>Review the editable target before you run a search.</small>')
        elif card["related"]:
            movement += '<p>A current Market price is needed to carry this asset into Trade For.</p>'
    ownership = f'<p>{escape(ownership_reason)}</p>' if ownership_reason else ""
    return (
        '<h3>Roster fit and Market movement</h3>'
        f'<p>{escape(fit)}</p>{ownership}{movement}{action}'
    )
