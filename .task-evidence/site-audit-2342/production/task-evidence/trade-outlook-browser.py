"""Render the production Trade capital view with an independently summed draft ledger."""
from pathlib import Path
from types import SimpleNamespace
import json

from playwright.sync_api import sync_playwright

from services.trade_capital_inventory import capital_record, inventory_baseline
from tests.test_offer_comparison_browser import OfferComparisonBrowserTests
from tests.test_pick_watch_and_roster_market import WatchlistTests
from tools.validation.browser_runtime import launch_chromium

root = Path(__file__).resolve().parent
source = json.loads((root.parent / "source.json").read_text())
scope = {"league": "league-1", "roster": 1}
picks = [
    dict(season=year, round=round_number, original_roster_id=team, current_owner_id=team)
    for year in (2027, 2028) for round_number in (1, 2) for team in (1, 2, 3)
]
data = dict(league={"league_id": "league-1", "season": "2026", "settings": {"draft_rounds": 2}},
            traded_picks=[], pick_ledger=picks, teams=[
                {"roster_id": team, "team_name": f"Prepared Football Franchise with Long Name {team}",
                 "picks_owned": [p for p in picks if p["current_owner_id"] == team]}
                for team in (1, 2, 3)
            ])
proposal = SimpleNamespace(
    active_roster_id=1, partner_roster_id=2, assets_received=[SimpleNamespace(kind="player")],
    assets_sent=[SimpleNamespace(kind="pick", season=2027, round=1, original_roster_id=1,
                                 current_owner_id=1, source_roster_id=1, asset_id="2027-R1-1")])
envelope = capital_record(inventory_baseline(data, 1), proposal)
record = json.loads("".join(envelope["parts"]))
assert record["assessment_season"] == 2026 and record["complete"]
assert record["sent"] == [[2027, 1, 1]] and record["received"] == []


def pack(r):
    part = json.dumps(r, separators=(",", ":"))
    return {"characters": len(part), "parts": [part]}


legacy = dict(record)
del legacy["assessment_season"]
mismatch = dict(record, league="different")
rows = []
test = OfferComparisonBrowserTests()
try:
    _, _, fixture = test.fixture(superflex=True)
    client = fixture.editor.client
    asset = "/static/js/trade_comparison.js"
    script = client.get(asset)
    assert script.status_code == 200 and script.content == Path(asset[1:]).read_bytes()
    with sync_playwright() as playwright:
        browser = launch_chromium(playwright, headless=True)
        try:
            for width in (320, 390, 430, 1280):
                page = browser.new_page(viewport={"width": width, "height": 820}, has_touch=width < 1280)
                try:
                    page.route("**/*", lambda route: WatchlistTests.bridge(route, client))
                    assert page.goto("http://fixture/teams/1").status == 200
                    assert page.add_script_tag(url="http://fixture" + asset)
                    page.add_style_tag(url="http://fixture/static/css/trade_workspace.css")

                    def region(item, retained, keep=False):
                        page.evaluate("""([entry, scope, retained, keep]) => {
                          const create = (tag, text, css) => {
                            const node = document.createElement(tag);
                            if (text) node.textContent = text;
                            if (css) node.className = css;
                            return node;
                          };
                          const element = window.DTOSOfferComparison.capitalView(entry, create, scope, retained, keep);
                          element.id = 'evidence-capital';
                          const output = document.querySelector('#evidence-capital');
                          if (output) output.replaceWith(element); else document.body.prepend(element);
                        }""", [item,scope,retained,keep])
                        return page.locator("#evidence-capital")

                    active = region(envelope, False)
                    impact = active.get_by_role("region", name="Longer-term trade impact")
                    assert "2027 · First-round picks 1 → 0" in impact.inner_text()
                    assert "Gives up the last first-round option" in impact.inner_text()
                    assert "2028 · First-round picks 1 → 1" in impact.inner_text()
                    assert "Future scoring is unknown" in impact.inner_text()
                    assert page.evaluate("document.documentElement.scrollWidth") <= width
                    active.get_by_text("Exact owned picks · before and after").press("Enter")
                    assert active.locator("li[data-asset-id='2027-R1-1']").first.is_visible()
                    active.scroll_into_view_if_needed()
                    page.screenshot(path=str(root/f"trade-future-capital-{width}.png"), animations="disabled")
                    retained = region(envelope, True)
                    assert "Recorded ownership · NOT REVALIDATED" in retained.inner_text()
                    assert "2027 · First-round picks 1 → 0" in retained.inner_text()
                    keep = region(envelope, False, keep=True)
                    assert keep.get_by_role("region", name="Longer-term trade impact").count() == 0
                    assert "own firsts 1 → 1" in keep.inner_text()
                    old = region(pack(legacy), True)
                    assert old.get_by_role("region", name="Longer-term trade impact").count() == 0
                    assert "2027 · R1: 1 → 0" in old.inner_text()
                    wrong = region(pack(mismatch), False)
                    assert "Remaining totals are unknown" in wrong.inner_text()
                    rows.append({"width": width, "spend_2027_first": [1, 0], "keep_2028_first": [1, 1],
                                 "legacy_compatible": True, "retained_qualified": True, "mismatched_league_withheld": True})
                finally:
                    page.close()
        finally:
            browser.close()
finally:
    test.doCleanups()
(root/"trade-outlook-browser.json").write_text(json.dumps({
    "candidate": source["candidate"], "tree": source["tree"], "assessment_year": 2026, "cases": rows,
    "scope": "Disposable HTTP fixture with the exact static Trade Review component and recorded draft envelope. This test does not evaluate an offer."
}, indent=2) + "\n")
print("Verified four Trade future-capital browser widths with separate keep, retained, legacy and incompatible states.")
