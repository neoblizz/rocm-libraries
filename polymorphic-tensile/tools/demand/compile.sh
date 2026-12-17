#!/usr/bin/env bash
# Usage: bash compile.sh PRIOR_BUILD PRIOR_SRC (staged with fresh_probe.cpp and frame.patch).
set -euo pipefail
build=$(realpath "$1")
src=$(realpath "$2")
export PATH=/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/bin:/bin
export LD_LIBRARY_PATH="$build/library:$build/tensilelite:/opt/rocm/lib"
patch --batch --fuzz=0 -o frame.cpp fresh_probe.cpp frame.patch
hipcc --offload-arch=gfx942 -O2 -std=c++17 -DROCM_USE_FLOAT16 \
    -I"$src/projects/hipblaslt/library/include" -I"$build/library/include" -I/opt/rocm/include \
    frame.cpp -L"$build/library" -lhipblaslt -ldl -lcrypto -o frame
sha256sum fresh_probe.cpp frame.cpp frame "$build"/library/libhipblaslt.so \
    "$build"/tensilelite/libtensilelite-host.so /opt/rocm/lib/libamdhip64.so | cut -d' ' -f1
