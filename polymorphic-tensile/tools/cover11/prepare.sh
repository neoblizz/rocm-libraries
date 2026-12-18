#!/usr/bin/env bash
# Usage: tools/cover11/prepare.sh EMPTY_DIR; build under ptpool.sh nogpu as for eval10.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
"$here/../eval10/build.sh" "$1"
patch --batch --fuzz=0 -p1 -d "$1" < "$here/scalar.patch"
