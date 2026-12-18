#!/usr/bin/env bash
# Usage: tools/xcov11/prepare.sh EMPTY_DIRECTORY abi3f
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
case $2 in
    abi3f) "$here/../eval10/build.sh" "$1"; step=float ;;
    *) exit 2 ;;
esac
patch --batch --fuzz=0 -p1 -d "$1" < "$here/$step.patch"
