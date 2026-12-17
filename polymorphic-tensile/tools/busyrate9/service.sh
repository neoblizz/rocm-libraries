#!/usr/bin/env bash
# Usage: tools/busyrate9/service.sh prepare DIR | service.sh build under ptpool.sh nogpu in DIR.
set -euo pipefail
case $1 in
prepare)
    tools=$(cd "$(dirname "$0")"/.. && pwd)
    "$tools/split8/build.sh" prepare "$2"
    git show ca39d019f5b3c53297c1f0fa0cd43145e2bc18fb:polymorphic-tensile/tools/perfwave9/probe.patch \
        | patch --batch --fuzz=0 -p1 -d "$2"
    [[ $(sha256sum "$2/probe.cpp" | cut -c1-64) == f59d0dc0c742ec3f2db67283c154988d4738fd4da587a3f5d9d43b3acaf07795 ]]
    patch --batch --fuzz=0 -p1 -d "$2" < "$tools/busyrate9/service.patch"
    cp "$tools/busyrate9/service.sh" "$2/"
    ;;
build)
    [[ ${HIP_VISIBLE_DEVICES:-} == -1 ]]
    build=../host/build-gfx942
    hipcc --offload-arch=gfx942 -O3 -std=c++17 -Wl,--export-dynamic -DROCM_USE_FLOAT16 \
        -I../host/src/projects/hipblaslt/library/include -I"$build/library/include" -I/opt/rocm/include \
        probe.cpp -L"$build/library" -lhipblaslt -ldl -lcrypto -o probe
    sha256sum probe.cpp probe /opt/rocm/lib/libamdhip64.so "$build"/library/libhipblaslt.so \
        "$build"/tensilelite/libtensilelite-host.so inputs/{GridBased-HHS,GridBased2,GridF32}/*
    ;;
*) exit 2 ;;
esac
