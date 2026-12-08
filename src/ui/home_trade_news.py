"""Compact completed-trade cards; current Market is not a historical grade."""

from html import escape
from datetime import datetime
from src.ui import player_summary
from src.ui.market_facts import market_quote_clock_text
from urllib.parse import quote, urlencode


def _safe(value):
    return escape(str(value))


def _evaluation(side):
    received, sent = side["received"], side["sent"]
    positions = sorted(
        {
            a["position"]
            for a in received
            if a["kind"] == "player" and a.get("position") not in {None, "—"}
        }
    )
    picks = [a for a in received if a["kind"] == "pick"]
    facts = []
    if positions:
        facts.append(
            "Adds player options at "
            + ", ".join(positions)
            + "; this alone does not establish improved starter quality or reliable depth."
        )
    if picks:
        facts.append(
            "Adds "
            + ", ".join(a["label"] for a in picks)
            + ". Future capital is not a guaranteed draft slot or production."
        )
    if sent:
        facts.append("Cost: gives up " + ", ".join(a["label"] for a in sent) + ".")
    return (
        "<p><b>"
        + _safe(side["name"])
        + "</b>: "
        + _safe(" ".join(facts) or "Supported strategic interpretation unavailable.")
        + "</p>"
    )


def _market_edge(card):
    sides = card["sides"]
    if len(sides) != 2:
        reason = "A two-sided comparison needs exactly two franchises."
    elif card["consideration_partial"]:
        reason = "Some assets or their trade direction could not be verified."
    elif card["has_faab"]:
        reason = "This trade includes waiver budget, which has no comparable Market value."
    elif not all(side["received"] for side in sides):
        reason = "A received package could not be established for both franchises."
    elif not card["complete"]:
        reason = "One or more assets lack comparable Market values in the current snapshot."
    elif not card.get("valuation_at"):
        reason = "The date of the current Market valuation could not be verified."
    else:
        reason = None
    if reason:
        return ('<p class="news-advantage"><b>Current Market edge unavailable.</b> '
                + _safe(reason) + '</p>')

    left, right = sides
    a, b = left["total"], right["total"]
    gap = abs(a - b)
    share = a / (a + b) * 100 if a + b else 50
    favored = "left" if a > b else "right" if b > a else "even"
    name = left["name"] if a > b else right["name"]
    verdict = f"{name} received {gap:g} more Market points" if gap else "Even · equal Market totals"
    return (f'<div class="news-edge" data-edge="{favored}">'
            '<p class="news-market-label">Current Market edge</p>'
            f'<div class="news-bar" aria-hidden="true" style="--share:{share:.3f}%"><span></span></div>'
            f'<p class="news-advantage"><b>{_safe(verdict)}</b></p></div>')


