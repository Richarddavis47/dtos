"""DTOS Design System v2 server-rendered presentation contracts."""
from __future__ import annotations
from src.ui import customer_experience as cx

from dataclasses import dataclass
from html import escape

from .customer_experience import plain_reason, readable_time
from .badges import position_chip
from .theme import DESIGN_SYSTEM_CSS as DESIGN_SYSTEM_CSS

DESIGN_SYSTEM_VERSION = "2.1"


@dataclass(frozen=True)
class PagePresentation:
    purpose: str
    context: str
    primary_label: str
    primary_href: str
    secondary_label: str = "Home"
    secondary_href: str = "/"
    variant: str = "standard"


def _presentation(title: str) -> PagePresentation:
    normalized = title.casefold()
    # Keep global shortcuts available in the guide on pages with their own task.
    planning = {
        "scenario planner": "Save private alternatives. Your roster, rankings and Trade drafts stay as they are.",
        "review your plan": "Check the affected move and reopen your saved plan.",
        "weekly coaching report": "Review a completed week, your scoring starters and any verified alternatives.",
        "season performance": "Compare official results with the lineups you could verify each week.",
        "competitive window": "Compare your team today with the resources you have for future seasons.",
        "offseason plan": "Choose what to do now and what to prepare for the draft.",
        "draft war room": "Review your picks, incoming rookies and needs before drafting in Sleeper.",
        "franchise value": "See where your team holds value and which players or picks changed it.",
        "dynasty value": "Compare Neutral prices across teams. League standings use game results.",
        "trade partner intelligence": "Check what each team needs before building an offer.",
    }
    if normalized in planning:
        return PagePresentation(planning[normalized], "Franchise planning", "Front Office", "/front-offices", "My Team", "/teams", variant="search")
    if normalized == "teams":
        return PagePresentation("League-wide assessments and franchise rosters.", "Team directory",
                                "League standings", "/league", variant="search")
    if normalized in {"league history", "decision history", "commissioner desk"} or normalized.endswith(
            ("season archive", "historical performance", "pick details", "franchise history", "historical trade timeline")):
        return PagePresentation("Follow the selected league and check recorded evidence separately from current assessments.",
                                "League records", "League", "/league", variant="search")
    if normalized == "search":
        return PagePresentation("Search this league and its recorded history.", "Search", "League History", "/history", variant="search")
    if normalized == "market calibration":
        return PagePresentation("Review price agreement, coverage and delayed sources.",
                                "Market calibration", "Open Market", "/market", variant="search")
    if normalized in {"compare players", "market opportunities"}:
        return PagePresentation("Compare production, availability and price for the selected league.",
                                "Player research", "Open Market", "/market", variant="search")
    if normalized in ("asset market", "market"):
        return PagePresentation("Find a player or pick, check the owner and compare Neutral prices.", "Asset Market", "View teams", "/teams", variant="search")
    if "executive profile" in normalized:
        return PagePresentation("See this manager’s results and which seasons support the grade.", "General Manager profile", "GM Leaderboard", "/fois", "League History", "/history")
    if normalized == "manager grades":
        return PagePresentation("Compare how managers draft, trade and manage their teams.", "Manager grades", "See manager rankings", "#gm-rankings", "League History", "/history")
    if "front office intelligence system" in normalized:
        return PagePresentation(
            "Evaluate General Manager performance using results, process, context, recovery, and complete league history.",
            "General Manager intelligence",
            "View GM Rankings",
            "#gm-rankings",
            "League History",
            "/history",
        )
    if "headquarters" in normalized or normalized == "teams":
        return PagePresentation("Understand this franchise's direction, strengths, and next move.", "Front Office direction", "Open Trade Center", "/trades")
    if "player intelligence" in normalized or "player dossier" in normalized:
        return PagePresentation("Decide whether to acquire, hold, build around, or move this player.", "Player decision", "Open Trade Center", "/trades", variant="identity")
    if "trade" in normalized:
        return PagePresentation("Review trade options, their costs and the evidence for both teams.", "Trade planning", "Review Teams", "/teams")
    if "front office" in normalized:
        return PagePresentation("Understand how this franchise builds, competes, and negotiates.", "Franchise management", "View teams", "/teams")
    if "matchup" in normalized:
        return PagePresentation("Check the score, submitted starters and remaining games.", "Weekly competition", "Review Teams", "/teams")
    if "history" in normalized or "historical" in normalized or "season archive" in normalized:
        return PagePresentation("Follow players and picks through completed trades and roster changes.", "Historical evidence", "View teams", "/teams")
    if "draft" in normalized or "pick" in normalized:
        return PagePresentation("Check who holds each pick and whether its slot is confirmed.", "Draft capital", "Open Trade Center", "/trades")
    if "transaction" in normalized:
        return PagePresentation("See what changed across the league and which assets moved.", "League activity", "League", "/league", variant="search")
    if "setting" in normalized:
        from src.ui.league_sync_status import SYNC_STATUS_URL
        return PagePresentation("Review league rules and the last successful update.", "League configuration", "Review Sync Status", SYNC_STATUS_URL)
    return PagePresentation("Use the league switcher to change leagues or open your team below.", "League overview", "View teams", "/teams")


