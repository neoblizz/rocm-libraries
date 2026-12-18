#!/usr/bin/env bash
# Usage: tools/cover11/cpu.sh tools/cover11/packer.sh x1|x2v|x2i|x2g (CPU packer only)
set -euo pipefail
test /dev/dxg -ef /dev/null
root=$(git rev-parse --show-toplevel)
here="$root/polymorphic-tensile/tools/cover11"
case "$1" in
    x1) abi=abi1 ;;
    x2v) abi=abi2v ;;
    x2i) abi=abi2i ;;
    x2g) abi=abi2g ;;
    *) exit 2 ;;
esac
target="$HOME/pt-data/codex-cover11/$1-src"
"$here/prepare.sh" "$target" "$abi"
cd "$target"
bash pack.sh "$root" "$HOME/pt-data/codex-splitcost/build-gfx942"
