#!/bin/bash
set -euo pipefail
root=/workspace/2294-manager-evidence
checkout=/workspace/dtos-trade-evidence-2291
cd "$checkout"
base=$(jq -er .baseline "$root/source-final.json")
toolchain=$(cat "$root/release/toolchain-root.txt")
mounts=()
for path in /usr/local /usr/bin /usr/lib /usr/share /etc/chromium.d /etc/fonts; do mounts+=(--mount "type=bind,source=$toolchain$path,target=$path,readonly"); done
for mode in before after; do
    origin="$root/render-$mode"
    mkdir "$origin"
    scratch=$(mktemp -d /tmp/dtos-2294-render.XXXXXX)
    mkdir "$scratch/validation"
    args=()
    if test "$mode" = before; then
        for file in app_metadata.py routes/settings.py routes/fois.py static/js/home-opportunities.js; do
            local_file="$origin/$(basename "$file")"
            git show "$base:$file" > "$local_file"
            args+=(-v "$local_file:/app/$file:ro")
        done
    fi
    python - "$root/source-final.json" "$mode" > "$origin/matched-source.json" <<'PY2'
import hashlib, json, subprocess, sys
source=json.load(open(sys.argv[1]))
variant=sys.argv[2]
commit=source['baseline'] if variant=='before' else source['candidate']
expected_tree=source['baseline_tree'] if variant=='before' else source['tree']
actual_tree=subprocess.check_output(['git','rev-parse',commit+'^{tree}'],text=True).strip()
assert actual_tree==expected_tree
files=['app_metadata.py','routes/settings.py','routes/fois.py','static/js/home-opportunities.js']
print(json.dumps({'variant':variant,'candidate_checkout':source['candidate'],'application_routes_source':commit,'tree':actual_tree,
    'scope':'Before substitutes exactly these released application files in the shared fixture harness. After uses the unmodified validated candidate.',
    'sha256':{path:hashlib.sha256(subprocess.check_output(['git','show',commit+':'+path])).hexdigest() for path in files}},indent=2))
PY2
    docker run --rm --init --network=none --memory=2g --memory-swap=2g --cpus=2 --user 1000:1000 "${mounts[@]}" \
        -e HOME=/tmp -e PYTHONPATH=/app -e PYTHONDONTWRITEBYTECODE=1 -e DTOS_CHROMIUM_EXECUTABLE=/usr/bin/chromium \
        -e "EVIDENCE_VARIANT=$mode" -v "$scratch:/tmp" -v "$scratch/validation:/app/.validation" \
        -v "$checkout:/app:ro" -v "$root/matched-render.py:/capture.py:ro" -v "$origin:/evidence" "${args[@]}" \
        -w /app python:3.14.3-slim-bookworm sh -c 'set -e; cat /sys/fs/cgroup/memory.max; python /capture.py; cat /sys/fs/cgroup/memory.events' > "$origin/original.log" 2>&1
    grep -q '^oom_kill 0$' "$origin/original.log"
done
