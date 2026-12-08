#!/usr/bin/env bash
set -euo pipefail
cd /workspace/release2311
image=$(jq -er .image release/canonical-invocation.json)
for phase in before after; do
  if [[ "$phase" == before ]] && test -s before/replay.json; then continue; fi
  key=baseline
  src=/workspace/release2311/baseline
  if [[ "$phase" == after ]]; then key=candidate; src=/workspace/dtos; fi
  mkdir "$phase" "$phase-validation"
  git -C "$src" rev-parse HEAD HEAD^{tree} > "$phase/source.txt"
  test "$(sed -n '1p' "$phase/source.txt")" = "$(jq -er ".$key" release/source.json)"
  test -z "$(git -C "$src" status --porcelain)"
  docker run --rm --init --memory 2g --memory-swap 2g --cpus 2 --network none --user "$(id -u):$(id -g)" \
      -e HOME=/tmp -e DTOS_CHROMIUM_EXECUTABLE=/usr/bin/chromium -e NODE_OPTIONS=--max-old-space-size=256 \
      -e DTOS_REPLAY_PHASE="$phase" -e PYTHONDONTWRITEBYTECODE=1 \
      -v "$src:/app:ro" -v "$PWD/$phase-validation:/app/.validation" -v "$PWD/$phase:/output" \
      -v "$PWD:/control:ro" -w /app "$image" sh -ec 'cat /sys/fs/cgroup/memory.max; python /control/replay.py; cat /sys/fs/cgroup/memory.events' > "$phase-original.log" 2>&1
  test -s "$phase/replay.json"
done
