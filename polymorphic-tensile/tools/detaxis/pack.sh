#!/usr/bin/env bash
# Usage: pack.sh SOURCE BUILD (from a scratch directory with pack.cpp; CPU only)
set -euo pipefail
source_root=$(realpath "$1")
build=$(realpath "$2")
export HIP_VISIBLE_DEVICES=-1
export LD_LIBRARY_PATH="$build/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib"
/opt/rocm/bin/amdclang++ -x hip --offload-arch=gfx942 -O2 -std=c++20 -DNDEBUG -DORIGAMI_ENABLE_NN=0 -DORIGAMI_ENABLE_OLC=1 \
    -DORIGAMI_STATIC -DTENSILE_MSGPACK -D__HIP_PLATFORM_AMD__=1 -DMSGPACK_DEFAULT_API_VERSION=3 \
    -I"$source_root/projects/hipblaslt/tensilelite/include" -I"$build/tensilelite/include" \
    -I"$source_root/projects/hipblaslt/tensilelite/rocisa" -I"$source_root/shared/origami/include" \
    -I"$build/origami/include" -I"$source_root/shared/mxdatagenerator/lib/include" -isystem /opt/rocm/include \
    pack.cpp -L"$build/tensilelite" -L/opt/rocm/lib -ltensilelite-host -lamdhip64 -lcrypto -o pack
ldd -r pack > pack.links
if grep -E 'not found|undefined symbol' pack.links; then exit 3; fi
sha256sum pack.cpp pack "$build/tensilelite/libtensilelite-host.so" | cut -c1-64
