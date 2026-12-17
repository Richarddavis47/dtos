#!/usr/bin/env bash
set -euo pipefail
base=/workspace/release2346/release
publisher=/workspace/release2346/publisher-stage
cd "$base"
for receipt in local-verified.json host-canonical-verified.json hosted-artifacts-verified.json supplemental-exact-ready.json manual-visual-review-ready.json; do
    test -s "$receipt"
done
review=$(cat /tmp/dtos-2346-recovered-pointer)
cp "$review/assemble-customer-acceptance.py" "$base/assemble-customer-acceptance.py"
spool=$(cat /tmp/dtos-2346-current-native-pointer)
cp "$spool/hosted-my-team-final-original.log" "$base/hosted-my-team-final-original.log"
if ! test -s normalized-customer-acceptance/manifest.json; then python assemble-customer-acceptance.py; fi
if ! test -s recovery-verified.json; then
    transport=$(mktemp -d /tmp/dtos-2346-release-transport.XXXXXXXX)
    printf '%s\n' "$transport" > release-transport-directory
    DTOS_RELEASE_TRANSPORT="$transport" python prepare-evidence-packet.py
fi
if ! test -s draft-original.json; then python release-admin.py draft; fi
if ! test -s publisher-plan-final.json; then python finalize-plan.py "$(jq -r .id draft-original.json)"; fi
if ! test -s publisher-controls-original.log; then
    (cd "$publisher" && PYTHONDONTWRITEBYTECODE=1 /workspace/dtos/.venv/bin/python -m unittest -v tests.test_release_publisher) > publisher-controls-original.log 2>&1
fi
rg -q 'Ran 184 tests in' publisher-controls-original.log
tail -2 publisher-controls-original.log | rg -q '^OK$'
if ! test -s publisher-branch-receipt.json; then
    (
        cd "$publisher"
        git add .github/workflows/canonical-release-recovery.yml tools/release/publish.py tests/test_release_publisher.py .github/release-plans/
        git diff --cached --check
        git commit -m 'Guard and verify DTOS build 2346 publication'
        git push origin release/2346-actions-publisher
        git log -1 --format='%H %T'
    ) > publisher-branch-original.log
    python - <<'PY'
from pathlib import Path
import json, subprocess
stage='/workspace/release2346/publisher-stage'
sha,tree=subprocess.check_output(['git','-C',stage,'rev-parse','HEAD','HEAD^{tree}'],text=True).splitlines()
remote=subprocess.check_output(['git','-C',stage,'ls-remote','origin','refs/heads/release/2346-actions-publisher'],text=True).split()[0]
assert sha==remote
source=json.loads(Path('source.json').read_text())
Path('publisher-branch-receipt.json').write_text(json.dumps(dict(source=source,commit=sha,tree=tree),indent=2)+'\n')
PY
fi
if ! test -s guarded-prepare-run.json; then python dispatch-phase.py prepare; fi
