#!/usr/bin/env bash
# Usage: tools/cov12/prepare.sh EMPTY_DIR abi3f|abi3s
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
"$here/../xcov11/prepare.sh" "$1" "$2"
if [[ $2 == abi3s ]]; then
    patch --batch --fuzz=0 -p1 -d "$1" < "$here/plain.patch"
fi
