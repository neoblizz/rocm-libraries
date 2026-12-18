#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/cover11/array.sh build | run TAG | fetch TAG (FP8 calibration only).
set -euo pipefail
if [[ $1 == compile ]]; then
    [[ $HIP_VISIBLE_DEVICES == -1 ]]
    export PATH=/opt/rocm/bin:/opt/rocm/llvm/bin:$PATH
    hipcc --offload-arch=gfx942 -O3 -std=c++17 traffic.cpp -o probe
    llvm-objcopy --dump-section .hip_fatbin=fatbin probe
    clang-offload-bundler --unbundle --type=o --targets=hipv4-amdgcn-amd-amdhsa--gfx942 \
        --input=fatbin --output=kernel.hsaco
    llvm-objdump -d --mcpu=gfx942 kernel.hsaco > code.s
    llvm-readelf --notes kernel.hsaco > meta.txt
    sha256sum traffic.cpp probe kernel.hsaco code.s meta.txt /opt/rocm/lib/libamdhip64.so > manifest
    exit
fi
cd "$(dirname "$0")/../.."
base=pt-data/codex-cover11
data="$HOME/$base"
: "${PT_POOL_HOST:?set privately}"
connect=(ssh -o BatchMode=yes -- "$PT_POOL_HOST")
copy=(rsync -az -e 'ssh -o BatchMode=yes')
tag=${2:-array1}
[[ $tag =~ ^array[0-9]+$ ]]
case $1 in
    build)
        mkdir "$data/array-build"
        cp tools/busyrate9/traffic.cpp tools/cover11/array.sh "$data/array-build/"
        patch --batch --fuzz=0 -p1 -d "$data/array-build" < tools/cover11/array.patch
        "${connect[@]}" "test ! -e '$base/array-build' && mkdir '$base/array-build'"
        "${copy[@]}" "$data/array-build/" "$PT_POOL_HOST:$base/array-build/"
        "${connect[@]}" "cd '$base/array-build' && ../ptpool.sh nogpu bash array.sh compile"
        "${copy[@]}" --include=code.s --include=meta.txt --include=manifest --exclude='*' \
            "$PT_POOL_HOST:$base/array-build/" "$data/array-build/"
        ;;
    run)
        "${connect[@]}" "test ! -e pt-locks/pool/HOLD && test ! -e '$base/$tag'"
        tools/cover11/cpu.sh python3 -B -m cover11.array stage "$data/$tag"
        "${copy[@]}" "$data/$tag/" "$PT_POOL_HOST:$base/$tag/"
        "${connect[@]}" "test ! -e pt-locks/pool/HOLD && cd '$base/$tag/polymorphic-tensile' && PATH=/opt/rocm/bin:\$PATH PYTHONPATH=tools timeout 560s python3 -B -m cover11.array run ../../array-build"
        ;;
    fetch)
        "${copy[@]}" "$PT_POOL_HOST:$base/$tag/polymorphic-tensile/orchestration/ledger/ledger.jsonl" "$data/$tag.jsonl"
        ;;
    *) exit 2 ;;
esac
