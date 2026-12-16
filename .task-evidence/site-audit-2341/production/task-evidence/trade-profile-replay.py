"""Matched authenticated HTTP route replay, using no Trade searches."""
import json
import logging
import os
from pathlib import Path

from app_metadata import BUILD_NUMBER
from tempfile import TemporaryDirectory
from unittest.mock import AsyncMock, patch
from urllib.parse import quote

import dtos_app
from routes.fois import create_fois_router
from routes.front_offices import create_front_offices_router
from src.core.fois.engine import FOISEngine
from src.core.fois.facts import FOISFacts, SeasonResult
from src.core.fois.identity import canonical_league_identity, identity_from_team
from src.core.fois.repository import FOISRepository
from src.core.fois.service import FOISService
from src.core.gm_behavioral_intelligence.models import GMBehavioralProfile
from tests import test_trade_decision_http_browser as browser_fixtures
from tests import test_trade_endorsement_integrity as endorsement

logging.basicConfig(level=logging.CRITICAL)
release_source = json.loads(Path("/evidence/source.json").read_text())
assert BUILD_NUMBER in (release_source["build"] - 1, release_source["build"])
source_commit = release_source["candidate" if BUILD_NUMBER == release_source["build"] else "baseline"]
candidate = 'trade_patterns' in GMBehavioralProfile.__dataclass_fields__
f = endorsement.EndorsementIntegrityTests()
f.setUp()
harness = browser_fixtures.DecisionHTTPBrowserTests()
harness.setUp()
try:
    f.configure(sent=400, received=400, delta=4, spare_qb=False)
    for i, team in enumerate(f.data['teams'], 1):
        team['owner_id'] = f'fixture-owner-{i}'
    league = f.data['league']
    league_id = str(league['league_id'])
    identity = identity_from_team(canonical_league_identity(league), f.data['teams'][1])
    if candidate:
        from tests.test_personalized_trade_behavior import publish, trade
        rows = [trade(i, incoming=('P123',), positions=('QB',), incoming_ages=(30,)) for i in range(6)]
        publish(f.data, rows)
    harness.data, harness.f = f.data, f.publisher
    root = harness.auth.client.app
    with TemporaryDirectory() as folder:
        repository = FOISRepository(Path(folder) / 'fois.db')
        service = FOISService(repository)
        facts = FOISFacts(
            league_id, identity.franchise_id, identity.owner_id, (SeasonResult(2025, 9, 5, 2, league_size=10),),
            gm_id=identity.gm_id, gm_name='Counterparty control', tenure_id='counterparty-control',
        )
        repository.save(FOISEngine().evaluate(facts), 'prepared-profile-match')
        root.include_router(create_front_offices_router(
            ensure_fresh=AsyncMock(), require_data=lambda: f.data, page=dtos_app.page,
        ))
        root.include_router(create_fois_router(service=service, require_data=lambda: f.data, page=dtos_app.page))
        profile_path = '/fois/gms/' + quote(identity.gm_id, safe='')
        with patch('src.core.trade_intelligence.trade_intelligence.opportunities',
                   side_effect=AssertionError('Inspection never starts a Trade search')):
            with patch('services.trade_intelligence._trade_projection_service', return_value=f.publisher.reader):
                with patch('src.core.projection_intelligence.projection_service', f.publisher.reader):
                    client = harness.auth.client
                    profile = client.get(profile_path)
                    office = client.get('/front-offices')
                    assert profile.status_code == office.status_code == 200
                    matching = '6 of 6 recent recorded deals'
                    report = {
                        'source': source_commit, 'build': BUILD_NUMBER,
                        'scope': 'Disposable account and public router, controlled counterparty',
                        'profile_status': profile.status_code, 'office_status': office.status_code,
                        'profile_repeated_story': matching in profile.text, 'office_repeated_story': matching in office.text,
                        'setup_shortcut': 'partner=2' in profile.text and 'partner_league=' in profile.text,
                    }
                    assert report['profile_repeated_story'] == report['office_repeated_story'] == candidate, report
                    if os.getenv('DTOS_PLANNING_OUTPUT'):
                        out = Path(os.environ['DTOS_PLANNING_OUTPUT'])
                        label = 'after' if BUILD_NUMBER == release_source['build'] else 'before'
                        for width, height in ((320, 500), (390, 720), (430, 860), (1280, 850)):
                            with harness.browser(width, height) as page:
                                page.goto('https://dtos.test' + profile_path)
                                page.get_by_text('Counterparty control', exact=True).first.wait_for()
                                assert page.evaluate('document.documentElement.scrollWidth') <= width
                                if candidate:
                                    page.get_by_role('heading', name='Trading with this manager').scroll_into_view_if_needed()
                                page.screenshot(path=out / f'{label}-trade-profile-{width}.png', full_page=True)
                                page.goto('https://dtos.test/front-offices')
                                partner = page.locator('[data-partner-id="2"]')
                                partner.wait_for()
                                assert page.evaluate('document.documentElement.scrollWidth') <= width
                                partner.screenshot(path=out / f'{label}-trade-front-office-{width}.png')
                                history = partner.locator('summary').filter(has_text='Trade history & tendencies').first
                                history.focus()
                                history.press('Enter')
                                assert history.evaluate('el => el.parentElement.open')
                                assert ('6 of 6 recent recorded deals' in history.locator('..').inner_text()) == candidate
                                assert page.evaluate('document.documentElement.scrollWidth') <= width
                                partner.screenshot(path=out / f'{label}-trade-front-office-expanded-{width}.png')
                    if candidate:
                        assert report['setup_shortcut'], report
                        f.data['teams'][1]['owner_id'] = 'replacement-manager'
                        reopened = client.get(profile_path)
                        assert reopened.status_code == 200 and matching not in reopened.text
                        report['reopened_previous_manager_status'] = reopened.status_code
                        report['reopened_previous_manager_exposes_current_pattern'] = matching in reopened.text
                    print(json.dumps(report, indent=2))
finally:
    harness.doCleanups()
    f.doCleanups()
