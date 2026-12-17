#!/usr/bin/env bash
# Usage: tools/perfwave9/build.sh prepare EMPTY_DIR [dp|sk|inline] | build [pack|probe] (under ptpool.sh nogpu)
set -euo pipefail
case "$1" in
prepare)
    tools=$(cd "$(dirname "$0")"/.. && pwd)
    bash "$tools/split8/build.sh" prepare "$2"
    cp "$tools/perfwave9/build.sh" "$2/"
    for file in probe pack; do
        patch --batch --fuzz=0 -p1 -d "$2" < "$tools/perfwave9/$file.patch"
        if [[ ${3:-dp} == sk ]]; then
            patch --batch --fuzz=0 -p1 -d "$2" < "$tools/perfwave9/sk-$file.patch"
        elif [[ ${3:-dp} == inline && $file == probe ]]; then
            patch --batch --fuzz=0 -p1 -d "$2" < "$tools/perfwave9/inline-probe.patch"
        fi
    done ;;
build)
    [[ ${HIP_VISIBLE_DEVICES:-} == -1 ]]
    base=$HOME/pt-data/codex-detaxis/host
    build="$base/build-gfx942"
    if [[ ${2:-} != probe ]]; then
        bash pack.sh "$base/src" "$build"
    fi
    if [[ ${2:-} != pack ]]; then
        /opt/rocm/bin/hipcc --offload-arch=gfx942 -O3 -std=c++17 -Wl,--export-dynamic -DROCM_USE_FLOAT16 \
            -I"$base/src/projects/hipblaslt/library/include" -I"$build/library/include" -I/opt/rocm/include \
            probe.cpp -L"$build/library" -lhipblaslt -ldl -lcrypto -o probe
        sha256sum probe.cpp probe /opt/rocm/lib/libamdhip64.so | cut -c1-64
    fi ;;
pack)
    [[ ${HIP_VISIBLE_DEVICES:-} == -1 ]]
    base=$HOME/pt-data/codex-detaxis/host/build-gfx942
    LD_LIBRARY_PATH="$base/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib" ./pack inputs ;;
queue)
    [[ ${PT_GPU:?} == "$HIP_VISIBLE_DEVICES" ]]
    base=$HOME/pt-data/codex-detaxis/host/build-gfx942
    LD_LIBRARY_PATH="$base/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib" ./pack ../inputs ;;
*) exit 2 ;;
esac
