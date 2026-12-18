#!/usr/bin/env bash
# Usage: tools/cover11/cpu.sh tools/cov12/ranked.sh [--source] (offline selector only)
set -euo pipefail
test /dev/dxg -ef /dev/null
root=$(git rev-parse --show-toplevel)
dest="$HOME/pt-data/codex-cov12/ranked"
mkdir -p "$dest"
scratch=$(mktemp -d "$dest/build-XXXXXXXX")
trap 'rm -r -- "$scratch"' EXIT
sed '/^static std::string endpoint(/,$d' tools/sk11/pack.cpp > "$scratch/directory.inc"
sed -n '/^    using Row = origami::hardware_t;/,/^        return 3;/p' tools/sk11/pack.cpp > "$scratch/device.inc"
test "$(wc -l < "$scratch/device.inc")" -gt 8
cp tools/cov12/ranked.cpp "$scratch/pack.cpp"
sed 's@-ltensilelite-host @-ltensilelite-host -L"$build/origami" -lorigami @' tools/detaxis/pack.sh > "$scratch/pack.sh"
cd "$scratch"
cat directory.inc device.inc pack.cpp pack.sh | sha256sum | cut -c1-64 > source
if [[ ${1:-} == --source ]]; then cat source; exit; fi
bash pack.sh "$root" "$HOME/pt-data/codex-splitcost/build-gfx942" > receipt
install -m 755 pack "$dest/pack"
install -m 644 receipt source "$dest/"
cat source receipt
