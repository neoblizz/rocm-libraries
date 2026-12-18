#!/usr/bin/env bash
# Usage: tools/tcov11/disk.py tools/cover11/cpu.sh bash tools/tcov11/selector.sh abi4m|abi4p
set -euo pipefail
test /dev/dxg -ef /dev/null
[[ $1 == abi4m || $1 == abi4p ]]
root=$(git rev-parse --show-toplevel)
data=$HOME/pt-data/codex-tcov11
dest=$data/selector-$1
scratch=$(mktemp -d "$data/selector-build-XXXXXXXX")
trap 'rm -r -- "$scratch"' EXIT
tools/tcov11/prepare.sh "$scratch/source" "$1"
patch --batch --fuzz=0 -p1 -d "$scratch/source" <tools/tcov11/selector.patch
cd "$scratch/source"
bash pack.sh "$root" "$HOME/pt-data/codex-splitcost/build-gfx942" > receipt
mkdir -p "$dest"
install -m 755 pack "$dest/pack"
install -m 644 receipt "$dest/receipt"
cat receipt
