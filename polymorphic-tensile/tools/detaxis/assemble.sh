#!/usr/bin/env bash
# Usage: assemble.sh DESTINATION.cpp (reuse the graph probe's packet capture and replay)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
test ! -e "$1"
sed -e '1d' -e '/^static Half sample/,$d' \
    -e 's/size == 152/size == 136 || size == 156 || size == 172 || size == 192/' \
    "$here/../graph_origami/fresh_probe.cpp" > "$1"
cat "$here/frame.cpp" >> "$1"
