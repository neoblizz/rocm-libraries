#!/usr/bin/env bash
# Usage: tools/cover11/cpu.sh tools/xcov11/packer.sh x3f
set -euo pipefail
test /dev/dxg -ef /dev/null
root=$(git rev-parse --show-toplevel)
target="$HOME/pt-data/codex-xcov11/$1-src"
"$root/polymorphic-tensile/tools/xcov11/prepare.sh" "$target" "abi${1#x}"
cd "$target"
bash pack.sh "$root" "$HOME/pt-data/codex-splitcost/build-gfx942"
