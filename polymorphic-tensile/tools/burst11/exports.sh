#!/bin/bash
# Usage: bash tools/burst11/exports.sh NEW_DIR (offline, from polymorphic-tensile).
set -euo pipefail
if [[ -e /dev/dxg && ! /dev/null -ef /dev/dxg ]]; then
    exec unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec bash "$@"' _ "$0" "$@"
fi
umask 077
df -B1G --output=avail /
test "$(df -B1 --output=avail / | tail -1)" -ge 4294967296
mkdir "$1"
base=$(realpath "$1")
cd "$(git rev-parse --show-toplevel)"
src=polymorphic-tensile
export HIP_VISIBLE_DEVICES=-1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
eval_pin=a427478d19fc4f93625cc54e24522e896817bcfd
cpu_pin=410a0f6dbe327315df7dbbbc02f4222886d018d9
cover_pin=c9ac5a9fdf8fba8ab39114cff83ca56fcefa7115
add_pin=3ec4a2a3f0dbc29fbba79157281e6c3b0fd9a3e2
objects=$(git rev-parse --path-format=absolute --git-path objects)
shallow=$(git rev-parse --path-format=absolute --git-path shallow)

snapshot() {
    local owner=$1 revision=$2 target=$base/$1
    shift 2
    git merge-base --is-ancestor "$revision" "origin/pt/codex-$owner"
    git init -q "$target"
    printf '%s\n' "$objects" > "$target/.git/objects/info/alternates"
    if [[ -f $shallow ]]; then cp "$shallow" "$target/.git/shallow"; fi
    git -C "$target" update-ref --no-deref HEAD "$revision"
    git archive "$revision" -- "$src/tools" "$src/graph/origami/constants.json" \
        "$src/orchestration/bin/ptq" "$src/orchestration/ledger/frozen.json" "$@" |
        tar -xf - -C "$target"
}

snapshot cpu11 "$cpu_pin" "$src/graph/cpu11/w-pilot.json" "$src/graph/cpu11/w-pilot-forecast.jsonl" \
    "$src/graph/edits/codex-cpu11-w-pilot.json"
(
    cd "$base/cpu11/$src"
    for record in graph/cpu11/w-pilot* graph/edits/codex-cpu11-w-pilot.json; do
        orchestration/bin/ptq check-frozen "$record"
    done
)
snapshot cover11 "$cover_pin"
snapshot add11 "$add_pin" "$src/graph/add11/g1-pilot.json"
panels=(A L3 L4 L5 L6 L7)
paths=("$src/graph/eval11/history.json" "$src/graph/busyrate9/post-rates.json")
for panel in "${panels[@]}"; do
    paths+=("$src/graph/eval11/${panel,,}-"{plan.json,screen.json,kernels.json,packets.tsv,jobs.json,gate.json,release.json,reveal.json})
done
snapshot eval11 "$eval_pin" "${paths[@]}"
git -C "$base/eval11" update-ref refs/remotes/origin/pt/codex-cover11 "$cover_pin"
mkdir "$base/prepared"
cd "$base/eval11/$src"
export PYTHONPATH=tools
for panel in "${panels[@]}"; do
    test "$(df -B1 --output=avail / | tail -1)" -ge 1073741824
    stem=graph/eval11/${panel,,}
    orchestration/bin/ptq check-frozen "$stem-release.json"
    python3 -B -m eval11.jobs bind "$panel"
    python3 -B -m eval11.jobs inputs "$panel" > "$base/prepared/$panel.input"
done
