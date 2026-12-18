#!/usr/bin/env bash
# Usage: tools/review10_next.sh [seconds] (stop on steering or a new peer push).
set -eu
cd "$(dirname "$0")/.."
steering=sessions/codex-review-11/ORCHESTRATOR.md
refs=(refs/remotes/origin/pt/{claude-steer-10,codex-eval10,codex-ga3-10,codex-gfx1201-10,handoff-origami-mechanisms})
state() {
    git for-each-ref --format='%(objectname)' "${refs[@]}"
    if [[ -f $steering ]]; then sha256sum "$steering"; fi
}
before=$(state)
limit=$((SECONDS + ${1:-300}))
while (( SECONDS < limit )); do
    if [[ $(state) != "$before" ]]; then break; fi
    sleep 15
done
git fetch -q --no-write-fetch-head origin
date -Is
git for-each-ref --format='%(refname:short) %(objectname:short) %(subject)' "${refs[@]}"
if [[ -f $steering ]]; then tail -7 "$steering"; fi
