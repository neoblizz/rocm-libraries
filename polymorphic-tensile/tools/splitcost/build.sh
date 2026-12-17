#!/usr/bin/env bash
# Usage: tools/splitcost/build.sh (CPU cross-build, never runs a GPU binary)
set -euo pipefail
cd "$(dirname "$0")/../.."
work=$HOME/pt-data/codex-splitcost
temp=$(mktemp -d "$work/source.XXXXXXXX")
cp tools/splitx/probe.cpp "$temp/"
patch --batch --fuzz=0 -p1 -d "$temp" < tools/splitcost/probe.patch
export HIP_VISIBLE_DEVICES=-1
for arch in gfx942 gfx1201; do
    release=$work/build-gfx942
    if [[ $arch == gfx1201 ]]; then release=$HOME/pt-build/gfx1201/release; fi
    /opt/rocm/bin/hipcc --offload-arch="$arch" -O3 -std=c++20 -Wl,--export-dynamic \
        -I ../projects/hipblaslt/library/include -I /opt/rocm/include "$temp/probe.cpp" \
        -L "$release/library" -lhipblaslt -ldl -lcrypto -o "$work/probe-$arch"
done
sha256sum "$temp/probe.cpp" "$work"/probe-gfx{942,1201}