def render_news(model, *, viewer=None, compact=False):
    cards = []
    for card in model["cards"]:
        sides, complete_sides = [], []
        large = card["asset_count"] > 4
        for side in card["sides"]:
            assets = []
            for asset in side["received"]:
                kind = asset["kind"]
                if kind == "player":
                    url = "/players/" + quote(asset["player_id"], safe="")
                elif kind == "pick":
                    url = "/picks/" + quote(asset["canonical_pick_id"], safe="")
                else:
                    url = None
                if url:
                    url += "?" + urlencode({"from_trade": card["id"]})
                name = (
                    '<a href="'
                    + escape(url, quote=True)
                    + '" title="'
                    + escape(asset["label"], quote=True)
                    + '">'
                    + (
                        _safe(
                            asset["label"]
                            .replace("Round ", "R")
                            .replace(" · originally ", " · ")
                        )
                        if kind == "pick"
                        else _safe(asset["label"])
                    )
                    + "</a>"
                    if url
                    else _safe(asset["label"])
                )
                if kind == "player":
                    identity = player_summary(
                        player_id=asset["player_id"],
                        name=asset["label"],
                        position=asset.get("position"),
                        nfl_team=asset.get("nfl_team")
                        if asset.get("nfl_team") != "FA"
                        else None,
                        context=str(asset["value"])
                        if asset["value"] is not None
                        else "Unpriced",
                    )
                    name = (
                        '<a class="news-player" href="'
                        + escape(url, quote=True)
                        + '">'
                        + identity
                        + "</a>"
                    )
                value = (
                    "FAAB · not Market priced"
                    if kind == "faab"
                    else (
                        str(asset["value"]) + " Market"
                        if asset["value"] is not None
                        else "Market unavailable"
                    )
                )
                assets.append(
                    '<li data-news-asset="'
                    + escape(asset["identity"], quote=True)
                    + '"><span>'
                    + name
                    + "</span>"
                    + (
                        "<small>" + _safe(value) + "</small>"
                        if kind != "player"
                        else ""
                    )
                    + "</li>"
                )
            complete_sides.append(
                '<section class="news-full-side"><h3>'
                + _safe(side["name"])
                + '</h3><p class="news-received">Received · '
                + str(len(assets))
                + " items</p><ul>"
                + ("".join(assets) or "<li>No received assets established.</li>")
                + "</ul></section>"
            )
            preview = assets[:1] if large else assets
            remaining = len(assets) - len(preview)
            total = (
                _safe(side["total"])
                if side["total"] is not None
                else "Individual prices only"
                if side["known_total"] is None
                else _safe(side["known_total"]) + " known · incomplete"
                if side["known_count"]
                else "Unavailable"
            )
            you = " · You" if str(viewer) == side["roster_id"] else ""
            sides.append(
                '<section class="news-side"><h3>'
                + _safe(side["name"] + you)
                + '</h3><p class="news-received">Received</p><ul>'
                + ("".join(preview) or "<li>No received assets established.</li>")
                + (
                    '<li class="news-remaining">+ '
                    + str(remaining)
                    + " more received · expand Complete Assets</li>"
                    if remaining
                    else ""
                )
                + '</ul><p class="news-total">'
                + total
                + " <small>Market points</small></p></section>"
            )
        complete_assets = (
            '<details class="news-complete-assets"><summary>Complete Assets · '
            + str(card["asset_count"])
            + ' items</summary><div class="news-sides">'
            + "".join(complete_sides)
            + "</div></details>"
            if large
            else ""
        )
        material = card["price_qualifications"]
        brief = []
        if any("Retained fallback" in q for q in material):
            brief.append("Retained fallback")
        freshness = [q for q in material if q.startswith("Source freshness:")]
        if freshness:
            brief.append(
                " / ".join(
                    dict.fromkeys(
                        q.removeprefix("Source freshness: ").replace(
                            "unknown", "Provider update time unknown"
                        )
                        for q in freshness
                    )
                )
            )
        if not brief and material:
            brief.append("Qualified source evidence")
        qualifications = (
            '<p class="news-qualification">' + _safe(" · ".join(brief)) + "</p>"
            if brief
            else ""
        )
        pricing_details = []
        quote_clocks = {}
        for side in card["sides"]:
            for asset in side["received"]:
                if asset["kind"] == "faab":
                    continue
                evidence = asset.get("evidence") or {}
                times = evidence.get("source_times") or []
                if asset["kind"] == "pick":
                    q = evidence.get("quote") or {}
                    times = (
                        [
                            {
                                "provider": q.get("provider"),
                                "source_updated_at": q.get("source_updated_at"),
                                "retrieved_at": q.get("retrieved_at"),
                            }
                        ]
                        if q
                        else []
                    )
                details = ["<b>" + _safe(asset["label"]) + "</b>"]
                details += [_safe(q) for q in asset.get("qualifications", [])]
                details += [
                    "Freshness: "
                    + _safe(
                        evidence.get("freshness")
                        or evidence.get("freshness_basis")
                        or "unavailable"
                    )
                ]
                if evidence.get("fallback"):
                    details.append("Retrieval mode: cached_fallback")
                for t in times:
                    provider = t.get("provider")
                    status = (
                        ((evidence.get("quote") or {}).get("retrieval_mode") or "")
                        if asset["kind"] == "pick"
                        else ""
                    )
                    source = t.get("source_updated_at")
                    retrieved = t.get("retrieved_at")
                    label = market_quote_clock_text(source, retrieved)
                    if provider and (source or retrieved):
                        quote_clocks.setdefault(provider, set()).add(label)
                    details.append(
                        _safe(provider or "Provider unavailable")
                        + " · " + _safe(label)
                        + " · Provider update timestamp: " + _safe(source or "Not recorded")
                        + " · Retrieval timestamp: " + _safe(retrieved or "Not recorded")
                        + (" · " + _safe(status) if status else "")
                    )
                if asset["kind"] == "pick":
                    q = evidence.get("quote") or {}
                    ref = q.get("normalization_reference") or {}
                    details.append(
                        "Context: "
                        + _safe(q.get("market_format") or "unavailable")
                        + " · Units: "
                        + _safe(q.get("value_scale") or "provider native")
                        + " · Normalization: "
                        + _safe(ref.get("version") or "unavailable")
                    )
                else:
                    for context in evidence.get("comparison_context") or []:
                        ref = context.get("normalization_reference") or {}
                        details.append(
                            _safe(context.get("provider"))
                            + " · Canonical 0–1000 comparison points"
                            + " · Format: "
                            + _safe(context.get("format") or "unavailable")
                            + " · Format details: "
                            + _safe(context.get("format_details") or "unavailable")
                            + " · Normalization: "
                            + _safe(ref.get("version") or "unavailable")
                            + " · Provider generation: <code>"
                            + _safe(ref.get("generation") or "unavailable")
                            + "</code>"
                            + " · Retrieval mode: "
                            + _safe(context.get("retrieval_mode") or "unavailable")
                        )
                details.append(
                    "Comparison: "
                    + (
                        "admitted canonical points"
                        if asset["comparable"]
                        else "unavailable/incompatible; any individual observation is qualified"
                    )
                )
                details.append(
                    "Asset source generation: <code>"
                    + _safe(
                        evidence.get("generation")
                        or evidence.get("normalization_generation")
                        or "unavailable"
                    )
                    + "</code>"
                )
                pricing_details.append("<li>" + "<br>".join(details) + "</li>")
        comparison = ""
        if len(card["sides"]) == 2 and card["complete"]:
            a, b = card["sides"]
            gap = abs(a["total"] - b["total"])
            favored = a if a["total"] > b["total"] else b
            label = (
                f"{favored['name']} received {gap} more current Market points."
                if gap
                else "Equal current Market totals."
            )
            total = a["total"] + b["total"]
            left = a["total"] / total * 100 if total else 50
            ca, cb = (
                ("news-green", "news-red")
                if a["total"] > b["total"]
                else ("news-red", "news-green")
                if gap
                else ("news-neutral", "news-neutral")
            )
            comparison = (
                '<p class="news-advantage">'
                + _safe(label)
                + '</p><div class="news-bar" role="img" aria-label="'
                + escape(label, quote=True)
                + '"><span class="'
                + ca
                + '" style="width:'
                + f"{left:.3f}"
                + '%"></span><span class="'
                + cb
                + '" style="width:'
                + f"{100 - left:.3f}"
                + '%"></span></div>'
            )
        elif len(card["sides"]) > 2:
            comparison = '<p class="muted">Multi-franchise trade · no two-sided advantage assigned.</p>'
        else:
            comparison = '<p class="muted">Incomplete or incompatible prices · Market advantage unavailable.</p>'
        if card["has_faab"]:
            comparison += '<p class="muted">FAAB is separate consideration; these player/pick totals do not price the entire exchange.</p>'
        partial = (
            '<p class="muted">Some original consideration has unresolved direction or identity. Open source details; no complete comparison is claimed.</p>'
            if card["consideration_partial"]
            else ""
        )
        date = datetime.fromisoformat(card["completed_at"]).strftime("%b %d")
        trade_url = "/trades/history/" + quote(card["id"], safe="") + "?from_home=1"
        heading = ''
        if compact:
            teams_layout = ' news-teams-pair' if len(card["sides"]) == 2 else ''
            heading = ('<div class="news-head-teams' + teams_layout + '">'
                       + ' <span aria-hidden="true">↔</span> '.join(
                           '<b>' + _safe(side["name"] + (" · You" if str(viewer) == side["roster_id"] else "")) + '</b>'
                           for side in card["sides"])
                       + '</div>')
        opening = (
            '<article class="news-card' + (' news-card-compact' if compact else '') + '" data-news-trade="'
            + escape(card["id"], quote=True)
            + '"><header><time datetime="'
            + escape(card["completed_at"], quote=True)
            + '">'
            + _safe(date if compact else date + " · status update")
            + '</time><small class="news-completed">Completed</small></header>'
        )
        received_sides = (
            '<div class="news-sides">'
            + "".join(sides)
            + '</div>'
        )
        if compact:
            clocks = "".join(
                f'<p class="news-qualification">{_safe(provider)} · '
                f'{_safe(next(iter(labels)))}</p>'
                for provider, labels in sorted(quote_clocks.items()) if len(labels) == 1
            )
            compact_notes = ('<p>The Current Market comparison uses the latest prepared prices. '
                             'Trade-date prices and their sources are in the original trade.</p>' + clocks)
            body = (heading + _market_edge(card)
                    + '<details class="news-evaluation"><summary>Why this edge</summary>'
                    + compact_notes + partial + received_sides + complete_assets
                    + "".join(_evaluation(s) for s in card["sides"])
                    + '<p>Retained FOIS grades remain NOT REVALIDATED.</p></details>')
        else:
            body = (
                received_sides + '<p class="news-market-label">CURRENT DISPLAYED MARKET</p><p class="muted">Current values, not trade-date grades.</p>'
                + comparison + partial + qualifications + complete_assets
                + '<details class="news-evaluation"><summary>Evaluation · gains and costs</summary><p>Exchange facts using current player identities. Decision-time strategy and full current-roster fit are unavailable here; no historical motives or overall winner are inferred.</p>'
                + "".join(_evaluation(s) for s in card["sides"])
                + '<p>Market advantage, strategic fit, production while held and later outcomes are separate. Open the original trade for admitted historical evidence; retained FOIS grades remain NOT REVALIDATED.</p></details>'
            )
        stamp = card.get("valuation_at")
        snapshot_date = (f'<p>Current Market snapshot · <time datetime="{escape(stamp, quote=True)}">'
                         f'{datetime.fromisoformat(stamp).strftime("%b %d, %Y UTC")}</time></p>' if stamp else "")
        cards.append(
            opening + body + '<div class="news-footer"><a class="ds-action" href="'
            + escape(trade_url, quote=True)
            + '">Original trade →</a><details class="news-evidence"><summary>Source &amp; pricing</summary><p>'
            + _safe(card["source"])
            + "</p><p>"
            + _safe(model.get("league_name", "Selected league"))
            + "</p><p>"
            + _safe(
                card["clock_provenance"]
                + " · Observed status update: "
                + card["completed_at"]
            )
            + "</p><p>"
            + _safe(card["pricing_state"])
            + "</p>"
            + snapshot_date
            + (qualifications if compact else "")
            + "<ul>"
            + "".join(pricing_details)
            + "</ul><p>Shared current snapshot: <code>"
            + _safe(card["snapshot"])
            + "</code></p><p>Transaction: <code>"
            + _safe(card["id"])
            + "</code> · Season "
            + _safe(card["season"])
            + " · League <code>"
            + _safe(card["league_id"])
            + "</code></p></details></div></article>"
        )
    if not cards:
        cards = [
            '<p class="muted news-quiet">No completed league trades in the past seven days with supported completion-time evidence.</p>'
        ]
    limits = "".join("<p>" + _safe(s) + "</p>" for s in model["limitations"])
    title = "Recent league trades" if compact else "League Trade News"
    history = ('<a class="news-history" aria-label="Full league trade history" href="/transactions?scope=all_history&amp;type=trade&amp;status=complete">View all trades&nbsp;→</a>'
               if compact else '')
    return (
        '<section class="ux-section league-trade-news" aria-labelledby="trade-news-title"><div class="ux-section-head'
        + (' news-section-head' if compact else '') + '"><h2 id="trade-news-title">' + title
        + '</h2>' + history + '<p>Last 7 days · Biggest deals first</p></div>'
        + "".join(cards[:2])
        + (
            '<details class="news-more"><summary>More completed trades · '
            + str(len(cards) - 2)
            + "</summary>"
            + "".join(cards[2:])
            + "</details>"
            if len(cards) > 2
            else ""
        )
        + '<details class="news-evidence"><summary>Feed coverage and ordering</summary><p>'
        + _safe(model["ranking_policy"])
        + "</p><p>"
        + str(model["eligible_count"])
        + " time-qualified trades in prepared evidence · up to 6 cards, first 2 open to view; additional cards under More completed trades. No full historical archive is fetched on this page.</p><p>Time eligibility uses completed transactions’ supported status-update clocks, not creation time. Trades expire individually after 168 hours. Missing periods do not mean zero trades.</p>"
        + limits
        + "</details></section>"
    )


