#!/usr/bin/env bash
# Create the isolated source checkouts for the DTOS Phase 6E candidate.
# Existing workspaces and files are left alone.
set -euo pipefail

if [[ $# != 1 ]]; then
  printf '%s\n' 'Usage: bash stage-source.sh NEW_RECOVERY_DIRECTORY' >&2
  exit 2
fi

recovery_dir=$1
if [[ -e "$recovery_dir" || -L "$recovery_dir" ]]; then
  printf '%s\n' "Choose a path that does not exist: $recovery_dir" >&2
  exit 2
fi

mkdir -- "$recovery_dir"
recovery_dir=$(cd -- "$recovery_dir" && pwd -P)
remote=https://github.com/Richarddavis47/dtos.git

check_out_exact() {
  local target=$1
  local commit=$2
  local expected_tree=$3

  git init -q "$target"
  git -C "$target" remote add origin "$remote"
  git -C "$target" fetch --depth=1 --no-tags origin "$commit"
  git -C "$target" -c advice.detachedHead=false checkout --detach FETCH_HEAD
  test "$(git -C "$target" rev-parse HEAD)" = "$commit"
  test "$(git -C "$target" rev-parse 'HEAD^{tree}')" = "$expected_tree"
  test -z "$(git -C "$target" status --porcelain)"
  printf '%s %s %s\n' "$target" "$commit" "$expected_tree"
}

df -h "$recovery_dir"
df -i "$recovery_dir"
for key in memory.max memory.current memory.events; do
  if [[ -r "/sys/fs/cgroup/$key" ]]; then
    printf '%s\n' "/sys/fs/cgroup/$key"
    cat "/sys/fs/cgroup/$key"
  fi
done
check_out_exact "$recovery_dir/baseline" \
  fde8fa781eacae33c7952dec3a6e17a6eaf7de34 d933c57582d6fb749902e3a0f74cef73d581b257
check_out_exact "$recovery_dir/candidate" \
  63264b390c6e7b5c311df91e001fb0c9945bf6f0 77d11456501fc72f23019b1fad54afdd034a807f

printf '%s\n' 'Host diagnostics are a preflight. Record cgroup memory.max and memory.swap.max from inside the validation container.'
