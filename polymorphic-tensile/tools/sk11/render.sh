#!/usr/bin/env bash
# Usage: bash tools/sk11/render.sh EMPTY_DIRECTORY (source only; never build on the workstation)
set -euo pipefail
cd "$(dirname "$0")/../.."
test $# = 1
bash tools/perfwave9/build.sh prepare "$1" >/dev/null
test "$(sha256sum "$1/probe.cpp" | cut -c1-64)" = f59d0dc0c742ec3f2db67283c154988d4738fd4da587a3f5d9d43b3acaf07795
patch -s --batch --fuzz=0 -d "$1" -p1 < tools/sk11/double.patch
test ! -e "$1/probe.cpp.orig"
sha256sum "$1/probe.cpp" | cut -c1-64