NEWS_CSS = """
@media(max-width:700px){.home-secondary-rail{display:none}.ux-feature:has(+.home-secondary-rail){padding:16px}.ux-feature:has(+.home-secondary-rail) h2{font-size:24px}}

.news-player{display:block}.news-player .player-summary{align-items:center;gap:6px}.news-player .player-portrait,.news-player .player-headshot,.news-player .player-headshot-fallback{width:32px;height:32px;flex-basis:32px}.news-player .player-summary-copy{min-width:0}.news-player .player-summary-copy b{font-size:14px;white-space:normal}.news-side li:has(.news-player){border:1px solid var(--line);border-radius:9px;padding:7px}.news-side li:has(.news-player)>small{padding-left:48px}.news-completed{color:var(--accent);border:1px solid var(--line);padding:3px 7px;border-radius:8px}.league-trade-news>.ux-section-head h2{color:var(--accent);font-size:17px;letter-spacing:.06em;text-transform:uppercase}

.league-trade-news{min-width:0}.news-card{background:var(--surface-elevated);border:1px solid var(--line);border-radius:12px;padding:14px;margin:10px 0;min-width:0;overflow-wrap:anywhere}.news-card header{display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;color:var(--muted);font-size:12px}.news-sides{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin-top:10px}.news-side{min-width:0}.news-side h3{font-size:15px;line-height:1.35;margin:0}.news-received{color:var(--accent);margin:4px 0;font-size:12px;font-weight:700}.news-side ul,.news-full-side ul{list-style:none;margin:0;padding:0}.news-side li,.news-full-side li{margin:6px 0;line-height:1.35}.news-side li small{display:block;color:var(--muted);font-size:12px}.news-total{font-weight:800;margin:8px 0}.news-total small{font-weight:400;color:var(--muted);font-size:12px}.news-market-label{font-size:11px;font-weight:800;letter-spacing:.05em;margin-bottom:4px}.news-card p.muted{font-size:12px;margin:4px 0}.news-advantage{font-size:13px;line-height:1.4;margin:6px 0}.news-bar{display:flex;height:9px;border-radius:6px;overflow:hidden;margin:8px 0}.news-green{background:#6ee7b7}.news-red{background:#f87171}.news-neutral{background:#64748b}.news-evaluation,.news-evidence,.news-complete-assets{font-size:13px;line-height:1.5;margin:8px 0;min-width:0}.news-evaluation summary,.news-evidence summary,.news-complete-assets>summary,.news-more>summary{cursor:pointer;min-height:44px;display:list-item;align-content:center}.news-evidence code{overflow-wrap:anywhere}.news-card .ds-action{min-height:44px;display:inline-flex;align-items:center}.news-quiet{margin:8px 0} @media(min-width:320px){.news-sides{grid-template-columns:repeat(2,minmax(0,1fr))}} @media(min-width:700px){.news-sides{grid-template-columns:repeat(auto-fit,minmax(210px,1fr))}}
"""

