#!/usr/bin/env bash
set -euo pipefail
base=/workspace/release2346/release
review=$(cat /tmp/dtos-2346-recovered-pointer)
spool=$(cat /tmp/dtos-2346-current-native-pointer)
cd "$base"
while ! test -s local-original-exit.log; do sleep 10; done
test "$(cat local-original-exit.log)" != 0
candidate=$(jq -r .candidate source.json)
test "$candidate" = 0effbf5909ed6e14a96c87c6c41bb82030b238be
test "$(git -C /workspace/dtos rev-parse HEAD)" = "$candidate"
test -s "$spool/hosted-artifacts-verified.json"
prior="$base/prior-attempts/0effbf59-local-timing-attempt-1"
container=$(jq -r .container canonical-invocation.json)
test "$(docker inspect --format '{{.State.Running}}' "$container")" = false
test "$(docker inspect --format '{{.State.OOMKilled}}' "$container")" = false
docker rm "$container"
mkdir -p "$prior"
cp source.json "$prior/source.json"
for name in canonical-invocation.json canonical-controller-original.log local-container-state-original.json local-original-exit.log local-canonical; do
    test -L "$name"
    mv "$name" "$prior/$name"
done
cp "$review/local-timing-diagnosis.json" "$review/local-timing-cgroup-observation.log" "$review/local-timing-path-reviewed.patch" "$prior/"
python - "$prior" <<'PY'
from pathlib import Path
from hashlib import file_digest
import json,sys
prior=Path(sys.argv[1])
root=(prior/'local-canonical').resolve()
source=json.loads((prior/'source.json').read_text())
result=json.loads((root/'result.json').read_text())
assert result['head']==source['candidate'] and result['tree']==source['tree']
assert result['passed'] is False and result['exit_code']!=0
observed=[json.loads(line) for line in (root/'tests.jsonl').read_text().splitlines()]
exceptions=[row for row in observed if row['event'] not in {'start','stop'}]
assert len(exceptions)==1 and exceptions[0]['event']=='failure', exceptions
assert exceptions[0]['test'].endswith('.test_slow_team_hq_does_not_block_lightweight_request')
assert 'not less than 100' in exceptions[0]['error_text']

records={}
for path in sorted(root.rglob('*')):
    if path.is_file() and not path.is_symlink():
        with path.open('rb') as handle: records[str(path.relative_to(root))]=file_digest(handle,'sha256').hexdigest()
state=json.loads((prior/'local-container-state-original.json').read_text())
receipt=dict(source=source,original_storage=str(root),original_sha256=records,state=state,result=result,exceptions=exceptions,
             reason='Completed local canonical attempt failed its unchanged 100 ms scheduling assertion. The same exact source passed hosted canonical. This original attempt remains failed.')
(prior/'completed-failed-local-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(result)
PY
scratch=$(mktemp -d /tmp/dtos-2346-scheduling-replay.XXXXXXXX)
mkdir "$scratch/tmp" "$scratch/validation"
cat > "$scratch/replay.py" <<'PY'
from pathlib import Path
import unittest
from tests.test_team_headquarters import TeamHeadquartersRequestSchedulingTests

class ObserveTiming(TeamHeadquartersRequestSchedulingTests):
    def assertLess(self, a, b, msg=None):
        if b == 100:
            print(f'Lightweight request measured {a:.3f} ms, required below {b} ms.', flush=True)
        return super().assertLess(a, b, msg)

print('Resource limits', {name: Path('/sys/fs/cgroup',name).read_text().strip() for name in ('memory.max','memory.swap.max','cpu.max')}, flush=True)
cases=unittest.TestSuite(ObserveTiming('test_slow_team_hq_does_not_block_lightweight_request') for _ in range(16))
result=unittest.TextTestRunner(verbosity=2).run(cases)
raise SystemExit(0 if result.wasSuccessful() else 1)
PY
set +e
docker run --rm --init --memory=2g --memory-swap=2g --cpus=2 --network=none --user 1000:1000 -v "$scratch/tmp":/tmp -e HOME=/tmp -e PYTHONPATH=/app -v /workspace/dtos:/app:ro -v "$scratch/validation":/app/.validation -v "$scratch/replay.py":/replay.py:ro -w /app dtos-canonical-release:validation python /replay.py > "$scratch/scheduling-original.log" 2>&1
replay_status=$?
set -e
cp "$scratch/scheduling-original.log" local-scheduling-replay-original.log
printf '%s\n' "$replay_status" > local-scheduling-replay-exit.log
test "$replay_status" = 0
rg -q '^OK$' local-scheduling-replay-original.log
rg -q 'Ran 16 tests in' local-scheduling-replay-original.log
exec python launch-local.py
