#!/usr/bin/env bash
# Usage: tools/underfill/build.sh ARCH OUTPUT_DIR RELEASE_DIR [HIPBLASLT_INCLUDE_DIR]; CPU only.
set -euo pipefail
cd "$(dirname "$0")/../.."
arch=$1
work=$2
release=$3
headers=${4:-../projects/hipblaslt/library/include}
mkdir -p "$work"
sed '/^static void timed(/,$d' tools/splitx/probe.cpp > "$work/probe.cpp"
patch --batch --fuzz=0 -p1 -d "$work" < tools/underfill/driver.patch
cat tools/underfill/batch.cpp >> "$work/probe.cpp"
extra=()
if [[ $arch == gfx942 ]]; then
    extra=(-DPT_PRIMARY -lrocprofiler-sdk)
else
    [[ $arch == gfx1201 ]]
fi
HIP_VISIBLE_DEVICES=-1 /opt/rocm/bin/hipcc --offload-arch="$arch" -O3 -std=c++20 -Wl,--export-dynamic \
    -I "$headers" -I /opt/rocm/include -I tools/underfill "$work/probe.cpp" -L "$release/library" \
    -lhipblaslt -ldl -lcrypto "${extra[@]}" -o "$work/batch-$arch"
sha256sum "$work/probe.cpp" "$work/batch-$arch"
