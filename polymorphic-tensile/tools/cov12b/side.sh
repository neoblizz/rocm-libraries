#!/usr/bin/env bash
# Usage: tools/cover11/cpu.sh tools/cov12b/side.sh selector|pack [--source]
set -euo pipefail
test /dev/dxg -ef /dev/null
[[ $1 == selector || $1 == pack ]]
root=$(git rev-parse --show-toplevel)
data=$HOME/pt-data/codex-cov12b
dest=$data/side-$1
mkdir -p "$data"
scratch=$(mktemp -d "$data/build-XXXXXXXX")
trap 'rm -r -- "$scratch"' EXIT
tools/tcov11/prepare.sh "$scratch/src" abi4m >/dev/null
patch --batch --fuzz=0 -s -p1 -d "$scratch/src" <tools/cov12b/side.patch
if [[ $1 == selector ]]; then
    patch --batch --fuzz=0 -s -p1 -d "$scratch/src" <tools/tcov11/selector.patch
    patch --batch --fuzz=0 -s -p1 -d "$scratch/src" <tools/cov12b/side-selector.patch
fi
cd "$scratch/src"
if [[ ${2-} == --source ]]; then sha256sum pack.cpp | cut -c1-64; exit; fi
bash pack.sh "$root" "$HOME/pt-data/codex-splitcost/build-gfx942" >receipt
mkdir -p "$dest"
install -m 755 pack "$dest/pack"
install -m 644 receipt "$dest/receipt"
cat receipt
