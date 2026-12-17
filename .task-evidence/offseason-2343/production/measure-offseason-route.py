"""Compare bounded authenticated Plan reads with identical prepared inputs."""
from collections import Counter
from gc import collect
import hashlib
import json
import os
from pathlib import Path
from statistics import median
from subprocess import check_output
from time import perf_counter
from unittest.mock import patch
import psutil

from tests.test_market_opportunities import AccountJourneys
from app_metadata import VERSION, BUILD_NUMBER

base = Path(__file__).resolve().parent
identity = json.loads((base/'source.json').read_text())
side = os.environ['DTOS_2343_SIDE']
assert side in ('before','after')
commit = identity['baseline'] if side=='before' else identity['candidate']
tree = identity['baseline_tree'] if side=='before' else identity['tree']
assert check_output(['git','-C','/workspace/dtos','rev-parse',f'{commit}^{{tree}}'],text=True).strip() == tree
for name in ('app_metadata.py','routes/front_offices.py','components/front_office_planning.py','services/franchise_planning.py'):
    assert Path(name).read_bytes() == check_output(['git','-C','/workspace/dtos','show',f'{commit}:{name}'])

proc=psutil.Process()
results=[]
for superflex in (True, False):
    fixture=AccountJourneys()
    try:
        _, f=fixture.fixture(superflex)
        ed=f.editor
        collect()
        initial=proc.memory_info().rss
        found=[]
        repeats=64
        endpoints=Counter()
        forbidden_count=0
        def forbidden(*args, **kwargs):
            raise AssertionError('Ordinary Plan render attempted an external provider call')
        with patch('socket.create_connection',side_effect=forbidden):
            for index in range(repeats):
                start=perf_counter()
                result=ed.client.get('/front-offices/planning?view=plan')
                elapsed=(perf_counter()-start)*1000
                assert result.status_code==200
                endpoints[result.status_code]+=1
                found.append({'read':index+1,'elapsed_ms':round(elapsed,3),'bytes':len(result.content),'rss':proc.memory_info().rss})
        del result
        collect()
        after=proc.memory_info().rss
        results.append(dict(fixture='Superflex' if superflex else '1-QB',warm_median_ms=median(r['elapsed_ms'] for r in found[1:]),
            http_status_counts=endpoints, rss_before=initial, rss_after_gc=after, peak_observed_rss=max(r['rss'] for r in found),observations=found))
    finally:
        fixture.doCleanups()
(base/f'offseason-route-{side}-original.json').write_text(json.dumps(dict(source=identity,commit=commit,tree=tree,build=BUILD_NUMBER,
    version=VERSION,scope='Disposable in-process HTTP. Matching prepared fixtures. RSS includes the full Python process. Source identity verified before sampling.',
    results=results),indent=2)+'\n')
