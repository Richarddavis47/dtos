#!/bin/bash
set -euo pipefail
root=/workspace/2295-pick-tiers
checkout=/workspace/dtos-trade-evidence-2291
cd "$checkout"
base=$(jq -er .baseline "$root/source-final.json")
head=$(jq -er .candidate "$root/source-final.json")
test "$(git rev-parse HEAD)" = "$head"
test -z "$(git status --porcelain)"
toolchain=$(cat "$root/release/toolchain-root.txt")
mounts=()
for path in /usr/local /usr/bin /usr/lib /usr/share /etc/chromium.d /etc/fonts; do mounts+=(--mount "type=bind,source=$toolchain$path,target=$path,readonly"); done
for mode in before after; do
    origin="$root/render-$mode"
    mkdir "$origin"
    scratch=$(mktemp -d /tmp/dtos-2295-render.XXXXXX)
    mkdir "$scratch/validation"
    args=()
    baseline_flag=0
    if test "$mode" = before; then
        baseline_flag=1
        while IFS= read -r file; do
            case "$file" in tests/*|*.md) continue ;; esac
            local_file="$origin/released-bytes/$file"
            mkdir -p "$(dirname "$local_file")"
            git show "$base:$file" > "$local_file"
            args+=(-v "$local_file:/app/$file:ro")
        done < <(git diff --name-only "$base" "$head")
    fi
    cp tests/test_dynamic_pick_tiers.py "$origin/evidence-browser.py"
    if test "$mode" = before; then
        sed -i -e 's/, pick_price_text//' -e '/^from src.core.intelligence.pick_context import publish_pick_context$/d' "$origin/evidence-browser.py"
    fi
    # Only the controlled browser harness receives the public captured player-price distribution.
    python - "$origin/evidence-browser.py" <<'PY'
from pathlib import Path
import sys
f=Path(sys.argv[1])
s=f.read_text()
key="    prepare_market_normalization(market)\n"
addition="""    import json
    with open('/source-fc.json') as stream:
        source_prices = json.load(stream)
    market['providers']['FantasyCalc'] = {
        str(row['player']['sleeperId']): {'value': row['value']} for row in source_prices
        if row['player']['position'] != 'PICK' and row['player']['sleeperId'] is not None and row.get('value') is not None}
"""
assert s.count(key)==1
s=s.replace(key,addition+key)
end="            finally:\n                browser.close()"
refresh='''                if not baseline:
                    from src.core.valuation_intelligence.engine import build_valuation_intelligence
                    before_generation=market.identity()['market_generation']
                    data=deepcopy(data)
                    mover=next(team for team in data['teams'] if team['roster_id']==1)
                    mover['points_for']=2500
                    publish_pick_context(data)
                    state['data']=data
                    data['valuation_intelligence']=build_valuation_intelligence(data,state)
                    updated=cache.get(data,state,store,'league-1')
                    self.assertNotEqual(before_generation,updated.identity()['market_generation'])
                    changed_price=canonical_pick_market(pick(data,1),data['market_data'])['normalized_market_price']
                    self.assertLess(changed_price,prices[1])
                    page=browser.new_page(viewport={'width':390,'height':844})
                    page.route('**/*',transport)
                    page.goto('https://dtos.test/market?position=PICK&q=2027+round+1')
                    item=page.locator('[data-asset-id="pick:2027:1:1"]').inner_text()
                    self.assertIn('Late estimate',item)
                    self.assertIn(str(changed_price),item)
                    self.assertIn('Week3 is a bigger joke',item)
                    if evidence:
                        page.screenshot(path=str(Path(evidence)/'market-1-after-standings-move-390.png'),full_page=True)
                    page.close()
'''
assert s.count(end)==1
f.write_text(s.replace(end,refresh+end))
PY
    printf '%s\n' "$base $head $mode" > "$origin/source-scope.txt"
    docker run --rm --init --network=none --memory=2g --memory-swap=2g --cpus=2 --user 1000:1000 "${mounts[@]}" \
        -e HOME=/tmp -e PYTHONPATH=/app -e PYTHONDONTWRITEBYTECODE=1 -e DTOS_CHROMIUM_EXECUTABLE=/usr/bin/chromium \
        -e DTOS_PICK_TIER_EVIDENCE=/evidence -e "DTOS_TIER_BASELINE=$baseline_flag" \
        -v "$scratch:/tmp" -v "$scratch/validation:/app/.validation" -v "$checkout:/app:ro" \
        -v "$origin/evidence-browser.py:/replay.py:ro" -v "$root/fc.raw:/source-fc.json:ro" -v "$origin:/evidence" "${args[@]}" \
        -w /app python:3.14.3-slim-bookworm sh -c 'set -e; cat /sys/fs/cgroup/memory.max; python -c "import runpy, sys, unittest; ns=runpy.run_path(\"/replay.py\"); suite=unittest.defaultTestLoader.loadTestsFromTestCase(ns[\"DynamicPickTierBrowserTests\"]); sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())"; cat /sys/fs/cgroup/memory.events' > "$origin/original.log" 2>&1
    grep -q '^oom_kill 0$' "$origin/original.log"
done
