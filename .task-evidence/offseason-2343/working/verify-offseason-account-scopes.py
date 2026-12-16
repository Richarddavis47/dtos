"""Exercise protection save, switching league and season, and session renewal via HTTP."""
from copy import deepcopy
import json
from pathlib import Path
from subprocess import check_output
from unittest.mock import patch

from services import offseason_plan as plan
from tests.test_market_opportunities import AccountJourneys, Form

ROOT = Path(__file__).resolve().parent
source = json.loads((ROOT / 'source.json').read_text())
commit, tree = check_output(['git', '-C', '/workspace/dtos', 'rev-parse', 'HEAD', 'HEAD^{tree}'], text=True).split()
assert (commit, tree) == (source['candidate'], source['tree'])
inspection = AccountJourneys()
rows = {}
try:
    _, f = inspection.fixture(False)
    ed = f.editor
    url = plan.PLAN
    owner = deepcopy(ed.state())
    page = ed.client.get(url)
    assert page.status_code == 200
    initial = Form(page.text).fields
    action = '/front-offices/planning/preferences'
    prior = dict(initial,choice='player:a',state='protect',condition='',revision='0')
    assert ed.client.post(action,data=prior,follow_redirects=False).status_code == 303
    def read(binding):
        return ed.client.get('/api/offseason-plan/protections',params={'binding':binding})
    def protections(fields):
        r=read(fields['binding']); assert r.status_code == 200, (r.status_code,r.text[:250]); return r.json()['assets']
    assert protections(initial) == ['a']
    rows['league_1_initial'] = ['a']
    ed.store.upsert_membership('account-a', {'league_id':'league-2','season':'2026'},'account-a',1,'Second fixture league','active')
    ed.store.activate('account-a','league-2')
    with patch.dict(ed.data['league'], league_id='league-2'):
        selected = ed.client.get(url)
        assert selected.status_code == 200
        second = Form(selected.text).fields
        assert second['binding'] != initial['binding'] and protections(second)==[]
        status = ed.client.post(action,data=prior).status_code
        assert status == 409, status
        rows['league_2_distinct'] = {'protected': [], 'stale_write_status':status}
    ed.store.activate('account-a','league-1')
    ed.tokens['account-a'] = ed.service.new_session('account-a')
    ed.use_account('account-a')
    renewed = Form(ed.client.get(url).text).fields
    assert renewed['csrf_token'] != initial['csrf_token'] and protections(renewed) == ['a']
    rows['renewed_and_returned'] = ['a']
    with patch.dict(ed.data['league'],season='2027'):
        next_ = Form(ed.client.get(url).text).fields
        stale = ed.client.post(action,data=dict(renewed,choice='player:a',state='restore',condition=''))
        assert protections(next_)==[] and next_['season'] != renewed['season']
        assert stale.status_code == 409 and 'league or season changed' in stale.json()['detail']
        rows['season_2027'] = dict(protected=[],stale_write_status=stale.status_code)
    with patch.dict(ed.data['teams'][0],owner_id='fixture-new-owner',co_owners=[]):
        switched = ed.client.get(url)
        assert switched.status_code == 409 and 'different manager' in switched.json()['detail']
        rows['confirmed_ownership_change_blocked'] = switched.status_code
    ed.use_account('account-b')
    other = Form(ed.client.get(url).text).fields
    assert protections(other)==[]
    rows['account_b'] = []
    ed.use_account('account-a')
    current = deepcopy(ed.state())
    assert owner['context']['binding'] != current['context']['binding']
    owner['csrf_token'] = current['csrf_token']
    owner['context']['binding'] = current['context']['binding']
    assert owner == current
    rows['rankings_and_settings_unchanged'] = True
finally:
    inspection.doCleanups()
(ROOT/'offseason-account-scopes-original.json').write_text(json.dumps(dict(source=source,scope='Disposable HTTP accounts, two league identities, two seasons, renewed session', observations=rows),indent=2)+'\n')
print('Offseason protection isolation and restoration passed through HTTP.')
