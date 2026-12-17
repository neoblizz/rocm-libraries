#!/usr/bin/env bash
# Usage: bash build.sh SCOPED_BUILD SOURCE (staged with fresh_probe.cpp and frame.patch; CPU only).
set -euo pipefail
build=$(realpath "$1")
source_root=$(realpath "$2")
export PATH=/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/bin:/bin
export HIP_VISIBLE_DEVICES=-1
export LD_LIBRARY_PATH="$build/library:$build/tensilelite:/opt/rocm/lib"
test ! -f frame && test ! -f frame.cpp || exit 2
patch --batch --fuzz=0 -o frame.cpp fresh_probe.cpp frame.patch
hipcc --offload-arch=gfx942 -O3 -std=c++17 -Wl,--export-dynamic -DROCM_USE_FLOAT16 \
  -I"$source_root/projects/hipblaslt/library/include" -I"$build/library/include" -I/opt/rocm/include \
  frame.cpp -L"$build/library" -lhipblaslt -ldl -lcrypto -o frame
if ldd -r frame 2>&1 | grep -E 'not found|undefined symbol'; then exit 3; fi
sha256sum frame.cpp frame /opt/rocm/lib/libamdhip64.so | cut -c1-64
