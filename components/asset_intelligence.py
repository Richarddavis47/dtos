"""Server-rendered Asset Intelligence dossier components."""
from __future__ import annotations

from html import escape

from src.ui import player_summary, recommendation_panel
from src.ui.intelligence_presentation import exact_rank
from src.ui.market_facts import market_fact_html
from src.ui.trading_ease import trading_ease
from src.ui.player_actions import player_action, player_actions_html
from src.ui.player_dossier_text import evidence_text, outlook_text, recommendation_text, strengths_text, weaknesses_text
from src.core.player_ownership import PlayerOwnershipIndex

from src.core.asset_intelligence import AssetEvaluation, PlayerReport

ASSET_CSS = """
<style>
.ai-header-grid{display:grid;gap:12px;align-items:start}.ai-header-grid>*{min-width:0}
@media(min-width:761px){.ai-header-grid:has(#player-weekly-projections){grid-template-columns:minmax(0,1fr) minmax(0,1fr)}}
.ai-context{display:block;border:0;border-left:3px solid var(--accent);border-radius:0 12px 12px 0;padding:16px}
.ai-context .ds-actions{justify-content:flex-start}.ai-context form{display:grid;gap:8px}
.ai-player-identity{margin:8px 0}.ai-player-identity .player-portrait,.ai-player-identity .player-headshot,.ai-player-identity .player-headshot-fallback{width:64px;height:64px;flex-basis:64px;border-radius:12px}
.ai-player-identity .player-summary-copy b{font-size:26px;line-height:1.2;overflow-wrap:anywhere}.ai-player-identity .player-summary-copy span{font-size:14px}
.ai-summary-market{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;margin:12px 0}.ai-summary-market strong{font-size:24px;color:var(--blue);font-variant-numeric:tabular-nums}.ai-summary-market[data-availability=unavailable] strong{font-size:15px;color:var(--text-secondary)}.ai-summary-market small{color:var(--text-secondary)}
.ai-takeaway{font-size:18px;line-height:1.4;margin:12px 0}.ai-summary-limit{border-left:2px solid var(--warning);padding-left:10px;line-height:1.5}.ai-context form{grid-template-columns:auto minmax(0,1fr);align-items:center;margin-top:12px}.ai-context form select{width:100%;min-width:0}
.ai-values{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:12px;margin:20px 0}
.ai-value{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius-md);padding:16px}
.ai-value>b{font-size:30px;color:var(--blue);display:block;margin:8px 0;overflow-wrap:normal;word-break:normal}
.ai-value span{font-size:13px;color:var(--text-secondary)}.ai-value small{display:block;color:var(--muted);margin:6px 0}
.ai-sections{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px;margin:20px 0;align-items:start}
.ai-card{background:transparent;border:0;border-top:1px solid var(--border);border-radius:0;padding:16px 0;min-width:0;overflow-wrap:anywhere}
.ai-card h3{margin:0 0 12px;font-size:19px}.ai-card ul{padding-left:20px;margin:8px 0}.ai-card li{margin:8px 0;color:var(--text-secondary)}
.ai-evidence summary{cursor:pointer;color:var(--text-secondary);font-size:14px;min-height:44px;display:list-item;align-content:center;list-style:disclosure-closed inside}.ai-evidence[open]>summary{list-style-type:disclosure-open}
.ai-evidence li{margin-bottom:8px}.ai-recommendation{border-color:#365334}.ai-priority{font-size:12px;color:var(--gold)}
@media(max-width:760px){.ai-context{padding:12px}.ai-sections{grid-template-columns:1fr;gap:0}.ai-player-identity .player-summary-copy b{font-size:24px}.ai-context form{grid-template-columns:1fr;gap:4px}}
</style>
"""


def _number(value, *, signed=False, gap="No score published") -> str:
    if value is None:
        return gap
    return f"{value:+.2f}" if signed else str(value)


