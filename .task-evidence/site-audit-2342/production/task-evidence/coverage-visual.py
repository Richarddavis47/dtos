"""Inspect complete structural examples using a local disposable league publication."""
from datetime import datetime, timezone
from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import AsyncMock

from playwright.sync_api import sync_playwright

import dtos_app
from routes.front_offices import create_front_offices_router
from tests.test_franchise_value import fixture as league_fixture
from tests.test_offer_comparison_browser import OfferComparisonBrowserTests
from tests.test_pick_watch_and_roster_market import WatchlistTests
from tools.validation.browser_runtime import launch_chromium

EVIDENCE = Path(__file__).resolve().parent
source = json.loads((EVIDENCE.parent / "source.json").read_text())
images = EVIDENCE / "qualified-outlook-screens"
images.mkdir(exist_ok=True)
facts = {"candidate": source["candidate"], "tree": source["tree"], "scope": "Disposable prepared HTTP fixture",
         "captured": datetime.now(timezone.utc).isoformat(), "cases": []}


def seed(data, teams, superflex):
    league = league_fixture(teams)["league"]
    slots = ["QB", "RB", "WR", "TE", "FLEX"] + (["SUPER_FLEX"] if superflex else ["K", "DEF"])
    league["roster_positions"] = slots + ["BN", "BN", "BN", "BN"]
    league["settings"]["draft_rounds"] = 2
    staged = league_fixture(teams)
    staged["league"] = league
    staged["players"] = {}
    staged["traded_picks"] = []
    staged["pick_ledger"] = []
    starters = ["QB", "RB", "WR", "TE", "WR"] + (["QB"] if superflex else ["K", "DEF"])
    born = {"QB": 1988, "RB": 1996, "WR": 1999, "TE": 1997, "K": 1992, "DEF": None}
    for row in staged["teams"]:
        rid = row["roster_id"]
        row["team_name"] = f"Franchise {rid} · Long District Stadium Football Association"
        row["wins"], row["losses"], row["ties"] = teams - rid, rid - 1, 0
        row["players"] = []
        row["picks_owned"] = []
        for index, position in enumerate(starters + ["QB", "RB", "WR", "TE"]):
            pid = f"qualified-{rid}-{index}"
            birthday = born[position]
            if birthday is not None and rid != 1:
                birthday += rid % 5
            name = f"Prepared {position} Example Player with Extended Name {rid}-{index}"
            facts = dict(id=pid, player_id=pid, position=position, team="DAL",
                         fantasy_positions=[position], full_name=name,
                         birth_date=f"{birthday}-08-31" if birthday else None)
            staged["players"][pid] = facts
            row["players"].append({**facts, "name": name,
                                   "roster_slot": "Starter" if index < len(starters) else "Bench"})
        for season in (2027, 2028, 2029):
            for round_number in (1, 2):
                item = dict(season=season, round=round_number, original_roster_id=rid, current_owner_id=rid)
                staged["pick_ledger"].append(item)
                row["picks_owned"].append(item.copy())
    data.update(staged)
    return len(starters)


for superflex, size in ((True, 10), (False, 12)):
    test = OfferComparisonBrowserTests()
    try:
        _, _, context = test.fixture(superflex=superflex)
        editor = context.editor
        data = editor.data
        slots = seed(data, size, superflex)
        saved = deepcopy(data["pick_ledger"])
        provider = AsyncMock(side_effect=AssertionError("Normal rendering must use prepared evidence"))
        router = create_front_offices_router(page=dtos_app.page, store=lambda: editor.store,
                                             require_data=lambda: data, ensure_fresh=provider)
        editor.app.include_router(router)
        client = editor.client
        use = "/front-offices/planning?view=window&horizon=later"
        text = client.get(use)
        assert text.status_code == 200, text.status_code
        assert "could still fill every starting slot" in text.text
        assert text.text.count("1 first-round pick among 2 owned picks.") >= size
        with sync_playwright() as pw:
            browser = launch_chromium(pw, headless=True)
            try:
                for width in (320, 390, 430, 1280):
                    page = browser.new_page(viewport={"width": width, "height": 820}, has_touch=width < 1280)
                    try:
                        page.route("**/*", lambda route: WatchlistTests.bridge(route, client))
                        assert page.goto("http://fixture" + use).status == 200
                        region = page.locator("#league-franchise-outlook")
                        summary = region.locator("summary").first
                        summary.press("Enter")
                        assert summary.evaluate("element => element.parentElement.open")
                        first_team = summary.locator("..")
                        expected = "could still fill every starting slot" if superflex else "open slots at K"
                        assert expected in first_team.inner_text(), first_team.inner_text()
                        assert region.locator("summary").count() == size
                        width_document = page.evaluate("document.documentElement.scrollWidth")
                        assert width_document <= width
                        region.scroll_into_view_if_needed()
                        name = f"{'sf' if superflex else 'oneqb'}-qualified-{width}.png"
                        page.screenshot(path=str(images / name), full_page=True, animations="disabled")
                        facts["cases"].append({"teams": size, "width": width, "eligible_starting_slots": slots,
                                               "original_firsts_each_future_year": 1, "picks_each_future_year": 2,
                                               "expanded_first_peer": True, "overflow_pixels": width_document - width,
                                               "image": name})
                    finally:
                        page.close()
            finally:
                browser.close()
        provider.assert_not_called()
        assert data["pick_ledger"] == saved
    finally:
        test.doCleanups()

(EVIDENCE / "qualified-outlook-browser.json").write_text(json.dumps(facts, indent=2) + "\n")
print(f"Inspected {len(facts['cases'])} prepared layouts under genuine eligible roster and pick evidence.")
