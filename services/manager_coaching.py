"""Actions grounded in the report's already prepared franchise observations."""
from dataclasses import dataclass
from urllib.parse import quote

from src.ui.customer_experience import counted, eastern_day
from src.ui.intelligence_presentation import lineup_slot_label


@dataclass(frozen=True)
class CoachingAction:
    key: str
    action: str
    reason: str
    label: str
    href: str


def coaching_actions(current, *, own_team=False):
    sample = current.get("sample") or current.get("activity") or {}
    year = sample.get("season")
    groups = sample.get("groups", {})
    actions = {}

    # A completed package gives a useful cost check even if the outgoing
    # player's counterfactual production is unknown.
    for row in current.get("study", {}).get("decisions", ()):
        move = row["move"]
        if move["kind"] != "trade" or not move["tid"]:
            continue
        started = [
            p for p in move["players"]
            if p["starts"] and p["weeks"] and p["tracked"] == p["weeks"]
        ]
        if started:
            points = sum(p["starter_points"] for p in started)
            starts = sum(p["starts"] for p in started)
            key = "trading_asset_management"
            actions[key] = CoachingAction(
                key, "Review the whole package before a similar deal.",
                f"This {year} trade added {points:.2f} starting points across "
                f"{counted(starts, 'scoring appearance' if sample.get('automatic') else 'start')} in the recorded ownership weeks. "
                "Check the players and picks sent away before judging the return.",
                "Open completed trade", "/trades/history/" + quote(str(move["tid"]), safe=""),
            )
            break

    if sample.get("rookies"):
        rookie = sample["rookies"][0]
        key = "drafting_talent_evaluation"
        actions[key] = CoachingAction(
            key, "Compare this selection with other picks from its round.",
            f"{rookie['name']} scored {rookie['points']:.2f} over {counted(rookie['weeks'], 'matched week')} "
            f"in {year}. The median was {rookie['median']:.2f} across "
            f"{counted(rookie['peers'], 'other selection')}. Draft slot and playing time can differ.",
            "Open Draft War Room", "/front-offices/planning?view=draft" if own_team else "",
        )

    leaders = [
        groups[k]["leader"] for k in ("waiver", "free_agent")
        if k in groups and groups[k]["leader"]
    ]
    if leaders:
        player = max(leaders, key=lambda p: p["starter_points"])
        key = "waivers_transactions"
        actions[key] = CoachingAction(
            key, "Review what this addition cost and when the player reached the lineup.",
            f"{player['name']} supplied {player['starter_points']:.2f} starting points in "
            f"{counted(player['starts'], 'recorded appearance')} for the {year} franchise.",
            "Review transactions", "/transactions",
        )

    detail = current.get("detail") or {}
    alternative = current.get("opportunity")
    if not sample.get("automatic") and detail.get("week") and (
        detail.get("partial") or alternative and alternative["gain"] > 0
    ):
        week = detail["week"]
        gain = alternative["gain"] if alternative else detail["partial"][0]
        key = "lineup"
        slots = [move[0] for move in alternative["moves"]] if alternative else [detail["partial"][1]]
        positions = ", ".join(dict.fromkeys(map(lineup_slot_label, slots)))
        actions[key] = CoachingAction(
            key, f"Review the Week {week} lineup change" + (f" at {positions}." if positions else "."),
            f"The {year} lineup had a verified +{gain:.2f}-point alternative in hindsight. "
            "Use pregame availability and projections to judge what was knowable.",
            "Open Weekly Coaching", f"/front-offices/planning?view=coaching&week={week}" if own_team else "",
        )

    portfolio = current.get("portfolio") or {}
    draft_delta = portfolio.get("draft_delta")
    if draft_delta:
        key = "roster_construction"
        start, end = eastern_day(portfolio["prior"]), eastern_day(portfolio["at"])
        actions[key] = CoachingAction(
            key, "Check which picks changed hands and which changed price.",
            f"Draft capital changed {draft_delta:+,} Market points between {start} and {end}. "
            "Pick prices can change while the roster stays the same.",
            "Open Franchise Value", "/front-offices/planning?view=value" if own_team else "",
        )

    record = current.get("peer") or {}
    if record.get("weeks") and record["wins"] != record["losses"]:
        key = "results"
        actions[key] = CoachingAction(
            key, "Compare the weekly scores with the field alongside the official record.",
            f"The {year} franchise went {record['wins']}–{record['losses']}–{record['ties']} "
            f"in all-play across {counted(len(record['weeks']), 'week')}. This shows how often "
            "the team outscored league peers.",
            "Open Season Performance", "/front-offices/planning?view=season" if own_team else "",
        )
    return actions
