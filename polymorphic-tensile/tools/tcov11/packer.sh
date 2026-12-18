#!/usr/bin/env bash
# Usage: tools/cover11/cpu.sh tools/tcov11/packer.sh (build the unchanged scalar packer once)
set -euo pipefail
test /dev/dxg -ef /dev/null
root=$(git rev-parse --show-toplevel)
target="$HOME/pt-data/codex-tcov11/x4t-src"
tools/cover11/prepare.sh "$target" abi1
cd "$target"
bash pack.sh "$root" "$HOME/pt-data/codex-splitcost/build-gfx942"
