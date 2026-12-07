#!/usr/bin/env bash
set -euo pipefail
cd /workspace/release2310/timeout-evidence
image=$(jq -er .image ../release/canonical-invocation.json)
for profile in "$@"; do
    if [[ "$profile" == old ]]; then src=/workspace/dtos; else src=/workspace/release2310/timeout-trial; fi
    git -C "$src" rev-parse HEAD HEAD^{tree} > "$profile-source.txt"
    test -z "$(git -C "$src" status --porcelain)"
    mkdir "$profile-evidence"
    set +e
    docker run --rm --init --memory 2g --memory-swap 2g --cpus 2 --network none --user "$(id -u):$(id -g)" \
        -e HOME=/tmp -e NODE_OPTIONS=--max-old-space-size=256 -e DTOS_CHROMIUM_EXECUTABLE=/usr/bin/chromium \
        -e DTOS_TRADE_RESPONSE_EVIDENCE=/output -v "$src:/app:ro" -v "$PWD/$profile-evidence:/output" \
        -v "$PWD/controlled-dispatch.py:/control.py:ro" -w /app "$image" python /control.py > "$profile-original.log" 2>&1
    code=$?
    set -e
    printf '%s\n' "$code" > "$profile-exit.log"
done
test "$(cat old-exit.log)" = 1
test "$(cat corrected-exit.log)" = 0
test "$(jq 'length' corrected-evidence/timeout-browser.json)" = 4