def _evidence_rows(evidence, previous):
    if previous is None:
        return evidence
    from dataclasses import replace
    from src.core.player_value_projection.sleeper_actuals import actual_display
    value = previous.get('points_per_observation')
    detail = (f'{actual_display(value)} across {previous["scored_observation_count"]} retained Sleeper scores'
              if value is not None else previous['reason'])
    label = f'{previous["season"]} season average' if previous.get('season') else 'Previous season'
    return tuple(replace(item, factor=label, observed_value=detail, available=value is not None)
                 if item.factor == 'Previous Season Average' else item for item in evidence)


def _evidence(evaluation: AssetEvaluation, *, previous=None) -> str:
    rows = "".join(
        f"<li><b>{escape('Scoring history' if item.factor == 'Canonical production' else item.factor)}:</b> {escape(item.observed_value)} — {escape(evidence_text(item.explanation))} <small>Source: {escape('League scoring records' if item.factor == 'Canonical production' else item.source)}</small></li>"
        for item in _evidence_rows(evaluation.evidence, previous)
    )
    limits = "".join(f"<li>{escape(item)}</li>" for item in evaluation.limitations)
    return f'<details class="ai-evidence"><summary>Supporting Evidence</summary><ul>{rows}</ul>{f"<b>Limitations</b><ul>{limits}</ul>" if limits else ""}</details>'


def _scoped_rank_summary(scoped_ranks: dict) -> str:
    """Label global/league comparisons explicitly; never promote a roster rank."""
    lines = []
    for key, label in (("global_intrinsic", "Global DTOS intrinsic dynasty"),
                       ("global_market", "Global provider Market (full player catalog)"),
                       ("league_adjusted", "League-adjusted dynasty")):
        pair = scoped_ranks.get(key) or {}
        overall = pair.get("overall") or {}
        positional = pair.get("position") or {}
        rank = exact_rank(overall.get("rank"))
        position_rank = exact_rank(positional.get("rank"))
        if not pair:
            reason = ('No compatible full-catalog Market ranking is prepared for this snapshot.'
                      if key == 'global_market' else 'No supported ranking is published for this measure.')
            lines.append(f'<p><b>{escape(label)}:</b> {escape(reason)}</p>')
            continue
        parts = [f'{rank} overall' if rank.startswith('#') else 'Overall rank unavailable because this sample does not support it']
        parts.append(f"{positional.get('position') or 'Position'} {position_rank}" if position_rank.startswith('#')
                     else 'Position rank unavailable because this sample does not support it')
        count = overall.get('ranked_count')
        parts.append(f'{count} ranked players' if count is not None else 'Ranked-universe coverage unavailable')
        display = ' · '.join(parts)
        lines.append(f"<p><b>{escape(label)}:</b> {escape(display)}</p>")
    return "".join(lines)


