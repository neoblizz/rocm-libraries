#!/bin/bash
# Usage: ptslurm submit mi355x m12-profile-build --nogpu -- bash ../../stage/profile.sh
set -euo pipefail
umask 077
[[ $SLURM_JOB_NAME == pt-m12-profile-build* && $PT_CPU_ONLY:$HIP_VISIBLE_DEVICES:$ROCR_VISIBLE_DEVICES == 1:-1: ]]
stage=../../stage
echo "0080cdcba68d556a620e0d9abe65089dd74724df7839ad701e578739a834c292  $stage/clock.cpp" | sha256sum -c -
echo "7c627bcb196a74ec860d74bf186cfe1bc0e24116b00e4356b80f857684c3be6b  $stage/traffic.cpp" | sha256sum -c -
sed -e '1d' -e '/^#include "counters.hpp"/d' -e 's/capacity = 304/capacity = 256/' -e '/^static void clocks(/,$d' \
    "$stage/clock.cpp" > exposed.hpp
sed -n '/^__global__ void launch_control(/,/^}/p' "$stage/traffic.cpp" >> exposed.hpp
hipcc --offload-arch=gfx950 -O3 -std=c++17 -I. "$stage/profile.cpp" -o profile
llvm-objcopy --dump-section .hip_fatbin=profile.bundle profile profile.check
clang-offload-bundler --unbundle --type=o --targets=hipv4-amdgcn-amd-amdhsa--gfx950 \
    --input=profile.bundle --output=profile.hsaco
llvm-objdump -d profile.hsaco >profile.isa
for word in v_mfma_f32_16x16x16 s_memtime s_memrealtime; do grep -q "$word" profile.isa; done
ldd -r ./profile >profile.links
if grep -E 'not found|undefined symbol' profile.links; then exit 1; fi
sha256sum profile profile.hsaco profile.isa exposed.hpp "$stage"/{profile.cpp,profile.sh} > artifacts.sha256
