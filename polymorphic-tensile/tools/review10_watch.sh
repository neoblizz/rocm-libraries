#!/usr/bin/env bash
# Usage: tools/review10_watch.sh SNAPSHOTS.tsv [rounds] (observe fork publication, not commit times).
set -eu
output=${1:?snapshot file required}
for ((round=0; round<${2:-1}; round++)); do
    if refs=$(git ls-remote --heads origin pt/claude-steer-10 pt/codex-{ga3-10,eval10,gfx1201-10} pt/handoff-origami-mechanisms); then
        stamp=$(date -u +%FT%TZ)
        awk -v stamp="$stamp" '{print stamp "\t" $2 "\t" $1}' <<< "$refs" >> "$output"
    fi
    if ((round+1 < ${2:-1})); then sleep 30; fi
done
