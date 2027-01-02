"""Private shortlist reads reuse recorded evidence, with explicit writes only."""
from html import escape
import hmac
import json
import re
from urllib.parse import parse_qs, urlencode

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from components.trade_workspace import trade_tabs
from services.trade_workspace_context import workspace_binding
from src.core.accounts import trade_shortlist as saved
from src.core.request_execution import run_manager_read
from src.platform.account_context import current_account
from src.ui.customer_experience import plain_reason, readable_time, trade_verdict
from src.ui.club import portrait


def _account():
    account = current_account()
    if not account or not account.csrf_token:
        raise HTTPException(401, "Sign in to view your saved offers.")
    if not account.membership or not account.membership.roster_id:
        raise HTTPException(403, "Choose a connected league and franchise.")
    return account


def _binding(account):
    member = account.membership
    return workspace_binding(member.league_id, member.roster_id)


def _check_binding(account, supplied):
    if not isinstance(supplied, str) or not hmac.compare_digest(_binding(account), supplied):
        raise HTTPException(409, "Your league or session changed. Reopen the shortlist.")


async def _body(request):
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > saved.MAX_BYTES + 4096:
            raise HTTPException(413, "This assessment exceeds the saved-offer size limit.")
        raw.extend(chunk)
    return bytes(raw)


def _card(record, account):
    entry = record['snapshot']
    s = entry['summary']
    lineup = s.get('lineup') or {}
    delta = lineup.get('delta')
    impact = "The saved evaluation has no verified lineup change."
    if type(delta) in (int, float) and lineup.get('state') in ('supported', 'provisional'):
        qualifier = ' · needs confirmation' if lineup['state'] == 'provisional' else ''
        impact = f"Week {entry['baseline'].get('week', 'unverified')} · {delta:+.2f} projected starting-lineup points{qualifier}"
    presentation = entry['context'].get('proposal_presentation') or {}
    is_custom = s['mode'] == 'custom'

    def asset_row(a, facts):
        identifier = a['id']
        label = a['label'] if a['label'] != identifier else 'Asset name not recorded'
        fact = next((row for row in facts if row.get('asset_id') == identifier), {})
        price = fact.get('personal_value' if is_custom else 'market_value')
        display = str(price) if type(price) in (int, float) else 'Unavailable'
        pick = fact.get('kind') == 'pick' or re.fullmatch(r'(?:pick:)?[0-9]{4}[-:]R?[0-9]+[-:][0-9]+', identifier)
        image = ('<span class="tw-ticket" aria-hidden="true"></span>' if pick else
                 portrait(identifier.removeprefix('player:')))
        origin = fact.get('original_franchise_name')
        note = f'<small>Via {escape(origin)}</small>' if pick and isinstance(origin, str) and origin else ''
        return (f'<li data-asset-id="{escape(identifier)}" class="tw-saved-asset">{image}'
                f'<span>{escape(label)}{note}</span><strong>{"Custom" if is_custom else "Market"} {display}</strong></li>')

    assets = "".join(
        f'<section><h3>{title}</h3><ul>' + "".join(
            asset_row(a, presentation.get(key) or []) for a in entry['assets'][side]
        ) + "</ul></section>" for side, title, key in (
            ('sent', 'You send', 'send'), ('received', 'You receive', 'receive'))
    )
    evaluation = entry['context']['evaluation']
    plan = (evaluation.get('decision_context') or {}).get('franchise_decision') or {}
    terms = evaluation.get('offer_comparison') or {}
    title = trade_verdict(plan['headline']) if plan else terms.get('title') or trade_verdict(s['verdict'])
    advice = ''.join(f'<p>{escape(line)}</p>' for line in (
        plan.get('reason') or terms.get('reason'), plan.get('next_step') or terms.get('stop')) if line)
    mode = 'Custom DTOS' if s['mode'] == 'custom' else 'Neutral Market'
    quote = s.get('personal' if s['mode'] == 'custom' else 'neutral') or {}
    prices = "The saved evaluation has no complete price totals."
    if quote.get('availability') == 'full' and all(type(quote.get(k)) in (int, float) for k in ('sent', 'received')):
        prices = f"{quote['sent']:g} sent / {quote['received']:g} received"
    identifier = escape(record['offer_id'])
    url = "/trades/trade-for?" + urlencode(dict(front_office=account.membership.roster_id, shortlist=record['offer_id']))
    # Print the stored ISO UTC instant in Eastern time with an exact time element.
    when = record['evaluated_at']
    target = entry['target']
    label = target['label'] if target['label'] != target['id'] else 'Saved trade offer'
    return (f'<article class="card shortlist-offer"><h2>{escape(label)}</h2>'
            f'<p><strong>{escape(title)}</strong> · {escape(s["partner"])}</p>'
            f'<p>{escape(impact)}</p><p>{escape(plain_reason(s.get("cost") or "The main risk could not be verified."))}</p>'
            f'<p>Saved evaluation from <time datetime="{escape(when)}">{escape(readable_time(when))}</time></p>'
            f'<div class="tw-saved-sides">{assets}</div><p>{mode} · {escape(prices)}</p>'
            f'<p class="tw-obstacle">Partner · {escape(plain_reason(s.get("partnerReason") or "It’s unclear how this helps the other team."))}</p>'
            f'<details><summary>Original evaluation details</summary>{advice}'
            '<p>Reopen this offer for the original prices, explanations and comparison tools.</p></details>'
            f'<a class="ds-action" href="{escape(url)}">Open in Trade For comparison</a>'
            f'<form action="/front-offices/shortlist/remove" method="post">'
            f'<input type="hidden" name="csrf_token" value="{escape(account.csrf_token)}">'
            f'<input type="hidden" name="binding" value="{_binding(account)}">'
            f'<input type="hidden" name="offer_id" value="{identifier}">'
            '<button type="submit" class="ds-action">Remove saved offer</button></form></article>')


