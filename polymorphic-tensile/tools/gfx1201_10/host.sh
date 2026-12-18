#!/usr/bin/env bash
# Usage: tools/gfx1201_10/host.sh [--build] from polymorphic-tensile. CPU-only gfx1250 host fixture.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
project=$(cd "$here/../../../projects/hipblaslt" && pwd)
host=$HOME/pt-data/codex-gfx1201-10/host
if [[ -e /dev/dxg && ! /dev/dxg -ef /dev/null ]]; then
    exec unshare -rm bash -ec 'mount --bind /dev/null /dev/dxg; exec "$@"' _ "$here/host.sh" "$@"
fi
export PATH="$HOME/.local/bin:/usr/local/bin:/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/bin:/bin"
export ROCM_PATH=/opt/rocm HIP_VISIBLE_DEVICES=-1 PYTHONDONTWRITEBYTECODE=1
if [[ ${1-} == --build ]]; then
    cmake -S "$project" -B "$host" -DGPU_TARGETS=gfx1201 -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DMSGPACK_USE_BOOST=OFF -DHIPBLASLT_ENABLE_YAML=OFF \
        -DHIPBLASLT_ENABLE_DEVICE=OFF -DHIPBLASLT_ENABLE_CLIENT=OFF -DHIPBLASLT_ENABLE_ROCROLLER=OFF \
        -DHIPBLASLT_ENABLE_A2A_SDMA_CLIENTS=OFF -DHIPBLASLT_ENABLE_BLIS=OFF \
        '-DCMAKE_PREFIX_PATH=/opt/rocm;/opt/rocm/hcc;/opt/rocm/hip' -DCMAKE_MODULE_PATH=/opt/rocm/hip/cmake \
        -DCPACK_SET_DESTDIR=OFF -DCMAKE_INSTALL_PREFIX="$host/install" -DCPACK_PACKAGING_INSTALL_PREFIX=/opt/rocm \
        -DCMAKE_INSTALL_LIBDIR=lib -DROCM_PATH=/opt/rocm -DROCM_HOME=/opt/rocm \
        -DCMAKE_CXX_COMPILER=/opt/rocm/bin/amdclang++ -DCMAKE_C_COMPILER=/opt/rocm/bin/amdclang
    cmake --build "$host" --parallel 2 --target tensilelite-host
fi
cd "$project"
amdclang++ -std=gnu++20 -O1 -DNDEBUG -DMSGPACK_DEFAULT_API_VERSION=3 \
    -DHIPBLASLT_ENABLE_MXDATAGENERATOR -DORIGAMI_ENABLE_NN=0 -DORIGAMI_ENABLE_OLC=1 \
    -DORIGAMI_STATIC -DTENSILE_MSGPACK -DUSE_PROF_API=1 -D__HIP_HCC_COMPAT_MODE__=1 \
    -D__HIP_PLATFORM_AMD__=1 -Itensilelite/include -I"$host/tensilelite/include" -Itensilelite/rocisa \
    -I../../shared/origami/include -I"$host/origami/include" -I../../shared/mxdatagenerator/lib/include \
    -isystem /opt/rocm/include -x hip --offload-arch=gfx1201 --offload-host-only \
    "$here/host.cpp" -L"$host/tensilelite" -ltensilelite-host -L/opt/rocm/lib -lamdhip64 -o "$host/check"
TENSILE_DB=4194304 LD_LIBRARY_PATH="$host/tensilelite:/opt/rocm/lib" "$host/check"
