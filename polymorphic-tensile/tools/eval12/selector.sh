#!/usr/bin/env bash
# Usage: tools/cover11/cpu.sh tools/eval12/selector.sh x1|x3f|x3s [--source]
set -euo pipefail
test /dev/dxg -ef /dev/null
root=$(git rev-parse --show-toplevel)
data="$HOME/pt-data/codex-eval12"
if [[ $1 == x2v || $1 == x2i ]]; then data="$HOME/pt-data/codex-sweep12p"; fi
dest="$data/selector-$1"
scratch=$(mktemp -d "$data/build-XXXXXXXX")
trap 'rm -r -- "$scratch"' EXIT
case "$1" in
    x1) tools/cover11/prepare.sh "$scratch/source" abi1 >/dev/null ;;
    x2v|x2i) tools/cover11/prepare.sh "$scratch/source" "abi${1#x}" >/dev/null ;;
    x3s|x3f) tools/xcov11/prepare.sh "$scratch/source" "abi${1#x}" >/dev/null ;;
    *) exit 2 ;;
esac
sed -e 's/problem.setHighPrecisionAccumulate(left != Data::Float);/using DeviceType = TensileLite::hip::HipAMDGPU;/' \
    -e 's/Data::Float/rocisa::DataType::Float/g' tools/tcov11/selector.patch |
    patch --batch --fuzz=0 -s -p1 -d "$scratch/source"
sed -n '/^    using Row = origami::hardware_t;/,/^        return 3;/p' tools/sk11/pack.cpp > "$scratch/device"
test "$(wc -l < "$scratch/device")" -gt 8
cd "$scratch/source"
sed -i -e '/^#include <Tensile\/AMDGPU.hpp>/a #include <Tensile/hip/HipHardware.hpp>' \
       -e '/^    AMDGPU device(/r ../device' -e '/^    AMDGPU device(/d' pack.cpp
sed -i 's@-ltensilelite-host @-ltensilelite-host -L"$build/origami" -lorigami @' pack.sh
if [[ ${2-} == --source ]]; then sha256sum pack.cpp | cut -c1-64; exit; fi
bash pack.sh "$root" "$HOME/pt-data/codex-splitcost/build-gfx942" > receipt
mkdir -p "$dest"
install -m 755 pack "$dest/pack"
install -m 644 receipt "$dest/receipt"
cat receipt
