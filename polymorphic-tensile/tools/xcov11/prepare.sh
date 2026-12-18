#!/usr/bin/env bash
# Usage: tools/xcov11/prepare.sh EMPTY_DIRECTORY abi3f|abi3s
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
case $2 in
    abi3f) "$here/../eval10/build.sh" "$1"; step=float ;;
    abi3s) "$here/../cover11/prepare.sh" "$1" abi2v; step=swizzle ;;
    *) exit 2 ;;
esac
patch --batch --fuzz=0 -p1 -d "$1" < "$here/$step.patch"
