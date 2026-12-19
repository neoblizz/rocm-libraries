#!/usr/bin/env bash
# Usage: tools/sweep12p/watch.sh [minutes] — CPU-only notifications, never submits work.
set -euo pipefail
cd "$(dirname "$0")/../.."
steering=sessions/codex-sweep12p/ORCHESTRATOR.md
initial=$(wc -l <"$steering")
receipt=$HOME/pt-data/codex-sweep12p/e1b-d32/exit
pending=0
if [[ -f ${receipt%/*}/pid && ! -f $receipt ]]; then pending=1; fi
catalog() {
    for name in codex-cov12 codex-cov12b; do
        git ls-tree -r "origin/pt/$name" -- "graph/$name" "graph/edits" |
            awk -v name="$name" 'index($4,name) && $4 ~ /(supply|handoff|binding|catalog|aliases|release|edits)/'
    done
}
before=$(catalog)
limit=$((SECONDS + 60 * ${1:-25}))
cut=$(date -d '2026-12-18 15:00:00 -0800' +%s)
while ((SECONDS < limit && $(date +%s) < cut)); do
    if ((pending)) && [[ -f $receipt ]]; then
        tools/cover11/cpu.sh python3 -B tools/sweep12p/receipt.py handoff
        break
    fi
    if [[ $(wc -l <"$steering") != "$initial" ]]; then
        tail -n "+$((initial+1))" "$steering"
        break
    fi
    git fetch -q origin pt/codex-cov12 pt/codex-cov12b
    after=$(catalog)
    if [[ $after != "$before" ]]; then
        diff -u <(echo "$before") <(echo "$after") || :
        break
    fi
    sleep "$((cut - $(date +%s) < 45 ? cut - $(date +%s) : 45))"
done
date -Is
for name in codex-cov12 codex-cov12b; do git log -1 --oneline "origin/pt/$name"; done
