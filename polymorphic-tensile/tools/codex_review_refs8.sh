#!/usr/bin/env bash
# Usage: tools/codex_review_refs8.sh [STEER_SHA UNDERFILL_SHA CHANPHASE_SHA DETAXIS_SHA]
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $# != 0 && $# != 4 ]]; then echo 'Expected zero or four previous tips' >&2; exit 2; fi
steering=sessions/codex-review-8/ORCHESTRATOR.md
if [[ -f $steering ]]; then cat "$steering"; else echo 'No steering file.'; fi
git fetch -q origin
base=$(git rev-parse --verify origin/polymorphic-tensile^{commit})
printf '%s base %.11s\n' "$(date -Is)" "$base"
pattern=$(sed -nE 's/^P=.*printf %s ([a-zA-Z0-9+=/]+) .+$/\1/p' orchestration/finalize-history.sh | base64 -d)
[[ -n $pattern ]]
for name in graph-steer-7 codex-underfill codex-chanphase codex-detaxis codex-review-8; do
    before=${1:-}
    if [[ $# != 0 ]]; then shift; fi
    ref=origin/pt/$name
    if ! tip=$(git rev-parse -q --verify "$ref^{commit}"); then
        echo "$name unpublished"
        [[ -z $before ]]
        continue
    fi
    git merge-base --is-ancestor 6cec8bbf141 "$tip"
    hits=$(git log -p --format='%B' "$base..$tip" -- :/ | awk -v pat="$pattern" '
        tolower($0) ~ ("(^|[^a-zA-Z0-9_])(" pat ")([^a-zA-Z0-9_]|$)") {n++} END {print n+0}')
    bad=$(git log --name-only --format= "$base..$tip" -- :/ | awk '
        NF && ($0 !~ /^polymorphic-tensile\// || /sessions\/[^/]+\/(PROMPT\.md|ORCHESTRATOR\.md|STOP)$/) {n++} END {print n+0}')
    printf '%s %.11s host_hits=%d path_hits=%d ' "$name" "$tip" "$hits" "$bad"
    [[ $hits == 0 && $bad == 0 ]] || exit 3
    path=polymorphic-tensile/sessions/$name/STATUS.md
    status=$(git show "$tip:$path")
    phase=$(rg '^Phase: (SETUP|RESEARCH|BUILD|BENCH|WRITEUP|DONE|BLOCKED)$' <<< "$status")
    [[ $(rg -c '^Phase:' <<< "$status") == 1 ]]
    changed=$(git log -1 --format=%H "$tip" -- ":/$path")
    [[ -n $changed ]]
    printf '%s STATUS %.11s +%s commits\n' "$phase" "$changed" "$(git rev-list --count "$changed..$tip")"
    if [[ -n $before ]]; then
        from=$(git rev-parse --verify "$before^{commit}")
        git merge-base --is-ancestor "$from" "$tip"
        if [[ $from == "$tip" ]]; then continue; fi
        git log --reverse --format='%h %cI %s' "$from..$tip"
        git diff --shortstat "$from..$tip" -- :/
    fi
    tail -5 <<< "$status"
done