def create_trade_shortlist_router(*, store, page):
    router = APIRouter()

    async def scoped(fn, account, *args):
        try:
            return await run_manager_read(lambda: fn(store(), account, *args))
        except PermissionError as exc:
            raise HTTPException(403, "This saved offer is outside your active franchise.") from exc

    @router.get("/front-offices/shortlist", response_class=HTMLResponse)
    async def shortlist_page():
        account = _account()
        rows = await scoped(saved.read, account)
        cards = "".join(_card(row, account) for row in rows)
        return page("Trade shortlist",
                    '<link rel="stylesheet" href="/static/css/trade_workspace.css">'
                    '<section class="tw-library-page tw-studio">'
                    + trade_tabs(int(account.membership.roster_id), 'saved')
                    + '<p>Saved evaluations keep their original evidence. Open one to compare or request a fresh review.</p>'
                    '<nav class="tw-library"><a href="/front-offices">Front Office</a>'
                    '<a href="/front-offices/scenarios">Scenarios</a></nav><div class="tw-saved-grid">'
                    + (cards or '<p>No saved offers in this league.</p><a class="ds-action" href="/trades/trade-for">Find an offer to save</a>')
                    + '</div></section>')

    @router.post("/api/trade-shortlist", status_code=201)
    async def save_offer(request: Request):
        account = _account()
        try:
            body = json.loads(await _body(request))
            _check_binding(account, body["scope"]["binding"])
            identifier = await scoped(saved.save, account, body)
        except OverflowError as exc:
            raise HTTPException(409, "Your shortlist is full. Remove an offer before saving another.") from exc
        except (KeyError, TypeError, ValueError, AttributeError, RecursionError) as exc:
            raise HTTPException(422, "This completed assessment cannot be saved in the shortlist.") from exc
        return JSONResponse({"offer_id": identifier}, status_code=201, headers={"Cache-Control": "no-store, private"})

    @router.get("/api/trade-shortlist/{offer_id}")
    async def read_offer(offer_id: str):
        account = _account()
        rows = await scoped(saved.read, account, offer_id)
        if not rows:
            raise HTTPException(404, "Saved offer unavailable in this league.")
        row = rows[0]
        row["snapshot"]["scope"]["binding"] = _binding(account)
        return JSONResponse(row, headers={"Cache-Control": "no-store, private"})

    @router.post("/front-offices/shortlist/remove")
    async def remove_offer(request: Request):
        account = _account()
        body = parse_qs((await _body(request)).decode("utf-8", errors="replace"))
        _check_binding(account, body.get("binding", [None])[0])
        identifier = body.get("offer_id", [""])[0]
        if not re.fullmatch(r"[a-f0-9]{32}", identifier) or not await scoped(saved.remove, account, identifier):
            raise HTTPException(404, "Saved offer unavailable in this league.")
        return RedirectResponse("/front-offices/shortlist", status_code=303)

    return router
