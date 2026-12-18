#!/usr/bin/env bash
# Usage: tools/cover11/cpu.sh tools/tcov11/packer.sh [x4t|x4m|x4e|x4v|x4p]
set -euo pipefail
test /dev/dxg -ef /dev/null
root=$(git rev-parse --show-toplevel)
case ${1:-x4t} in
    x4t) abi=abi1 ;;
    x4m|x4e) abi=abi4m ;;
    x4v) abi=abi2v ;;
    x4p) abi=abi4p ;;
    *) exit 2 ;;
esac
target="$HOME/pt-data/codex-tcov11/${1:-x4t}-src"
tools/tcov11/prepare.sh "$target" "$abi"
cd "$target"
bash pack.sh "$root" "$HOME/pt-data/codex-splitcost/build-gfx942"
