#!/usr/bin/env bash
set -euo pipefail
toolchain=$(cat /workspace/2289-player-evidence/release/toolchain-root.txt)
root=/workspace/2297-pick-trade-audit
scratch=$(mktemp -d /tmp/dtos-2297-replay.XXXXXX)
mounts=()
if [[ "${DTOS_REPLAY_BASELINE:-0}" == 1 ]]; then
  for path in src/core/intelligence/pick_context.py src/core/data_platform/pick_quotes.py; do mounts+=(-v "$root/baseline-source/${path##*/}:/app/$path:ro"); done
fi
for path in /usr/local /usr/bin /usr/lib /usr/share /etc/chromium.d /etc/fonts; do mounts+=(--mount "type=bind,source=$toolchain$path,target=$path,readonly"); done
docker run --rm --init --memory=2g --memory-swap=2g --cpus=2 --network=none --user 1000:1000 "${mounts[@]}" \
  -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/app -e DTOS_REPLAY_SHOP="${DTOS_REPLAY_SHOP:-1}" \
  -v "${1:-/workspace/dtos-trade-evidence-2291}:/app:ro" -v "$root:/evidence:ro" -v "$scratch:/tmp" -w /app python:3.14.3-slim-bookworm python /evidence/replay.py
