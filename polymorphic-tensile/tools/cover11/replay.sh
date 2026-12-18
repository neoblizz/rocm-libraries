#!/usr/bin/env bash
# Usage: tools/cover11/cpu.sh tools/cover11/replay.sh L3 (from polymorphic-tensile/).
set -euo pipefail
test /dev/dxg -ef /dev/null
[[ $1 =~ ^L[3-7]$ ]]
base=$PWD
artifact="graph/cover11/held-${1,,}.json"
pin=$(git log --format=%H --diff-filter=A -- "$artifact")
[[ $pin =~ ^[a-f0-9]{40}$ ]]
git merge-base --is-ancestor "$pin" origin/pt/codex-cover11
git diff --exit-code --quiet "$pin" -- "$artifact" "graph/edits/codex-cover11-${1,,}-forecast.json"
scratch=$(mktemp -d)
trap 'rm -r -- "$scratch"' EXIT
git -C .. archive "$pin" -- polymorphic-tensile/tools | tar -xC "$scratch"
ln -s "$base"/{graph,data,orchestration} "$scratch/polymorphic-tensile/"
ln -s "$base"/../{shared,projects} "$scratch/"
GIT_DIR=$(git rev-parse --absolute-git-dir)
export GIT_DIR GIT_WORK_TREE="$scratch"
cd "$scratch/polymorphic-tensile"
python3 -B -m cover11.forecast "$1"
