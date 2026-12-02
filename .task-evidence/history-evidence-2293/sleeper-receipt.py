from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import urllib.request
import urllib.error

DAY, ARK = '1313066632158924800', '1319750579458686976'
routes = {
    'day-rules': f'/league/{DAY}', 'arkham-rules': f'/league/{ARK}',
    'day-first-trade': f'/league/{DAY}/transactions/1',
    'day-later-trade': f'/league/{DAY}/transactions/5',
    'arkham-week-five': f'/league/{ARK}/transactions/5',
    'day-current-rights': f'/league/{DAY}/traded_picks',
    'day-rookie-selections': '/draft/1313066632167325696/picks',
    'day-predecessor-offseason': '/league/1180090396074209280/transactions/0',
}
base = Path(__file__).resolve().parent
private = base/'sleeper-originals-private'
private.mkdir(mode=0o700,exist_ok=True)
selected = {'1333655835015942144','1414718106177122304','1392612145648107520','1415008835650752512'}

def acquire(item):
    label,path = item
    checked=datetime.now(timezone.utc).isoformat()
    try:
        with urllib.request.urlopen('https://api.sleeper.app/v1'+path,timeout=15) as response:
            body=response.read(8*1024*1024+1)
            assert len(body)<=8*1024*1024
            state=response.status
    except urllib.error.HTTPError as exc:
        return label, dict(path=path,status=exc.code,checked_at=checked)
    except urllib.error.URLError as exc:
        return label, dict(path=path,transport=type(exc.reason).__name__,checked_at=checked)
    (private/(label+'.json')).write_bytes(body)
    data=json.loads(body)
    record=dict(path=path,status=state,checked_at=checked,bytes=len(body),sha256=hashlib.sha256(body).hexdigest())
    if label.endswith('rules') and isinstance(data,dict):
        record['evidence']={k:data.get(k) for k in ('league_id','season','roster_positions')}
    if isinstance(data,list):
        record['row_count']=len(data)
        if 'trade' in label or label=='arkham-week-five':
            record['matching_trades']=[{**{k:r.get(k) for k in ('transaction_id','status','created','status_updated','roster_ids')},
                'draft_picks':[{k:p.get(k) for k in ('round','season','roster_id','owner_id','previous_owner_id')}
                    for p in (r.get('draft_picks') or [])]} for r in data if r.get('transaction_id') in selected]
        if label=='day-current-rights':
            record['exact_rights']=[{k:r.get(k) for k in ('round','season','roster_id','owner_id','previous_owner_id')}
                for r in data if (str(r.get('season')),r.get('round'),r.get('roster_id')) in {('2027',4,2),('2027',1,1),('2026',2,7)}]
        if label=='day-rookie-selections':
            record['matching_selections']=[{k:r.get(k) for k in ('draft_id','pick_no','round','roster_id','player_id')}
                    for r in data if str(r.get('player_id'))=='13346']
    return label,record

with ThreadPoolExecutor(max_workers=3) as executor:
    output=dict(executor.map(acquire,routes.items()))
(base/'sleeper-source-receipts.json').write_text(json.dumps({'scope':'Public Sleeper HTTP calls; prepared DTOS owner context not accessed.', 'reads':output},indent=2)+'\n')
print(json.dumps({k:(v.get('status'),v.get('row_count'),len(v.get('matching_trades',[]))) for k,v in output.items()}))
