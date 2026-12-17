#!/usr/bin/env bash
# Usage: tools/split8/build.sh prepare EMPTY_DIR | build D3_HOST_DIR (ptpool.sh nogpu in prepared directory)
set -euo pipefail
case $1 in
prepare)
    tools=$(cd "$(dirname "$0")"/.. && pwd)
    mkdir "$2"
    cp "$tools"/{detaxis/pack.{cpp,sh},splitx/probe.cpp,split8/build.sh} "$2/"
    for file in pack probe; do
        patch --batch --fuzz=0 -p1 -d "$2" < "$tools/split8/$file.patch"
    done ;;
build)
    [[ ${HIP_VISIBLE_DEVICES:-} == -1 ]]
    base=$(realpath "$2")
    build="$base/build-gfx942"
    bash pack.sh "$base/src" "$build"
    hipcc --offload-arch=gfx942 -O3 -std=c++17 -Wl,--export-dynamic -DROCM_USE_FLOAT16 \
        -I"$base/src/projects/hipblaslt/library/include" -I"$build/library/include" -I/opt/rocm/include \
        probe.cpp -L"$build/library" -lhipblaslt -ldl -lcrypto -o probe
    sha256sum probe.cpp probe /opt/rocm/lib/libamdhip64.so | cut -c1-64
    LD_LIBRARY_PATH="$build/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib" ./pack inputs < panel.in > packed.tsv ;;
*) exit 2 ;;
esac
