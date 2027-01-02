"""One mobile/desktop workspace for all bilateral Trade Center entry paths."""
from html import escape
import json


def trade_tabs(active: int, selected: str) -> str:
    items = (
        ("calculator", "Evaluate an offer", f"/trades/calculator?front_office={active}"),
        ("find", "Find a trade", f"/trades/recommended?front_office={active}"),
        ("saved", "Saved", "/front-offices/shortlist"),
    )
    tabs = "".join(
        f'<a href="{url}"' + (' aria-current="page"' if key == selected else '') + f'>{label}</a>'
        for key, label, url in items
    )
    return f'<nav class="tw-intent-nav" aria-label="Trade purpose">{tabs}</nav>'


def trade_workspace(view: dict, workflow: str, asset_id=None, owner_roster_id=None) -> str:
    active = int(view["active_team"]["roster_id"])
    league = getattr(view.get("manager_context"), "league_id", "")
    titles = {"calculator": "Trade Calculator", "create": "Build a Trade", "trade-for": "Trade For", "shop": "Shop Asset", "recommended": "Recommended trades"}
    title = titles[workflow]
    market_origin = ''
    if view.get('market_need'):
        need = view['market_need']
        market_origin = ('<aside class="card" id="market-trade-origin" aria-label="Original Market context">'
            '<b>Opened from Market for ' + escape(need['name']) + '</b><p>'
            + escape(need['reason']) + '</p><p>This link supplies position relevance, not a trade evaluation. '
            'Market movement is not revalidated here. This note describes the original target, not later edits. '
            'Controls remain editable; explicitly run the search when ready.</p></aside>')
    elif view.get('market_need_expired'):
        market_origin = ('<aside class="card" id="market-trade-origin" role="status"><b>Market handoff needs review.</b>'
            '<p>Its need, ownership or quote evidence changed or is unavailable. No new target was applied. '
            'Existing Trade work is preserved; return to Market for current evidence. No new search or evaluation was started by this handoff.</p></aside>')
    calculator = workflow == 'calculator'
    market_editor = workflow in ('create', 'calculator')
    strategy_open = '<section class="tw-strategy-detail" aria-label="Team strategy">'
    strategy_close = '</section>'
    market_panel = '<section id="trade-balance" class="ti-market-balance" aria-live="polite" tabindex="-1"></section>'
    balance_controls = '<section id="trade-balancing" aria-label="Ways to even out the price"><h3>Ways to even out the price</h3><button id="trade-balance-offer" type="button" disabled aria-describedby="calculator-balance-status">Even out the price · preview options</button><p id="calculator-balance-status" class="tw-balance-status" role="status" aria-live="polite" aria-atomic="true"></p></section>'
    calculator_panel = (f'''<section class="tw-calculator" aria-label="Editable trade draft">
<header class="tw-draft-header"><h3>Your proposal</h3><button id="trade-clear-all" type="button" disabled>Clear All</button></header>
<div class="tw-draft-packages"><section><p class="tw-side-identity" id="tw-send-team"></p><h3>You send<span id="tw-total-sent"></span></h3><div id="calculator-sent"></div><button type="button" class="tw-add-asset" data-add-side="sent" aria-label="Add asset to send">+ Add asset</button></section>
<section><p class="tw-side-identity" id="tw-receive-team"></p><h3>You receive<span id="tw-total-received"></span></h3><div id="calculator-received"></div><button type="button" class="tw-add-asset" data-add-side="received" aria-label="Add asset to receive">+ Add asset</button></section></div>
{market_panel}<p id="trade-draft-decision" class="tw-draft-pending" hidden></p>
<div id="trade-draft-actions" class="tw-primary-actions"><button id="trade-run" class="tw-primary-action" type="button" disabled>Evaluate Trade</button><button id="calculator-protect" type="button">Protect assets</button></div>{balance_controls}</section>''' if market_editor else '')
    market_detail = '' if market_editor else f'<details class="tw-market-detail"><summary>Market Balance · acquisition-price evidence</summary>{market_panel}</details>'
    calculator_link = '' if calculator else f'<a class="ti-action" href="/trades/calculator?front_office={active}">Open this workspace in Calculator</a>'
    protect_control = '<button id="calculator-lock" type="button">Do not trade selected exact asset</button>' if market_editor else ''
    recommended_controls = '''<label for="recommendation-filter">Opportunity filter</label><select id="recommendation-filter" disabled><option value="all">All supported opportunities</option><option value="win_now">Win Now</option><option value="value">Value</option><option value="roster_fit">Roster Fit</option><option value="future">Draft Capital</option><option value="sell_high" disabled>Sell High — movement evidence unavailable</option></select><p class="muted">Filters select offer types; they do not change your strategy or valuations.</p>''' if workflow == 'recommended' else ''
    position_controls = ''
    search_protections = ''
    if workflow == 'recommended':
        options = ''.join(f'<option value="{escape(pos)}">{escape(pos)}</option>' for pos in view.get('recommended_positions', []))
        origin = 'My Team’s need evidence changed or is no longer current. No roster-need filter was applied.' if view.get('team_need_expired') else 'Choose an incoming position. Generate starts the search.'
        position_controls = (f'<section class="tw-position-filter" aria-label="Recommended Trades position">'
            f'<label for="recommendation-position">Incoming player position</label><div class="tw-position-controls"><select id="recommendation-position" aria-describedby="recommendation-position-origin" disabled><option value="">All positions</option>{options}</select>'
            '<button type="button" id="recommendation-position-clear" disabled>Clear position</button></div>'
            f'<p id="recommendation-position-origin" role="status">{escape(origin)}</p></section>')
        search_protections = '''<section class="tw-search-protections" aria-label="Recommended Trades protections">
<p>Keep owned players or exact picks out of this Recommended Trades search. Your Evaluate draft and saved preferences are unchanged. Saved Custom preferences still apply in Custom mode.</p>
<label for="recommendation-protection-asset">Owned player or exact pick</label><select id="recommendation-protection-asset" disabled><option value="">Choose an owned asset</option></select>
<button id="recommendation-protection-add" type="button" disabled>Protect selected asset</button>
</section>'''
    shop_controls = '''<details id="shop-refinements"><summary>Refine Shop results · optional</summary><section aria-label="Shop search preferences"><label for="shop-preference">Search preference (this session only)</label>
<select id="shop-preference"><option value="best_overall">Best Overall Return</option><option value="win_now">Win-Now Help</option><option value="youth_rebuild">Youth / Rebuild</option><option value="draft_capital">Draft Capital</option><option value="position_need">Position Need</option><option value="custom">Custom — protect assets</option></select>
<label for="shop-position">Position for Position Need</label><select id="shop-position" disabled><option value="QB">QB</option><option value="RB">RB</option><option value="WR">WR</option><option value="TE">TE</option></select>
<label for="shop-protected">Keep these assets out of outgoing packages</label><select id="shop-protected" multiple aria-label="Protected outgoing assets"></select>
<p class="muted">Preferences order supported returns; they do not change the trade assessment. Age is not a longevity forecast. Custom uses the protected assets selected here.</p></section></details>''' if workflow == 'shop' else ''
    partner_placeholder = 'All eligible teams' if workflow == 'shop' else 'Choose a trade partner'
    partner_help = '<p id="shop-partner-help" class="muted">Choosing a partner is optional. With All eligible teams, Shop searches eligible counterparties while keeping your outgoing asset.</p>' if workflow == 'shop' else ''
    heading = f'<div class="tw-heading"><h2>{escape(title)}</h2></div>'
    if stale := view.get('stale_search'):
        heading += f'<p role="status" id="trade-window-closed">{escape(stale)} The Calculator remains available.</p>'
    elif notice := view.get('planning_notice'):
        blocked = ' id="trade-window-closed"' if view.get('search_blocked') else ''
        heading += f'<p role="status" class="tw-planning-notice"{blocked}>{escape(notice)}</p>'
    discovery = ('<button id="trade-find" class="tw-primary-action" type="button" disabled>Generate Trades</button>' if workflow == 'recommended' else '<button id="trade-find" class="tw-primary-action" type="button" disabled>Find offers</button>' if workflow in ('shop', 'trade-for') else '')
    partner_controls = f'<div class="tw-partner-controls"><label for="trade-partner">Trade partner</label><select id="trade-partner"><option value="">{partner_placeholder}</option></select>{partner_help}</div>'
    scoped_partner = view.get('recommendation_partner')
    partner_scope = ''
    if scoped_partner:
        name = next(team['team_name'] for team in view['teams'] if int(team['roster_id']) == scoped_partner)
        partner_scope = (f'<p><b>Search only {escape(name)}</b> · '
                         f'<a href="/trades/recommended?front_office={active}">Search all teams instead</a></p>')
    strategy_controls = f'{strategy_open}<label class="tw-control-label" for="trade-strategy">Trade strategy <small class="tw-intent-help" id="trade-strategy-help">Not your saved goal</small></label><select id="trade-strategy" aria-label="Trade strategy" aria-describedby="trade-strategy-help trade-goal-guide" disabled><option value="">No goal</option><option value="WIN NOW">Win Now</option><option value="RETOOL">Retool</option><option value="REBUILD">Rebuild</option></select><details class="tw-goal-notes"><summary>Strategy guide</summary><p class="tw-intent-help" id="trade-goal-guide">Win Now prioritizes current lineup points. Retool looks to improve your roster while keeping it competitive. Rebuild prioritizes future value.</p></details>{strategy_close}'
    is_discovery = workflow in ('recommended', 'shop', 'trade-for')
    pick_options = '<label class="tw-check"><input id="trade-include-picks" type="checkbox" checked disabled>Include draft picks in this search</label><p class="muted">Turning picks off excludes exact current picks from generated packages only. It does not change your entered offer or saved preferences.</p>'
    optional_search = (shop_controls.replace('</details>', pick_options + '</details>') if workflow == 'shop' else f'<details id="trade-search-options"><summary>Search options · optional</summary>{recommended_controls}{pick_options}</details>') if is_discovery else ''
    if workflow == 'recommended':
        optional_search = (f'<details id="trade-search-options"><summary id="recommendation-protection-count">Protect assets &amp; options · none</summary>{search_protections}{recommended_controls}{pick_options}</details>'
            '<section id="recommendation-protection-selection" class="tw-search-protections" aria-label="Selected outgoing protections" hidden><ul id="recommendation-protection-list" aria-label="Temporary outgoing protections"></ul><button id="recommendation-protection-clear" type="button" hidden disabled>Clear search protections</button></section>')
    intent_nav = trade_tabs(active, 'find' if is_discovery else 'calculator')
    target_control = ('<div class="tw-target-controls"><label for="trade-target-query">Find a player or pick</label>'
                      '<input type="search" id="trade-target-query" placeholder="Name, position, or pick" autocomplete="off">'
                      '<div id="trade-target-matches" class="tw-target-matches" hidden></div>'
                      '<label for="trade-search-target">Search target</label>'
                      '<select id="trade-search-target" disabled><option value="">Choose player or pick</option></select></div>'
                      if workflow in ('shop', 'trade-for') else '')
    if is_discovery:
        strategy_controls = strategy_controls.replace('</section>', '<button id="trade-goal-reset" type="button" hidden>Use team goal</button></section>')
    intent_controls = f'<div id="trade-intent-controls" class="tw-intent-controls">{strategy_controls}{target_control}</div>{partner_scope}'
    primary = discovery
    offseason_search = (
        '<section class="tw-search-protections" aria-label="Offseason Plan protections">'
        '<button id="trade-offseason-protect" type="button" disabled>Load offseason protections for this search</button>'
        '<p id="trade-offseason-status" role="status"></p><ul id="trade-offseason-list" hidden></ul></section>'
        if is_discovery and view.get("offseason_search") else ""
    )
    next_ideas = '<button id="recommendation-refresh" type="button" disabled hidden aria-describedby="recommendation-status">Show Next 5</button>' if workflow == 'recommended' else ''
    tray = '<div id="trade-tray" class="tw-tray" hidden><span id="trade-tray-text"></span><button id="trade-tray-view" type="button">View Trade</button></div>'
    adjustments = "".join(
        f'<button type="button" data-adjust="{escape(label.lower(), quote=True)}">{label}</button>'
        for label in (
            "Keep this player", "Do not trade this pick", "Replace this asset",
            "Use WRs instead", "Use RBs instead", "Use picks instead", "Add a pick",
            "Get another player back", "Make it cheaper", "Make it younger",
            "Make it more win-now", "Expand the trade",
            "Make this trade work", "Alternative construction", "Alternative target",
        )
    )
    return f'''<link rel="stylesheet" href="/static/css/trade_workspace.css">
{market_origin}
<section id="trade-builder" class="card tw-workspace tw-studio" data-trade-workflow="{workflow}" data-front-office="{active}" data-league="{escape(league, quote=True)}" data-preload-asset="{escape(str(asset_id or ''), quote=True)}" data-owner-roster="{int(owner_roster_id or 0)}" data-recommendation-partner="{int(scoped_partner or 0)}" data-team-need="{escape(json.dumps(view.get('team_need')), quote=True)}" data-team-need-expired="{str(bool(view.get('team_need_expired'))).lower()}">
{heading}
{intent_nav}
<p id="trade-context" class="muted">Loading current league assets…</p>
<section id="trade-price-recovery" class="tw-planning-notice" aria-live="polite" hidden></section>
{"" if is_discovery else intent_controls}
{position_controls}
{optional_search}
{offseason_search}
<section id="trade-target" class="tw-target" hidden aria-label="Selected trade target"></section>
{f'<section aria-label="Search goal and target">{intent_controls}<div class="tw-primary-actions">{primary}{next_ideas}</div></section>' if is_discovery else ''}
<p id="recommendation-status" class="ds-inline-feedback" role="status" aria-live="off" aria-atomic="true">Preparing current league assets…</p>
<p id="trade-search-readiness" class="ds-inline-feedback">Search capacity will be checked when you generate or evaluate.</p>
<button id="trade-cancel" type="button" hidden>Cancel current operation</button>
<span id="trade-results-home"></span><section id="trade-result" role="status" aria-live="polite" tabindex="-1" hidden></section>
<section id="trade-comparison-tray" class="tw-comparison-tray" aria-label="Selected offers for comparison" aria-live="polite" hidden></section>
<section id="trade-comparison" class="tw-comparison" aria-labelledby="trade-comparison-heading" hidden></section>
{'<details id="recommendation-previous" hidden><summary>Earlier search · not revalidated</summary><p>Earlier offers belong to the recorded search.</p><div id="recommendation-previous-offers"></div></details>' if is_discovery else ''}
{tray}
{'<details id="trade-asset-options"><summary>Players, picks and protections · optional</summary>' if workflow == 'recommended' else ''}
{partner_controls}
{calculator_panel}
<div id="trade-board"><div class="tw-side-tabs" role="group" aria-label="Asset side"><button type="button" data-side="sent" aria-pressed="true">My assets</button><button type="button" data-side="received" aria-pressed="false">Their assets</button></div>
<div class="tw-boards"><section id="trade-sent-board"></section><section id="trade-received-board"></section></div></div>
{'</details>' if workflow == 'recommended' else ''}
<div id="trade-workspace-tools"><a href="/trades?front_office={active}" aria-label="All Trade Workflows">All workflows</a><button id="trade-start-new" type="button">Start New Trade</button><button id="trade-clear-package" type="button" hidden>Clear package · keep objective and protections</button></div>
<section id="trade-review" tabindex="-1" hidden><h3>Your proposal</h3><div class="tw-packages"><section><h4>You send</h4><div id="trade-sent-chips"></div></section><section><h4>You receive</h4><div id="trade-received-chips"></div></section></div></section>
<div class="ti-actions"><button id="trade-view" type="button">View Trade</button>{'' if market_editor else '<button id="trade-run" type="button">Evaluate Trade</button>'}<button id="trade-edit" type="button">Edit Trade</button><button id="trade-adjust" type="button">Adjust Offer / protect assets</button>{'' if workflow in ('recommended', 'shop', 'trade-for') else '<button id="trade-find" type="button" hidden>Find offers</button>'}{calculator_link}</div>
<section id="trade-assist" class="tw-protection-controls" hidden><label for="trade-instruction">How should DTOS adjust it?</label><input id="trade-instruction" maxlength="300" placeholder="Make it cheaper, or name an asset to protect"><label for="trade-constraint-asset">Exact asset to keep or replace</label><select id="trade-constraint-asset"><option value="">Choose a specific owned asset</option></select>{protect_control}<button id="trade-release-lock" type="button">Remove selected adjustment lock</button><p>Keep and replace controls apply to this exact identity. Alternatives are previews; your proposal changes only when you adopt one.</p><details><summary>More adjustment options</summary><div class="ti-actions">{adjustments}</div></details><button id="trade-apply-adjust" type="button">Preview revised offers</button><button id="trade-alternatives" type="button">Preview alternatives</button></section>
<button id="trade-build-own" type="button" {'hidden' if workflow == 'create' else ''}>Build My Own</button>
{market_detail}{balance_controls if not market_editor else ""}
<details id="trade-source-context"><summary>League and source details</summary><p id="trade-source-context-identity"></p><p><a href="/front-offices/roster-space">Plan roster space</a></p></details>
<p class="muted">Ownership is revalidated before evaluation. Market Balance is neutral market evidence, not the recommendation. DTOS evaluates proposals; it does not send trades to Sleeper.</p></section><p id="trade-operation-announcement" class="tw-announcement" role="status" aria-live="polite" aria-atomic="true"></p><script src="/static/js/eastern-time.js" defer></script><script src="/static/js/strategy_session.js" defer></script><script src="/static/js/trade_comparison.js" defer></script><script src="/static/js/trade_workspace.js" defer></script>'''