NEWS_CSS += """
.news-footer{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;align-items:start}.news-footer:has(details[open]){grid-template-columns:1fr}.news-footer .ds-action{font-size:13px}.news-footer summary{font-size:13px}.news-remaining{color:var(--muted);font-size:12px}.news-qualification{font-size:12px;color:var(--muted);margin:4px 0}.news-full-side{min-width:0}.news-full-side h3{font-size:15px}.news-full-side li{overflow-wrap:anywhere}.news-card .player-summary-copy small{line-height:1.3}.news-total small{display:inline}.news-card .news-market-label{margin-top:8px}.news-evaluation,.news-evidence,.news-complete-assets{margin:2px 0}.league-trade-news .news-card{padding:12px}
@media(max-width:700px){.ux-command-grid:has(.home-secondary-rail){margin-bottom:8px}.ux-feature:has(+.home-secondary-rail){padding:12px}.ux-feature:has(+.home-secondary-rail) .ux-feature-copy{margin:6px 0}.ux-feature:has(+.home-secondary-rail) .ds-home-detail{margin:0}.ux-feature:has(+.home-secondary-rail) .ux-feature-actions{margin-top:8px;gap:6px}.ux-feature:has(+.home-secondary-rail) .identity-kicker{margin:0}.ux-feature:has(+.home-secondary-rail) h2{margin:6px 0}.ux-feature:has(+.home-secondary-rail) .ds-badges{margin:4px 0}}
"""

