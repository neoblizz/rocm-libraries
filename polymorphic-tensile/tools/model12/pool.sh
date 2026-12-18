#!/usr/bin/env bash
# Usage: with PT_POOL_HOST set privately, tools/model12/pool.sh build | freeze | run TAG 0,1 | fetch TAG
set -euo pipefail
if [[ $1 == compile ]]; then
    [[ $HIP_VISIBLE_DEVICES == -1 ]]
    export PATH=/opt/rocm/bin:/opt/rocm/llvm/bin:$PATH
    hipcc --offload-arch=gfx942 -O3 -std=c++17 probe.cpp -o probe
    llvm-objcopy --dump-section .hip_fatbin=fatbin probe
    clang-offload-bundler --unbundle --type=o --targets=hipv4-amdgcn-amd-amdhsa--gfx942 \
        --input=fatbin --output=kernel.hsaco
    llvm-objdump -d --mcpu=gfx942 kernel.hsaco > code.s
    llvm-readelf --notes kernel.hsaco > meta.txt
    sha256sum probe.cpp probe kernel.hsaco code.s meta.txt /opt/rocm/lib/libamdhip64.so > manifest
    exit
fi
cd "$(dirname "$0")/../.."
base=pt-data/codex-model12
data="$HOME/$base"
build="build-$(sha256sum tools/model12/probe.cpp | cut -c1-12)"
masked=(tools/cover11/cpu.sh python3 -B -m model12.probe)
if [[ $1 == freeze ]]; then
    exec "${masked[@]}" freeze "$data/$build"
fi
: "${PT_POOL_HOST:?set privately}"
[[ $PT_POOL_HOST =~ ^[[:alnum:]_.-]+$ ]]
connect=(ssh -o BatchMode=yes -- "$PT_POOL_HOST")
copy=(rsync -az -e 'ssh -o BatchMode=yes')
tag=${2:-k2probe1}
[[ $tag =~ ^k2probe[0-9]+$ ]]
guard='test ! -e pt-locks/pool/HOLD && test "$(df -PB1 "$HOME" | tail -1 | awk '\''{print $4}'\'')" -ge 4294967296'
case $1 in
    build)
        mkdir -p "$data"
        mkdir "$data/$build"
        cp tools/model12/{pool.sh,probe.cpp} orchestration/ptpool.sh "$data/$build/"
        "${connect[@]}" "$guard && mkdir -p '$base' && mkdir '$base/$build'"
        "${copy[@]}" "$data/$build/" "$PT_POOL_HOST:$base/$build/"
        "${connect[@]}" "$guard && cd '$base/$build' && ./ptpool.sh nogpu bash pool.sh compile"
        "${copy[@]}" --include=code.s --include=meta.txt --include=manifest --exclude='*' \
            "$PT_POOL_HOST:$base/$build/" "$data/$build/"
        ;;
    run)
        [[ $# == 3 && $3 == 0,1 ]]
        "${connect[@]}" "$guard && test ! -e '$base/$tag' && cd '$base/$build' && ./ptpool.sh gpus"
        "${masked[@]}" stage "$data/$tag"
        "${connect[@]}" "$guard && mkdir '$base/$tag'"
        "${copy[@]}" "$data/$tag/" "$PT_POOL_HOST:$base/$tag/"
        "${connect[@]}" "$guard && cd '$base/$tag/polymorphic-tensile' && PATH=/opt/rocm/bin:\$PATH PYTHONPATH=tools PT_TRANCHE='$tag' timeout 560s python3 -B -m model12.probe run '../../$build'"
        ;;
    fetch)
        [[ $# == 2 && ! -e $data/$tag.jsonl ]]
        "${copy[@]}" "$PT_POOL_HOST:$base/$tag/polymorphic-tensile/orchestration/ledger/ledger.jsonl" "$data/$tag.jsonl"
        ;;
    *) exit 2 ;;
esac
