#!/usr/bin/env bash
set -euo pipefail
base=/workspace/release2346/release
evidence=/workspace/release2346/evidence
review=$(cat /tmp/dtos-2346-recovered-pointer)
spool=$(cat /tmp/dtos-2346-current-native-pointer)
pr_source=$(jq -r .candidate "$base/source.json")
cd "$base"
while ! { test -s local-container-cleanup.json && test -s "$spool/hosted-artifacts-verified.json"; }; do
    if test -s local-original-exit.log && [ "$(cat local-original-exit.log)" != 0 ]; then
        printf 'Current-source local canonical validation ended unsuccessfully. Original evidence remains available.\n'
        exit 1
    fi
    test "$pr_source" = "$(jq -r .candidate source.json)"
    sleep 30
done
for name in validation-runs.json hosted-final-records.json hosted-final-records-original-private.json artifact-download-queue.json host-canonical-verified.json hosted-artifacts-verified.json customer-test-population-final.json source-health-test-inventory.json current-native-sidecar-provenance.json product-test-counts.json product-count-reconciliation.json readable-product-original partner-history team-need protections; do
    test -e "$spool/$name"
    test -e "$name" || ln -s "$spool/$name" "$name"
done
if ! test -s local-verified.json; then python verify-local-canonical.py; fi
for name in run-capture-command.py retained-history-probe.py next-package-replay.py owner-access-check.py independent-production-smoke.py live-public-demo-smoke.py verify-public-attachments.py final-live-proof.sh merged-startup-check.py publish-scout.py reconcile-pr-release.py verify-planning-static.py prepare-evidence-packet.py mark-candidate-gates.py render-final-report.py candidate-evidence-receipt.json SCOUT_TASK_DRAFT.md baseline-readiness-original.json match-index.json original-visual-receipts.json sitewalk-resource-original.jsonl; do
    cp "$review/$name" "$base/$name"
done
for name in phase3-audit.md route-state-matrix.md route-inventory-receipt.json candidate.patch candidate.patch.sha256 candidate-changed-paths.txt candidate-static-assets.json; do
    test -e "$name" || ln -s "$evidence/$name" "$name"
done
cp "$evidence/recovered-product-original.log" "$base/recovered-product-original.log"
cp "$evidence/retained-language-original.log" "$base/retained-language-original.log"
cp "$evidence/retained-coverage-original.log" "$base/retained-coverage-original.log"
cp "$evidence/recovery-manager-navigation-first-original.log" "$base/prior-attempts/manager-navigation-first-original.log"
cp "$evidence/recovery-manager-grades-original.log" "$base/recovery-manager-grades-original.log"
cp "$evidence/recovery-manager-lineup-first-original.log" "$base/prior-attempts/manager-lineup-first-original.log"
cp "$evidence/recovery-product-history-original.log" "$base/prior-attempts/recovery-product-history-original.log"
cp "$evidence/recovery-combined-history-diagnosis-original.log" "$base/prior-attempts/recovery-combined-history-diagnosis-original.log"
cp "$evidence/recovery-history-diagnosis-original.log" "$base/prior-attempts/recovery-history-diagnosis-original.log"
cp "$evidence/recovery-combined-history-fixed-original.log" "$base/recovery-combined-history-fixed-original.log"
cp "$evidence/recovery-projection-conflict-original.log" "$base/recovery-projection-conflict-original.log"
cp "$evidence/recovery-manager-lineup-original.log" "$base/recovery-manager-lineup-original.log"
cp "$evidence/recovery-market-original.log" "$base/recovery-market-original.log"
cp "$evidence/recovery-chain-original.log" "$base/recovery-chain-original.log"
cp "$evidence/after/recovery-chain/tooling-tests.jsonl" "$base/recovery-chain-tooling-tests.jsonl"
cp "$review/STATUS_AND_RECOVERY.md" "$base/RESUME.md"
python - "$review/STATUS_AND_RECOVERY.md" <<'PY'
from pathlib import Path
import sys
rows=[row for row in Path(sys.argv[1]).read_text().splitlines() if row.startswith('|')]
assert len(rows)==18 and sum(row.split('|')[1].strip().split('.')[0].isdigit() for row in rows)==16
Path('requirement-checklist.md').write_text('# DTOS customer experience acceptance\n\n'+'\n'.join(rows)+'\n')
PY
cat > pr-initial-description.md <<'MD'
## Customer experience update

The manual Trade review keeps the original asset names, prices, draft pick identity and assessment when you return from franchise history. Trade and lineup cards put the decision and main concern first. Market comparisons show recorded prices and dates. Phone layouts and recovery guidance have been tested with disposable leagues.

MD
cat > prior-attempts-notes.md <<'MD'
# Retained attempts

The exact released tree reproduced the Trade return defect. Other earlier attempts exposed the compact Market response contract, missing Saved connection wording, phones with clipped chooser labels, and two outdated weekly report assertions. Their original records remain in this package where recovered, with earlier matched evidence on the separate evidence branch.

The Cloud executor disconnected during local canonical validation of source 89464880. The prior container exited 255 and its volatile mount was unavailable after recovery. Its original inspection receipt and the observed failure excerpt are retained separately. The original full hosted Product console for bd8f000e shows the eight failed browser assertions. The focused 11-case recovery passed. The final mandatory records below are bound to the checked source and complete executions.
MD
mkdir -p phase3-matched/before phase3-matched/after
cp "$evidence/before/capped/"* phase3-matched/before/
cp "$evidence/after/recovery-chain/restoration/"* phase3-matched/after/
cp "$evidence/dtos-2346-independent-arithmetic.json" phase3-matched/
cp /workspace/release2345/release/baseline-readonly-access.json "$base/baseline-readonly-access-preceding-release.json"
python - <<'PY'
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from pathlib import Path
import json, os
paths=['/api/inspect/live','/api/inspect/operations/identity']
key=os.environ.get('DTOS_CLOUD_INSPECTION_AUTH')
checks=[]
if key:
    for path in paths:
        try:
            with urlopen(Request('https://dtos.onrender.com'+path,headers={'X-DTOS-Inspection-Auth':key}),timeout=12) as r:
                checks.append({'path':path,'status':r.status})
        except HTTPError as exc:
            checks.append({'path':path,'status':exc.code})
        except OSError as exc:
            checks.append({'path':path,'status':None,'network_error':type(exc).__name__})
Path('baseline-readonly-access.json').write_text(json.dumps({'checked_at':datetime.now(timezone.utc).isoformat(),'read_only':True,'signed_in_browser_access':False,'checks':checks},indent=2)+'\n')
PY
for id in 50114277269 50117582988 50117583023 50129023344 50131604947 50134317352 50134317478 50142960751 50142960849 50144175290 50144175321 50152250995 50155323019 50155322968; do
    gh api "repos/Richarddavis47/dtos/actions/runs/$id" --jq '{id,status,conclusion,head_sha,run_attempt,html_url}' > "prior-attempts/hosted-metadata/$id-final.json"
done
python prepare-canonical-harness.py --check-only > final-harness-byte-check.json
if ! test -s supplemental-exact-ready.json; then exec bash queue-phase2-supplementals.sh; fi
