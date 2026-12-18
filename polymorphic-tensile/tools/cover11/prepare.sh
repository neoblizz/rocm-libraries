#!/usr/bin/env bash
# Usage: tools/cover11/prepare.sh EMPTY_DIR [abi1|abi2v|abi2i|abi2g]; build under ptpool.sh nogpu as for eval10.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
"$here/../eval10/build.sh" "$1"
case ${2:-abi1} in
    abi1) series=(scalar) ;;
    abi2v) series=(scalar vector) ;;
    abi2i) series=(integer) ;;
    abi2g) series=(gradient) ;;
    *) exit 2 ;;
esac
for step in "${series[@]}"; do
    patch --batch --fuzz=0 -p1 -d "$1" < "$here/$step.patch"
done