NEWS_CSS += """
.news-head-teams{display:flex;flex-wrap:wrap;gap:3px 7px;align-items:baseline;margin:6px 0;line-height:1.3;font-size:15px}
.news-head-teams b{min-width:0;overflow-wrap:anywhere}
.news-teams-pair{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);align-items:start}
.news-teams-pair b:last-child{text-align:right}
.news-card-compact .news-edge .news-bar{position:relative;display:block;height:13px;background:#9777b1}
.news-edge .news-bar span{display:block;height:100%;width:var(--share);background:#6599d4}
.news-edge .news-bar::after{content:"";position:absolute;inset:0 auto 0 50%;border-left:2px solid var(--text);transform:translateX(-50%)}
.news-card-compact .news-market-label{margin:10px 0 0;color:var(--text-secondary);font-size:12px;letter-spacing:0}
.news-card-compact .news-advantage{font-size:14px;text-align:center;margin-bottom:5px}
.news-card-compact .news-evaluation{border-top:1px solid var(--line)}
.news-card-compact .news-evaluation summary{font-weight:650}
.league-trade-news .news-section-head{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;gap:0 8px}
.league-trade-news .news-section-head h2{font-size:20px;color:var(--text);text-transform:none;letter-spacing:0;margin:0}
.news-section-head p{grid-column:1/-1}
.news-history{display:inline-flex;align-items:center;min-height:44px;color:var(--accent);font-size:13px;font-weight:650}
"""
