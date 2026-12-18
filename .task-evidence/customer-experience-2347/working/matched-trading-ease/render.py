from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import sys

from fastapi import FastAPI
from fastapi.testclient import TestClient

import dtos_app
from routes.transactions import create_transactions_router
from services.asset_intelligence import build_player_dossier
from src.core.data_platform import data_platform
from src.core.data_platform.storage import SnapshotWarehouse
from src.core.valuation.normalization import prepare_market_normalization
from src.core.valuation.universe import ValuationUniverse
from tests.test_canonical_asset_facts import facts_fixture

output=Path(sys.argv[1])
phase=output.name
before=phase=='before'
source=json.loads(Path('/workspace/release2347/release/source.json').read_text())

def bind_id(value):
    if isinstance(value, dict):
        return {bind_id(key):bind_id(item) for key,item in value.items()}
    if isinstance(value, list):
        return [bind_id(item) for item in value]
    return '11563' if value == '1-QB-0' else value

data=bind_id(facts_fixture())
data['players']['11563'].update(full_name='Bo Nix',position='QB',team='DEN',status='Active')
for team in data['teams']:
    for row in team['players']:
        if row['id']=='11563':
            row.update(name='Bo Nix',team='DEN')
for entry in data['market_data']['providers']['FantasyCalc'].values():
    entry.update(retrieved_at='2026-12-18T00:00:00Z', source_updated_at='2026-12-18T00:00:00Z')
prepare_market_normalization(data['market_data'])
async def fresh():
    pass
app=FastAPI()
app.include_router(create_transactions_router(ensure_fresh=fresh,require_data=lambda:data,
                   refresh_transactions=fresh,state={},page=dtos_app.page))
with patch.object(data_platform,'warehouse',SnapshotWarehouse()), TestClient(app) as client:
    response=client.get('/players/11563')
    assert response.status_code==200
    report, _, _ = build_player_dossier(data,'11563',1)
    item=next(row for row in ValuationUniverse.streaming(data,{}).iter_assets() if row['asset_id']=='player:11563')
    market=report.market_fact.value
    model=report.value_profile.trade_liquidity
    assert market is not None and model.value is None and item['layers']['liquidity_score']['value'] is None
    if before:
        assert '<b>Liquidity (0–100):</b> Unavailable' in response.text
    else:
        assert '<b>Ease of trading:</b> DTOS has no validated score' in response.text
    (output/'player.html').write_text(response.text)
    proof=dict(phase=phase,app_commit=source['baseline' if before else 'candidate'],
        application_tree=source['baseline_tree' if before else 'tree'],fixture_player='11563',
        market_value=market,liquidity=model.value,dossier_reason=list(model.reasons) if hasattr(model,'reasons') else repr(model),
        sha256=sha256(response.content).hexdigest(),fixture=True)
    (output/'result.json').write_text(json.dumps(proof,indent=2)+'\n')
print(json.dumps(proof))
