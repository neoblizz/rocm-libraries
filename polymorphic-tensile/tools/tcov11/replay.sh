#!/usr/bin/env bash
# Usage: tools/tcov11/disk.py tools/cover11/cpu.sh bash tools/tcov11/replay.sh [L11|L13|L14]
set -euo pipefail
test /dev/dxg -ef /dev/null
[[ $# -le 1 && ${1:-all} =~ ^(all|L11|L13|L14)$ ]]
cd "$(dirname "$0")/../.."
root=$(git rev-parse --show-toplevel)
gitdir=$(git rev-parse --absolute-git-dir)

replay() (
    group=$1 pin=$2
    tag=${group,,}
    tools/tcov11/disk.py true
    git merge-base --is-ancestor "$pin" origin/pt/codex-tcov11
    echo "replay $group $pin"
    for artifact in "graph/codex-tcov11/held-$tag.json" "graph/edits/codex-tcov11-$tag-forecast.json"; do
        git show "$pin:polymorphic-tensile/$artifact" | cmp - "$artifact"
        orchestration/bin/ptq check-frozen "$artifact"
    done
    scratch=$(mktemp -d "$HOME/pt-data/codex-tcov11/replay-XXXXXXXX")
    trap 'rm -r -- "$scratch"' EXIT
    git -C "$root" archive "$pin" polymorphic-tensile/tools | tar -xC "$scratch"
    for name in shared projects polymorphic-tensile/{graph,orchestration,data}; do
        ln -s "$root/$name" "$scratch/$name"
    done
    cd "$scratch/polymorphic-tensile"
    export GIT_DIR="$gitdir" GIT_WORK_TREE="$scratch" GIT_OPTIONAL_LOCKS=0
    python3 -B -m tcov11.forecast --group "$group"
)

for point in L11:08f1a4d15bf L13:1c3a8ab478b L14:1a2d81f97fe; do
    if [[ ${1:-all} == all || ${1:-all} == "${point%%:*}" ]]; then
        replay "${point%%:*}" "${point#*:}"
    fi
done
