"""Observe the original fixture's local variable after its unchanged assertions."""
import sys,unittest,json,time,statistics
from pathlib import Path
from tests.test_team_headquarters import TeamHeadquartersRequestSchedulingTests
name='test_slow_team_hq_does_not_block_lightweight_request'
fn=getattr(TeamHeadquartersRequestSchedulingTests,name)
obs=[]
def on_return(frame,event,value):
 if event=='return' and frame.f_code is fn.__code__ and 'lightweight_ms' in frame.f_locals:
  obs.append(frame.f_locals['lightweight_ms'])
assert Path('/sys/fs/cgroup/memory.max').read_text().strip()=='2147483648'
suite=unittest.TestSuite(TeamHeadquartersRequestSchedulingTests(name) for i in range(50))
sys.setprofile(on_return)
try:
 result=unittest.TextTestRunner(verbosity=2).run(suite)
finally:
 sys.setprofile(None)
out=dict(tests=result.testsRun,success=result.wasSuccessful(),measured_ms=obs,peak=int(Path('/sys/fs/cgroup/memory.peak').read_text()),events=Path('/sys/fs/cgroup/memory.events').read_text())
Path('/output/scheduler.json').write_text(json.dumps(out,indent=2)+'\n')
assert result.wasSuccessful() and not result.skipped and len(obs)==50
print(statistics.median(obs),max(obs))
