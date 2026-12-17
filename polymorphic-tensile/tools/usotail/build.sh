#!/usr/bin/env bash
# Usage: bash build.sh gfx942|gfx1201 BUILD SOURCE (in empty staging directory with frame.patch and fresh_probe.cpp)
set -euo pipefail
arch=$1
build=$(realpath "$2")
source_root=$(realpath "$3")
[[ $arch == gfx942 || $arch == gfx1201 ]]
export HIP_VISIBLE_DEVICES=-1 PATH=/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/bin:/bin
export LD_LIBRARY_PATH="$build/library:$build/tensilelite:$build/rocroller:/opt/rocm/lib:/opt/rocm/llvm/lib"
test ! -e frame && test ! -e frame.cpp || exit 2
patch --batch --fuzz=0 -o frame.cpp fresh_probe.cpp frame.patch
hipcc --offload-arch="$arch" -O3 -std=c++17 -Wl,--export-dynamic -DROCM_USE_FLOAT16 \
    -I"$source_root/projects/hipblaslt/library/include" -I"$build/library/include" -I/opt/rocm/include \
    frame.cpp -L"$build/library" -lhipblaslt -ldl -lcrypto -o frame
ldd -r frame > links.txt
if grep -E 'not found|undefined symbol' links.txt; then exit 3; fi
sha256sum frame.cpp frame /opt/rocm/lib/libamdhip64.so "$build/library/libhipblaslt.so" \
    "$build/tensilelite/libtensilelite-host.so" | cut -c1-64 > digests
cat digests
