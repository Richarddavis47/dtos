"""Expose the transferred card itself at each requested phone width."""
from pathlib import Path
from unittest.mock import AsyncMock
import dtos_app
from playwright.sync_api import sync_playwright
from routes.teams import create_teams_router
from tests.test_pick_watch_and_roster_market import WatchlistTests, auth, pick_fixture
from tools.validation.browser_runtime import launch_chromium

out = Path('/evidence/task-evidence/after')
fixture = auth.AuthenticatedTradeBoundaryTests()
fixture.setUp()
try:
    variants = [(320, pick_fixture()), (390, pick_fixture(superflex=False))]
    fixture.client.app.include_router(create_teams_router(ensure_fresh=AsyncMock(),
        require_data=lambda: fixture.data, state={'data': fixture.data}, page=dtos_app.page))
    with sync_playwright() as pw:
        browser = launch_chromium(pw, headless=True)
        for width, data in variants:
            fixture.data.clear()
            fixture.data.update(data)
            page = browser.new_page(viewport={'width': width, 'height': 844})
            page.route('**/*', lambda route: WatchlistTests.bridge(route, fixture.client))
            assert page.goto('http://fixture/teams/1#team-picks').status == 200
            card = page.locator('.thq-pick').filter(has_text='2027 Round 1 · Chase Bank')
            assert card.count() == 1
            assert all(text in card.inner_text() for text in ('Week3 is a bigger joke','Early → Late','tier change can leave the price unchanged'))
            assert page.evaluate('document.documentElement.scrollWidth') == width
            card.evaluate("node => node.scrollIntoView({block: 'center'})")
            card.get_by_role('link',name='View pick').focus()
            assert card.get_by_role('link',name='View pick').evaluate(
                "node => node.getBoundingClientRect().bottom <= document.querySelector('#dtos-bottom-nav, .mobile-bottom-nav, .phone-bottom-nav')?.getBoundingClientRect().top || node.getBoundingClientRect().bottom < innerHeight - 68"
            )
            page.screenshot(path=str(out/f'transferred-watch-card-{width}.png'))
            print(f'{width}px exact watch card visible with focused link')
            page.close()
        browser.close()
finally:
    fixture.doCleanups()
