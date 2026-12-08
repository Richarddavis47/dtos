#!/usr/bin/env bash
set -euo pipefail
cd /workspace/dtos
base=/workspace/release2311
candidate=$(jq -er .candidate "$base/release/source.json")
tree=$(jq -er .tree "$base/release/source.json")
test "$(git rev-parse HEAD)" = "$candidate"
test "$(git rev-parse HEAD^{tree})" = "$tree"
test -z "$(git status --porcelain)"
image=$(jq -er .image "$base/release/canonical-invocation.json")
docker run --rm --init --memory 2g --memory-swap 2g --cpus 2 --network none --user "$(id -u):$(id -g)" \
  -e HOME=/tmp -e DTOS_CHROMIUM_EXECUTABLE=/usr/bin/chromium -e NODE_OPTIONS=--max-old-space-size=256 \
  -e DTOS_MARKET_CLOCK_SCREENSHOTS=/output -e PYTHONDONTWRITEBYTECODE=1 \
  -v /workspace/dtos:/app:ro -v "$base/focused-validation:/app/.validation" -v "$base/focused-screens:/output" \
  -w /app "$image" sh -ec 'cat /sys/fs/cgroup/memory.max; python -m unittest -v tests.test_provider_activation tests.test_trade_time_market_evidence tests.test_market_history_coverage tests.test_market_trend_current_integration tests.test_home_trade_news tests.test_home_news_corrections tests.test_home_trade_news_browser tests.test_market_trend_current_browser tests.test_pick_watch_and_roster_market tests.test_canonical_asset_facts tests.test_market_coverage; cat /sys/fs/cgroup/memory.events' > "$base/exact-focused-original.log" 2>&1
test "$(git rev-parse HEAD)" = "$candidate"
test "$(git rev-parse HEAD^{tree})" = "$tree"
test -z "$(git status --porcelain)"
printf '0\n' > "$base/exact-focused-exit.log"
