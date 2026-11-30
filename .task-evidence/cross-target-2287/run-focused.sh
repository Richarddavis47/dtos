#!/usr/bin/env bash
set -euo pipefail
app=/workspace/dtos-cross-target-2287
home=/workspace/2287-cross-target
toolchain=$(cat /workspace/2286-walk-away/toolchain-root.txt)
mnt=()
for item in /usr/local /usr/bin /usr/lib /usr/share /etc/chromium.d /etc/fonts; do mnt+=(--mount "type=bind,source=$toolchain$item,target=$item,readonly"); done
scratch=$(mktemp -d /dev/shm/dtos-2287-focused.XXXXXX)
out=$home/focused/$1
mkdir "$out"
docker run --rm --init --memory=2g --memory-swap=2g --cpus=2 --network=none --user "$(id -u):$(id -g)" "${mnt[@]}"     -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 -e DTOS_CHROMIUM_EXECUTABLE=/usr/bin/chromium -e NODE_OPTIONS=--max-old-space-size=256     -e DTOS_CROSS_TARGET_EVIDENCE=/evidence -v "$app:/app:ro" -v "$scratch:/tmp" -v "$out:/evidence" -w /app     python:3.14.3-slim-bookworm sh -c 'cat /sys/fs/cgroup/memory.max; python -m ruff check --no-cache tests/test_cross_target_comparison.py && python -m unittest -v tests.test_cross_target_comparison tests.test_offer_comparison; result=$?; cat /sys/fs/cgroup/memory.peak /sys/fs/cgroup/memory.events; exit "$result"' > "$out/original.log" 2>&1
