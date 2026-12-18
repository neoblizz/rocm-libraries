#!/usr/bin/env bash
# Usage: tools/eval10/build.sh EMPTY_DIR  # prepare F only; then ptpool.sh nogpu bash build.sh build
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
"$here/../perfwave9/build.sh" prepare "$1"
patch --batch --fuzz=0 -p1 -d "$1" < "$here/strided.patch"
