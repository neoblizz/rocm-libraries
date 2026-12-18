#!/usr/bin/env bash
# Usage: bash tools/ga3_10/build.sh EMPTY_DIR; on pool: ptpool.sh nogpu bash build.sh build probe
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
bash "$here/../perfwave9/build.sh" prepare "$1" inline
test "$(sha256sum "$1/probe.cpp" | cut -c1-64)" = 0c7f8032e29c770c928adafc9881d15c7eed429578c8bf7ad693e1a59dfa8972
cp "$here/observe.hpp" "$1/"
patch -d "$1" -p1 --batch --fuzz=0 < "$here/observe.patch"