def page_header(title: str, *, league_name: str, last_updated: str | None) -> str:
    if title == "Home":
        return f'<header class="ds-page-header ds-overview-header" data-dtos-component="page-header" data-design-system="{DESIGN_SYSTEM_VERSION}"><h1>Home</h1><span class="ds-context">{escape(league_name)}</span></header>'
    presentation = _presentation(title)
    actions = f'<div class="ds-header-side"><div class="ds-actions"><a class="ds-action primary" href="{escape(presentation.primary_href)}">{escape(presentation.primary_label)}</a><a class="ds-action" href="{escape(presentation.secondary_href)}">{escape(presentation.secondary_label)}</a></div></div>'
    task_first = presentation.variant in {"search", "identity"} or title in {"Trade Center", "Trade Intelligence"}
    freshness = ""
    if last_updated is not None:
        detail = cx.exact_time(last_updated)
        # A named sync boundary is evidence of identity, never a clock.
        if (detail == "Time not recorded" and last_updated[:1].isalpha()
                and last_updated.replace("-", "").replace("_", "").isalnum()):
            detail = f"Sync reference {escape(last_updated)}"
        freshness = (f'<div class="ds-freshness">League data updated: <b>{escape(readable_time(last_updated))}</b>'
                     '<details class="cx-evidence"><summary>Exact sync time</summary>'
                     f'<p>League Sync: <code>{detail}</code></p></details></div>')
    return f'''<header class="ds-page-header ds-page-header--{presentation.variant}" data-dtos-component="page-header" data-design-system="{DESIGN_SYSTEM_VERSION}"><div><h1>{escape(title)}</h1><details class="ds-page-guide"><summary>How it works</summary><p class="ds-purpose">{escape(presentation.purpose)}</p><div class="ds-context">{escape(league_name)} · {escape(presentation.context)}</div>{freshness}{actions if task_first else ""}</details></div>{"" if task_first else actions}</header>'''


def account_page_header(title: str, *, purpose: str) -> str:
    """Render the reduced, public-safe account/onboarding page shell."""
    return (
        f'<header class="ds-page-header" data-dtos-component="page-header" '
        f'data-dtos-shell="account-onboarding" data-design-system="{DESIGN_SYSTEM_VERSION}">'
        '<div><div class="ds-eyebrow">DTOS — Your account</div>'
        f'<h1>{escape(title)}</h1><p class="ds-purpose">{escape(purpose)}</p>'
        '<div class="ds-context">Secure Sleeper-backed front office access</div></div>'
        '</header>'
    )