def player_dossier(report: PlayerReport, selected_team: dict, teams: list[dict], *,
                   weekly_projection_html: str | None = None, ownership: dict | None = None,
                   market_position: dict | None = None, global_market_rank: dict | None = None, previous=None,
                   has_outlook=False, history=None, studio=None, origin=None) -> str:
    profile = report.profile
    options = "".join(
        f'<option value="{int(team.get("roster_id") or 0)}" {"selected" if int(team.get("roster_id") or 0) == int(selected_team.get("roster_id") or 0) else ""}>{escape(str(team.get("verified_franchise_name") or team.get("team_name") or team.get("owner")))}</option>'
        for team in teams
    )
    values = "".join(
        f'<article class="ai-value"><span>{escape(value.name)}</span>'
        f'<b data-score-state="{"missing" if value.score is None else "reported"}">{_number(value.score, gap="No score")}</b>'
        f'<small>Scale 0–{value.scale_maximum} · {value.confidence}% {"evidence confidence" if value is report.core_values.market else "confidence"}</small>'
        f'{market_fact_html(report.market_fact) if value is report.core_values.market else ""}{_evidence(value, previous=previous)}</article>'
        for value in (report.core_values.market, report.core_values.dynasty, report.core_values.redraft, report.core_values.team_fit)
    )
    snapshot = (("Asset Tier", report.archetypes[0]), ("Position", profile.position), ("NFL Team", profile.nfl_team), ("Age", str(profile.age or "Sleeper metadata does not provide age.")), ("Experience", str(profile.experience if profile.experience is not None else "Sleeper metadata does not provide NFL experience.")), ("Contract", profile.contract_status if profile.contract_status != "Unavailable" else "No supported provider supplies contract data."), ("Injury", profile.injury_status), ("Bye", profile.bye_week if profile.bye_week != "Unavailable" else "Bye week not confirmed; check the NFL schedule."))
    snapshot_html = "".join(f"<li><b>{escape(label)}:</b> {escape(value)}</li>" for label, value in snapshot)
    strengths = "".join(f"<li>{escape(item)}</li>" for item in strengths_text(report))
    weaknesses = "".join(f"<li>{escape(item)}</li>" for item in weaknesses_text(report))
    # Reuse the existing qualified recommendation and concern; no new evaluation.
    takeaway = recommendation_text(report.recommendation)
    if report.recommendation.summary == "No supported aggregate justifies a Buy/Sell posture.":
        takeaway = ("See Player outlook for the Market signal and what it means for your team." if has_outlook else "Review the current projection, results and price before deciding whether to trade.")
    concern = weaknesses_text(report)[0]
    nfl_team_label = "NFL team not listed" if profile.nfl_team in {"Free Agent", "Unknown"} else profile.nfl_team
    market_availability = 'unavailable' if report.core_values.market.score is None else 'available'
    market_value = (str(report.core_values.market.score) if market_availability == 'available' else
                    'No supported Neutral Market price')
    market_rank = ''
    if market_position:
        rank = market_position.get('rank')
        text = (f'{rank} among {market_position["priced"]} priced players at this position on league rosters'
                if rank else market_position['reason'])
        market_rank = '<p class="ai-market-position"><b>League rostered Neutral Market rank</b> · ' + escape(text) + '</p>'
    risk_evidence = "".join(f"<li><b>{escape('Scoring history' if item.factor == 'Canonical production' else item.factor)}:</b> {escape(item.observed_value)} — {escape(evidence_text(item.explanation))}</li>" for item in _evidence_rows(report.risk.evidence, previous))
    supported_opportunity = [(label, value) for label, value in report.opportunity.items() if value.score is not None]
    opportunity = "".join(f"<li><b>{escape(label)}:</b> {_number(value.score)} — {escape(outlook_text(value.summary))}</li>" for label, value in supported_opportunity)
    forecast_limits = tuple(dict.fromkeys(outlook_text(value.summary) for value in report.opportunity.values() if value.score is None))
    forecast_html = ('<details class="ai-evidence"><summary>Forecast limits</summary><p>DTOS does not publish unsupported season or multi-year forecasts.</p><ul>' + ''.join('<li>' + escape(item) + '</li>' for item in forecast_limits) + '</ul></details>') if forecast_limits else ''
    recommendation_evidence = tuple(f"{item.factor}: {item.observed_value} — {evidence_text(item.explanation)}" for item in _evidence_rows(report.recommendation.evidence, previous))
    active_roster_id = int(selected_team.get("roster_id") or 0)
    player_id = str(profile.player_id)
    ownership = ownership or PlayerOwnershipIndex({"teams": teams, "players": {player_id: profile}}).resolve(player_id, active_roster_id)
    trade_action, trade_href = player_action(ownership, player_id, active_roster_id)
    actions_html = player_actions_html(ownership, player_id, active_roster_id)
    impact_text = ("Review the available evidence before deciding whether to acquire or move this player."
                   if report.core_values.team_fit.score is None else
                   "Compare this player's assessed team fit with the price and any lineup or depth tradeoff.")
    primary_recommendation = recommendation_panel(title=report.recommendation.action, recommendation=takeaway if has_outlook else recommendation_text(report.recommendation), confidence=report.recommendation.confidence, primary_reason=recommendation_evidence[0] if recommendation_evidence else report.executive_summary, evidence=recommendation_evidence, expected_impact=impact_text, action_label=trade_action, action_href=trade_href, limitations=tuple(report.risk.limitations))
    value = report.value_profile
    integrated = _scoped_rank_summary({'global_market': global_market_rank}) if value is None and global_market_rank else ""
    if value is None:
        integrated += trading_ease(None, history)
    if value is not None:
        card = value.intelligence_card
        market_range = f"{value.market_range[0]:.0f}–{value.market_range[1]:.0f}" if value.market_range else "No enabled market provider returned a value."
        projection = value.projection
        production = next((window.fantasy_points for window in value.production.windows if window.label == "Season Average"), None)
        providers = ", ".join(f"{item.provider}: raw {item.raw_value:g} → {item.normalized_value}/1000" for item in card.provider_evidence) if card and card.provider_evidence else "No calibrated provider evidence."
        calibration_state = card.calibration_status.value if card else 'insufficient_data'
        calibration = {
            'calibrated': 'Price sources could be compared',
            'partially_calibrated': 'Price comparison uses limited sources',
            'insufficient_data': 'Too little price evidence to compare sources',
        }.get(calibration_state, 'Price comparison status not verified')
        if card and card.market_value is not None:
            calibration += f' · {card.confidence_score}% evidence confidence'
        warning = "" if card and card.calibration_status.value == "calibrated" else "Experimental — market calibration incomplete."
        weekly_outlook = '' if weekly_projection_html is not None else f'''<article class="ai-card"><h3>Weekly Outlook · {escape(projection.status.value)}</h3><ul><li><b>Projection:</b> {_number(projection.projected_points)}</li><li><b>Floor / Median / Ceiling:</b> {_number(projection.floor)} / {_number(projection.median)} / {_number(projection.ceiling)}</li><li><b>Role:</b> {escape(value.lineup.role)}</li><li><b>Above Replacement:</b> {_number(value.lineup.points_above_replacement, signed=True)}</li><li><b>Above Current Starter:</b> {_number(value.lineup.points_above_current_starter, signed=True)}</li><li><b>Source:</b> {escape(projection.source)}</li></ul></article>'''
        scoped = value.positional.scoped_ranks
        if market_position is not None:
            scoped = {**scoped, "global_market": global_market_rank}
        production_reason = (value.production.limitations[0] if value.production.limitations
                             else 'No matching completed-week scores are ready for this player.')
        production_average = _number(production, gap=escape(production_reason))
        trend = (escape(value.production.trend) if value.production.trend not in (None, '', 'Unavailable')
                 else 'Needs comparable scoring periods.')
        integrated = f'''<p class="muted"><b>Price comparison:</b> {calibration}. {escape(warning)}</p><section class="ai-sections"><article class="ai-card"><h3>Independent Evidence · Market price 0–1000</h3><ul><li><b>DTOS Intrinsic:</b> {_number(value.dtos_dynasty.value)}</li><li><b>Market Consensus:</b> {_number(value.market_consensus.value, gap="No compatible Market quote")}</li><li><b>Normalized Market Range:</b> {escape(market_range)}</li><li><b>Canonical Value Gap:</b> {_number(value.value_gap, gap="Requires a Market price and a validated DTOS value")}</li><li><b>Win-Now / Rebuild:</b> {_number(value.contender.value)} / {_number(value.rebuilder.value)}</li><li><b>Posture:</b> {escape(value.market_posture)}</li><li><b>Provider Evidence:</b> {escape(providers)}</li></ul>{trading_ease(value.trade_liquidity.value, history)}</article>{weekly_outlook}<article class="ai-card"><h3>Production</h3><ul><li><b>Season Average:</b> {production_average}</li><li><b>Consistency:</b> {_number(value.production.consistency, gap="Needs more comparable games")}</li><li><b>Trend:</b> {trend}</li><li><b>Status:</b> {escape(value.production.status.value)}</li></ul></article><article class="ai-card"><h3>Positional Context</h3>{_scoped_rank_summary(scoped)}<ul><li><b>Roster Dynasty Position Rank:</b> {value.positional.dynasty_rank if value.positional.dynasty_rank is not None else "No supported roster dynasty rank is published"}</li><li><b>Roster Weekly Position Rank:</b> {value.positional.weekly_rank if value.positional.weekly_rank is not None else "No verified weekly rank for this player on the selected roster"}</li><li><b>Tier:</b> {escape(value.positional.tier)}</li><li><b>Scarcity:</b> {_number(value.positional.scarcity)}</li><li><b>Replacement Gap:</b> {_number(value.positional.replacement_gap, signed=True)}</li></ul><details class="ai-evidence"><summary>Supporting Evidence</summary><ul>{"".join(f"<li>{escape(item)}</li>" for item in value.evidence)}</ul></details></article></section>'''
    guidance = escape(takeaway)
    if studio is not None and has_outlook:
        guidance = guidance.replace("Player outlook", f'<a href="#op-{escape(player_id)}">Player outlook</a>', 1)
    decision = (f'<p class="ai-takeaway">{guidance}</p>'
                f'<p class="ai-summary-limit"><b>Concern or uncertainty:</b> {escape(concern)}</p>')
    scope = (f'<form method="get"><label for="front_office">Viewing for</label>'
             f'<select id="front_office" name="front_office" onchange="this.form.submit()">{options}</select></form>')
    if studio is not None:
        from src.ui import player_studio
        # Keep the qualified decision in the first player panel. Statistics and
        # their disclosure controls follow it. This is the only identity block.
        summary = player_studio.STYLES + player_studio.overview(studio, origin or {}, ownership, decision)
        header = f'<section class="card ai-context" aria-label="Ownership and fit">{actions_html}{market_rank}{scope}</section>'
        followup = ""
    else:
        summary = ""
        header = f"""
<section class="card ai-context" aria-label="Player details">
<div class="ai-player-identity">{player_summary(player_id=player_id, name=profile.name, position=profile.position, nfl_team=nfl_team_label)}</div>
{actions_html}
<div class="ai-summary-market" data-availability="{market_availability}"><b>Market:</b> <strong>{escape(market_value)}</strong><small>Neutral Market value</small></div>
{market_rank}
</section>"""
        followup = f'<section class="card ai-context" aria-label="Player decision summary">{decision}{scope}</section>'
    return f"""
{ASSET_CSS}{summary}
<div class="ai-header-grid">
{header}
{weekly_projection_html or ""}
</div>{followup}
<details class="ai-evidence" id="player-value-evidence"><summary>Valuation, fit and source evidence</summary>{primary_recommendation}<section class="ai-values">{values}</section>{integrated}</details>
<details class="ai-evidence cx-evidence"><summary>Player strengths, risks and context</summary><section class="ai-sections"><article class="ai-card"><h3>Supported strengths</h3><ul>{strengths}</ul></article><article class="ai-card"><h3>Risks and uncertainty</h3><ul>{weaknesses}</ul></article>{f'<article class="ai-card"><h3>Supported outlook</h3><ul>{opportunity}</ul></article>' if opportunity else ""}<article class="ai-card"><details class="ai-evidence"><summary>Player Snapshot</summary><p>{escape(report.executive_summary)}</p><ul>{snapshot_html}</ul><p><b>Archetypes:</b> {escape(", ".join(report.archetypes))}</p></details></article><article class="ai-card"><h3>Risk assessment · {escape(report.risk.level)} ({report.risk.score}/100)</h3><details class="ai-evidence"><summary>Supporting Evidence</summary><ul>{risk_evidence}</ul></details></article></section>{forecast_html}</details>
"""
