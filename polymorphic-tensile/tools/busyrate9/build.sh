#!/usr/bin/env bash
# Usage: tools/busyrate9/build.sh prepare DIR | build.sh {micro|gemm|traffic|post|inline} under ptpool.sh nogpu in DIR.
set -euo pipefail
case $1 in
prepare)
    here=$(cd "$(dirname "$0")" && pwd)
    "$here/../split8/build.sh" prepare "$2"
    patch --batch --fuzz=0 -p1 -d "$2" < "$here/dispatch.patch"
    cp "$here"/{build.sh,counters.hpp,clock.cpp,traffic.cpp,post.cpp,inline.cpp} "$2/"
    ;;
inline)
    [[ ${HIP_VISIBLE_DEVICES:-} == -1 ]]
    hipcc --offload-arch=gfx942 -O3 -std=c++20 inline.cpp -o probe
    /opt/rocm/llvm/bin/llvm-objdump --offloading probe >devimage.log
    /opt/rocm/llvm/bin/llvm-objdump -d --mcpu=gfx942 probe.0.hipv4-amdgcn-amd-amdhsa--gfx942 >device.isa
    [[ $(grep -c 'global_atomic_sub ' device.isa) == 12 && $(grep -c 's_memrealtime ' device.isa) == 52
       && $(grep -c 's_memtime ' device.isa) == 52
       && $(grep -c 'HW_REG_XCC' device.isa) == 8 && $(grep -c 'global_store_short ' device.isa) == 12
       && $(grep -c 'v_add_f32' device.isa) == 36 ]]
    sha256sum probe inline.cpp /opt/rocm/lib/libamdhip64.so
    ;;
post)
    [[ ${HIP_VISIBLE_DEVICES:-} == -1 ]]
    hipcc --offload-arch=gfx942 -O3 -std=c++20 post.cpp -lcrypto -o probe
    sha256sum probe post.cpp /opt/rocm/lib/libamdhip64.so inputs/{GridBased-HHS,GridBased2}/Kernels.so-000-gfx942.hsaco
    ;;
traffic)
    [[ ${HIP_VISIBLE_DEVICES:-} == -1 ]]
    hipcc --offload-arch=gfx942 -O3 -std=c++20 traffic.cpp -o probe
    /opt/rocm/llvm/bin/llvm-objdump --offloading probe >devimage.log
    /opt/rocm/llvm/bin/llvm-objdump -d --mcpu=gfx942 probe.0.hipv4-amdgcn-amd-amdhsa--gfx942 >device.isa
    [[ $(grep -c v_mfma_f32_16x16x16 device.isa) == 416 && $(grep -c 's_memtime ' device.isa) == 6
       && $(grep -c 's_memrealtime ' device.isa) == 6 && $(grep -c global_load_dwordx2 device.isa) == 48 ]]
    sha256sum probe traffic.cpp /opt/rocm/lib/libamdhip64.so
    ;;
micro|gemm)
    [[ ${HIP_VISIBLE_DEVICES:-} == -1 ]]
    flags=(--offload-arch=gfx942 -O3 -std=c++20)
    if [[ $1 == micro ]]; then
        hipcc "${flags[@]}" clock.cpp -lrocprofiler-sdk -o meter
        /opt/rocm/llvm/bin/llvm-objdump --offloading meter >devimage.log
        /opt/rocm/llvm/bin/llvm-objdump -d --mcpu=gfx942 meter.0.hipv4-amdgcn-amd-amdhsa--gfx942 >device.isa
        [[ $(grep -c v_mfma_f32_16x16x16 device.isa) == 16 && $(grep -c 's_memtime ' device.isa) == 2
           && $(grep -c 's_memrealtime ' device.isa) == 2 && $(grep -c 'HW_REG_XCC' device.isa) == 1 ]]
        sha256sum meter clock.cpp
    else
        build=../host/build-gfx942
        bash pack.sh ../host/src "$build" >pack.manifest
        LD_LIBRARY_PATH="$build/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib" ./pack inputs < panel.in > packed.tsv
        hipcc "${flags[@]}" -Wl,--export-dynamic -DROCM_USE_FLOAT16 -I../host/src/projects/hipblaslt/library/include \
            -I"$build/library/include" -I/opt/rocm/include probe.cpp -L"$build/library" -lhipblaslt -ldl -lcrypto \
            -lrocprofiler-sdk -o probe
        sha256sum probe probe.cpp pack pack.cpp panel.in packed.tsv inputs/*/* \
            "$build"/library/libhipblaslt.so "$build"/tensilelite/libtensilelite-host.so
    fi
    sha256sum counters.hpp /opt/rocm/share/rocprofiler-sdk/counter_defs.yaml \
        /opt/rocm/lib/librocprofiler-sdk.so /opt/rocm/lib/libamdhip64.so
    ;;
*) exit 2 ;;
esac
