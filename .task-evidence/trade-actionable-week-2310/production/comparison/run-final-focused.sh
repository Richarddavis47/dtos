#!/usr/bin/env bash
set -euo pipefail
task=/workspace/release2310
candidate=$(jq -r '.candidate' "$task/release/source.json")
tree=$(jq -r '.tree' "$task/release/source.json")
test "$(git rev-parse HEAD)" = "$candidate"
test "$(git rev-parse 'HEAD^{tree}')" = "$tree"
test -z "$(git status --porcelain)"
docker run --rm --init --memory 2g --memory-swap 2g --cpus 2 --network none --user "$(id -u):$(id -g)"   -e HOME=/tmp -e DTOS_ACTIONABLE_WEEK_EVIDENCE=/output -e PYTHONDONTWRITEBYTECODE=1   -v /workspace/dtos:/app:ro -v "$task/after:/output" -w /app dtos-canonical-release:validation   sh -ec 'cat /sys/fs/cgroup/memory.max; python -m unittest -v tests.test_trade_actionable_week tests.test_batch5_trade_horizons tests.test_trade_lineup_detail tests.test_trade_lineup_provenance tests.test_trade_lineup_provenance_browser tests.test_trade_center_browser.TradeCenterBrowserTests.test_multi_asset_edit_adjust_and_repair_execute tests.test_offer_comparison tests.test_trade_walk_away tests.test_trade_response_browser; cat /sys/fs/cgroup/memory.events'   > "$task/after-original.log" 2>&1
test "$(git rev-parse HEAD)" = "$candidate"
test "$(git rev-parse 'HEAD^{tree}')" = "$tree"
test -z "$(git status --porcelain)"
