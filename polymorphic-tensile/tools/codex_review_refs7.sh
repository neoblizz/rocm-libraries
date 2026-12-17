#!/usr/bin/env bash
# Usage: tools/codex_review_refs7.sh [STEERING_SHA SPLIT_SHA USO_SHA] (fetch and inspect; no checkout)
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $# != 0 && $# != 3 ]]; then echo 'Expected zero or three previous tips' >&2; exit 2; fi
if [[ -f sessions/codex-review-7/ORCHESTRATOR.md ]]; then
    cat sessions/codex-review-7/ORCHESTRATOR.md
else
    echo 'No steering file.'
fi
git fetch -q origin
base=origin/polymorphic-tensile
date -Is
git log -1 --format='base %h' "$base"
pattern=$(sed -nE 's/^P=.*printf %s ([a-zA-Z0-9+=/]+) .+$/\1/p' orchestration/finalize-history.sh | base64 -d)
[[ -n "$pattern" ]]
for name in graph-steer-6 codex-splitcost codex-usotail codex-review-7; do
    ref="origin/pt/$name"
    tip=$(git rev-parse --verify "$ref^{commit}")
    git merge-base --is-ancestor d611b122582 "$tip"
    status=$(git show "$tip:polymorphic-tensile/sessions/$name/STATUS.md")
    phase=$(rg '^Phase: [A-Z]+$' <<< "$status")
    [[ $(wc -l <<< "$phase") == 1 ]]
    hits=$(git log -p --format='%B' "$base..$tip" -- :/ | awk -v pat="$pattern" '
        tolower($0) ~ ("(^|[^a-zA-Z0-9_])(" pat ")([^a-zA-Z0-9_]|$)") {n++} END {print n+0}')
    printf '%s %.11s %s host_hits=%s\n' "$name" "$tip" "$phase" "$hits"
    [[ $hits == 0 ]] || exit 3
    if git log --name-only --format= "$base..$tip" -- :/ | rg 'sessions/[^/]+/(PROMPT\.md|ORCHESTRATOR\.md|STOP)$'; then
        exit 4
    fi
    if [[ $# != 0 ]]; then
        before=$(git rev-parse --verify "$1^{commit}")
        shift
        if [[ $before == "$tip" ]]; then continue; fi
        git merge-base --is-ancestor "$before" "$tip"
        git log --reverse --format='%h %cI %s' "$before..$tip" | tail -12
        git diff --shortstat "$before..$tip" -- :/
    fi
    tail -5 <<< "$status"
done
