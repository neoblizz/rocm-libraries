#!/usr/bin/env bash
# Usage: bash tools/codex_graph2_device/build.sh [client] (local, CPU only).
set -euo pipefail
export PATH=/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin
cd "$(dirname "$0")/../../.."
out=$HOME/pt-data/codex-graph-2
if [[ $# == 0 ]]; then
    cmake -S projects/hipblaslt -B "$out/host" -G Ninja -DGPU_TARGETS=gfx1201 -DCMAKE_BUILD_TYPE=Release \
        '-DCMAKE_PREFIX_PATH=/opt/rocm;/opt/rocm/hcc;/opt/rocm/hip' -DCMAKE_CXX_COMPILER=/opt/rocm/bin/amdclang++ \
        -DCMAKE_C_COMPILER=/opt/rocm/bin/amdclang -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DMSGPACK_USE_BOOST=OFF \
        -DHIPBLASLT_ENABLE_YAML=OFF -DHIPBLASLT_ENABLE_DEVICE=OFF -DHIPBLASLT_ENABLE_ROCROLLER=OFF \
        -DHIPBLASLT_ENABLE_CLIENT=OFF -DHIPBLASLT_BUILD_TESTING=OFF -DHIPBLASLT_ENABLE_A2A_SDMA_CLIENTS=OFF \
        -DHIPBLASLT_PREPARE_TENSILELITE_GENERATOR=OFF -DCMAKE_INSTALL_PREFIX="$out/install" \
        -DCMAKE_INSTALL_LIBDIR=lib -DROCM_PATH=/opt/rocm -DROCM_HOME=/opt/rocm
    cmake --build "$out/host" --parallel 4 --target hipblaslt
else
    [[ $# == 1 && $1 == client ]]
fi
hipcc --offload-arch=gfx1201 -O3 -std=c++20 -Wl,--export-dynamic -I projects/hipblaslt/library/include \
    -I /opt/rocm/include polymorphic-tensile/tools/codex_graph2_device/incumbent.cpp \
    -L "$out/host/library" -lhipblaslt -ldl -lcrypto -o "$out/incumbent"