def manager_navigation(title: str, *, roster_id: int | None = None, include_tools: bool = True) -> str:
    """Render the five primary manager destinations and subordinate tools."""
    normalized = title.casefold()
    if title == "Home":
        active = "Home"
    elif title == "Teams" and roster_id:
        active = "League"
    elif "headquarters" in normalized or title in {"Teams", "My Team"}:
        active = "My Team"
    elif "trade" in normalized:
        active = "Trade"
    elif any(word in normalized for word in ("league", "matchup", "history", "historical", "season archive", "transaction", "draft", "fois", "commissioner", "front office intelligence system", "executive profile", "manager grades", "compare managers")):
        active = "League"
    elif "market" in normalized or "player" in normalized:
        active = "Market"
    else:
        active = ""
    team_href = f"/teams/{roster_id}" if roster_id is not None and roster_id > 0 else "/teams"
    primary = (("Home", "/"), ("My Team", team_href), ("Trade", "/trades"), ("League", "/league"), ("Market", "/market"))
    icons = {
        "Home": '<path d="m3 10 9-7 9 7v11h-6v-7H9v7H3Z"/>',
        "My Team": '<path d="m8 3-5 3 3 5 2-1v11h8V10l2 1 3-5-5-3c0 4-8 4-8 0Z"/>',
        "Trade": '<path d="M3 7h17m-4-4 4 4-4 4M21 17H4m4-4-4 4 4 4"/>',
        "League": '<path d="M8 3h8v5a4 4 0 0 1-8 0ZM8 5H4v2a4 4 0 0 0 4 4m8-6h4v2a4 4 0 0 1-4 4m-4 1v6m-4 3h8m-6-3h4"/>',
        "Market": '<path d="M4 20V10m6 10V4m6 16v-8m5 8H2"/>',
    }
    links = "".join(
        f'<a href="{href}"{" aria-current=\"page\"" if label == active else ""}><svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{icons[label]}</svg>{label}</a>'
        for label, href in primary
    )
    return f'<nav class="manager-nav" aria-label="Primary navigation">{links}</nav>' + (secondary_navigation() if include_tools else '')


def secondary_navigation() -> str:
    """The existing tool destinations, usable beside the shared account shell."""
    secondary = (
        ("Manager grades · FOIS", "/fois"), ("Commissioner", "/commissioner"),
        ("Search", "/search"), ("History", "/history"), ("Transactions", "/transactions"),
        ("Weekly Report", "/reports/weekly"),
        ("Draft Capital", "/picks"), ("Analysis tools", "/brain"),
        ("Calibration", "/valuation/calibration"), ("Settings", "/settings"),
        ("My DTOS", "/account/my-dtos"),
    )
    tools = "".join(f'<a href="{href}">{label}</a>' for label, href in secondary)
    return f'<details class="secondary-nav"><summary aria-label="More league tools">More tools</summary><div>{tools}</div></details>'


def player_summary(*, player_id: str, name: str, position: str | None, nfl_team: str | None, context: str | None = None, projection: dict | None = None, compact: bool = False, season_rank=None, roster=False) -> str:
    """Render a reusable provider-backed player identity with safe fallback."""
    safe_id = "".join(character for character in str(player_id) if character.isalnum() or character in {"-", "_"})
    initials = "".join(part[:1] for part in name.split()[:2]).upper() or "DT"
    metadata = " · ".join(item for item in (nfl_team, context) if item)
    projection_label = ''
    if projection is not None:
        if projection.get('value') is not None or projection['availability'] == 'available':
            projection_label = 'Sleeper ' + str(projection['display'])
            if projection.get('participation_label'):
                projection_label += ' · ' + projection['participation_label']
        else:
            projection_label = projection.get('participation_label') or projection.get('gap_label') or 'No usable Sleeper projection'
    weekly = '' if projection is None else (
        f'<span class="player-week-projection" data-projection-week="{int(projection["week"])}" '
        f'data-projection-availability="{escape(projection["availability"])}">'
        f'Week {int(projection["week"])} · {escape(projection_label)}</span>'
        + (f'<small class="player-projection-qualification">{escape(projection["display_reason"])}</small>' if projection.get('display_reason') else ''))
    image = (
        f'<img class="player-headshot" src="https://sleepercdn.com/content/nfl/players/{escape(safe_id)}.jpg" alt="{escape(name)} headshot" loading="lazy" onerror="this.hidden=true">'
        if safe_id else ""
    )
    portrait = f'<span class="player-portrait">{image}<span class="player-headshot-fallback" aria-hidden="true">{escape(initials)}</span></span>'
    if compact:
        from src.ui.club import portrait as player_photo
        portrait = player_photo(player_id)
        if projection and projection.get('value') is not None and not projection.get('participation_label'):
            weekly = weekly.replace('class="player-week-projection"', 'class="player-week-projection club-reader"')
    label = escape(metadata or "Player details unavailable")
    if compact and context and context.lower() in {'out', 'ir', 'doubtful', 'questionable', 'suspended', 'pup', 'nfi', 'bye'}:
        label = escape(str(nfl_team or '')) + f' <span class="club-tag">{escape(context)}</span>'
    chip = position_chip(position)
    if roster:
        chip = chip or f'<span class="ds-position">{escape(str(position or "—"))}</span>'
        if season_rank and season_rank.position == position:
            description = escape(season_rank.detail)
            chip = (f'<span class="ds-position" data-position="{escape(position)}" title="{description}" '
                    f'aria-label="Season points · {description}">{escape(position)}{season_rank.rank}*</span>')
        badges = {'ir': ('IR', 'NFL injured reserve'), 'injured reserve': ('IR', 'NFL injured reserve'),
                  'out': ('OUT', 'Out'), 'questionable': ('Q', 'Questionable'), 'doubtful': ('D', 'Doubtful'),
                  'suspended': ('SUSP', 'Suspended'), 'bye': ('BYE', 'Bye week'), 'pup': ('PUP', 'Physically unable to perform'),
                  'nfi': ('NFI', 'Non-football injury'), 'inactive': ('INACT', 'Inactive')}
        parts = [escape(str(nfl_team or 'FA'))]
        for item in (context or '').split(' · '):
            if item.lower() in badges:
                short, full = badges[item.lower()]
                parts.append(f'<span class="club-tag" title="{full}" aria-label="{full}">{short}<span class="club-reader"> {full}</span></span>')
            elif item:
                parts.append(escape(item))
        label = ' · '.join(parts)
        if projection and projection.get('participation_label'):
            weekly = weekly.replace('class="player-week-projection"', 'class="player-week-projection club-reader"')
    return f'<span class="player-summary">{portrait}<span class="player-summary-copy"><b>{escape(name)}</b><span>{chip}{label}</span>{weekly}</span></span>'


