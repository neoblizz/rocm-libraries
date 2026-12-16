#!/usr/bin/env bash
# Usage: strip.sh verify|bench|cost [q128|down128|gate128|gate512 ...]
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export REMAP_SESSION=codex-remap-r2 PYTHONDONTWRITEBYTECODE=1
action=${1:?expected verify, bench or cost}
shift
case "$action" in
    verify)
        "$here/panels.py" check >"$HOME/pt-data/$REMAP_SESSION/compare.log"
        "$here/strips.py" check >"$HOME/pt-data/$REMAP_SESSION/strip-compare.log"
        ;;
    bench|cost) ;;
    *) exit 2 ;;
esac
plan=$("$here/strip_replay.py" plan "$action" "$@")
while read -r name chunk; do
    [[ -n $name ]] || continue
    "$here/locked.sh" "$here/strip_replay.py" "$action" "$name" "$chunk"
    sleep 0.25
done <<<"$plan"
