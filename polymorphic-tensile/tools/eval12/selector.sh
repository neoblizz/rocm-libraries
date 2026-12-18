#!/usr/bin/env bash
# Usage: tools/cover11/cpu.sh tools/eval12/selector.sh x1|x3f|x3s [--source]
set -euo pipefail
test /dev/dxg -ef /dev/null
root=$(git rev-parse --show-toplevel)
data="$HOME/pt-data/codex-eval12"
dest="$data/selector-$1"
scratch=$(mktemp -d "$data/build-XXXXXXXX")
trap 'rm -r -- "$scratch"' EXIT
case "$1" in
    x1) tools/cover11/prepare.sh "$scratch/source" abi1 >/dev/null ;;
    x3s|x3f) tools/xcov11/prepare.sh "$scratch/source" "abi${1#x}" >/dev/null ;;
    *) exit 2 ;;
esac
sed -e 's/setHighPrecisionAccumulate(left != Data::Float)/setHighPrecisionAccumulate(problem.highPrecisionAccumulate())/' \
    -e 's/Data::Float/rocisa::DataType::Float/g' tools/tcov11/selector.patch |
    patch --batch --fuzz=0 -s -p1 -d "$scratch/source"
cd "$scratch/source"
if [[ ${2-} == --source ]]; then sha256sum pack.cpp | cut -c1-64; exit; fi
bash pack.sh "$root" "$HOME/pt-data/codex-splitcost/build-gfx942" > receipt
mkdir -p "$dest"
install -m 755 pack "$dest/pack"
install -m 644 receipt "$dest/receipt"
cat receipt
