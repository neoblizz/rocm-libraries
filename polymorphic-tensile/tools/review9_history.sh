#!/usr/bin/env bash
# Usage: tools/review9_history.sh [session ...] (local origin snapshot, counts only).
set -euo pipefail
cd "$(dirname "$0")/.."
export LC_ALL=C
old=$(cat "$HOME/pt-local/old-polymorphic-tensile-tip.txt")
eval "$(grep -m1 '^P=' orchestration/finalize-history.sh)"
patterns='(gh[pousr]_[a-zA-Z0-9]{30,}|github_pat_[a-zA-Z0-9_]{40,}|AKIA[A-Z0-9]{16}|sk-[a-zA-Z0-9_-]{32,}|-----BEGIN ([A-Z0-9 ]+ )?PRIVATE KEY-----|[Aa]uthorization: [Bb]earer [[:alnum:]_.-]{16,}|[[:alpha:]]+://[^/[:space:]]+:[^/[:space:]]+@|(^|[^0-9.])([0-9]{1,3}\.){3}[0-9]{1,3}([^0-9.]|$)|/home/[[:alnum:]_.-]+/|[[:alnum:]_.-]+@[[:alnum:]_.-]+\.[[:alpha:]]{2,})'
if (($# == 0)); then
    set -- claude-steer-9 codex-{perfwave9,busyrate9,gfx1201-9,handoff9,tool-graphfix9,review-10}
fi
for name; do
    ref=$(git rev-parse "origin/pt/$name")
    base=17645748406
    phase=product
    if [[ $name == handoff-* ]]; then
        base=9adc6cf7502
    else
        phase=$(git show "$ref:polymorphic-tensile/sessions/$name/STATUS.md" | awk '/^Phase: / {print $2}')
    fi
    git merge-base --is-ancestor "$base" "$ref"
    if git merge-base --is-ancestor "$old" "$ref"; then echo "old base: $name"; exit 1; fi
    hits=$(git log --format= -p -m --no-ext-diff "$base..$ref" | awk '/^\+/ && !/^\+\+\+ /' |
        grep -Eci "$P|$patterns" || test "$?" = 1)
    printf '%s %.11s %s flagged_lines=%s\n' "$name" "$ref" "$phase" "$hits"
done
