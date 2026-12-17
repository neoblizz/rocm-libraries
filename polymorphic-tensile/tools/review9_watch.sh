#!/usr/bin/env bash
# Usage: tools/review9_watch.sh SNAPSHOTS.tsv [rounds] (record fork refs, not local committer times).
set -eu
output=${1:?snapshot file required}
for ((round=0; round<${2:-1}; round++)); do
    if refs=$(git ls-remote --heads origin pt/claude-steer-9 pt/codex-{perfwave9,busyrate9,gfx1201-9,handoff9,tool-graphfix9} 'pt/handoff-*' 2>/dev/null); then
        stamp=$(date -u +%FT%TZ)
        awk -v stamp="$stamp" '{print stamp "\t" $2 "\t" $1}' <<< "$refs" >> "$output"
    fi
    if ((round+1 < ${2:-1})); then sleep 60; fi
done
