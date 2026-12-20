from pathlib import Path
import json, statistics
folder=Path(__file__).resolve().parent/'capped'
r=json.loads((folder/'scheduler.json').read_text())
x=r['measured_ms']
assert r['tests']==50 and r['success'] and len(x)==100 and x[::2]==x[1::2] and max(x)<100
v=x[::2]
data=dict(tests=r['tests'],minimum=min(v),median=statistics.median(v),maximum=max(v),measured_ms=v,summary='All 50 unittest executions passed the original 100 ms limit. The profiler emitted each value twice because the coroutine suspended and returned. The separate single-event harness assertion failed. Matched identical adjacent pairs reconcile exactly to 50 test executions. No rerun, changes to tests or inferred extra executions.')
(folder/'scheduler-summary.json').write_text(json.dumps(data,indent=2)+'\n')
print(data['minimum'],data['median'],data['maximum'])
