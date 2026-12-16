#!/usr/bin/env bash
# Usage: paired.sh verify|bench|cost [q128|down128|gate128|gate512 ...]
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export REMAP_SESSION=codex-remap-r2 PYTHONDONTWRITEBYTECODE=1
action=${1:?expected verify, bench or cost}
shift
case "$action" in verify|bench|cost) ;; *) exit 2 ;; esac
"$here/panels.py" check >"$HOME/pt-data/$REMAP_SESSION/compare.log"
plan=$("$here/paired.py" plan "$action" "$@")
while read -r name chunk; do
    [[ -n $name ]] || continue
    "$here/locked.sh" "$here/paired.py" "$action" "$name" "$chunk"
    sleep 0.25
done <<<"$plan"