def recommendation_panel(*, title: str, recommendation: str, confidence: int, primary_reason: str, evidence: tuple[str, ...], expected_impact: str, action_label: str, action_href: str, limitations: tuple[str, ...] = (), confidence_details: str = "") -> str:
    originals = (title, recommendation, primary_reason, expected_impact)
    title, recommendation, primary_reason, expected_impact = (plain_reason(value) for value in originals)
    original_record = ("<h3>Original assessment record</h3>" + "".join(
        "<p>" + escape(value) + "</p>" for value in originals
    )) if originals != (title, recommendation, primary_reason, expected_impact) else ""
    evidence_html = "".join(f"<li>{escape(item)}</li>" for item in dict.fromkeys(evidence)) or "<li>No other reason could be confirmed.</li>"
    limitations_html = "".join(f"<li>{escape(item)}</li>" for item in dict.fromkeys(limitations)) or "<li>The latest checks found no additional concerns.</li>"
    action_html = f'<a class="ds-action primary" href="{escape(action_href)}">{escape(action_label)}</a>' if action_href else ""
    reason_html = (f'<p><b>Primary reason:</b> {escape(primary_reason)}</p>'
                   if primary_reason not in {title, recommendation} else '')
    risk_html = (f'<p class="ds-main-limitation"><b>Keep in mind:</b> {escape(plain_reason(limitations[0]))}</p>'
                 if limitations and plain_reason(limitations[0]) not in {title, recommendation, primary_reason} else '')
    confidence_html = f'<div class="ds-confidence"><b>{confidence}%</b><span>Evidence confidence</span></div>'
    confidence_note = ''
    if confidence_details:
        confidence_note = f'<h3>About the evidence score</h3><p>{confidence}% · {escape(confidence_details)}</p>'
        confidence_html = ''
    return f'''<article class="ds-recommendation" data-dtos-component="recommendation"><div><div class="ds-eyebrow">Recommendation</div><h2>{escape(title)}</h2><p>{escape(recommendation)}</p>{reason_html}{risk_html}{action_html}</div>{confidence_html}<details><summary>Detailed Evidence</summary>{confidence_note}{original_record}<h3>Expected impact:</h3><p>{escape(expected_impact)}</p><h3>Supporting Evidence</h3><ul>{evidence_html}</ul><h3>Limitations</h3><ul>{limitations_html}</ul></details></article>'''
