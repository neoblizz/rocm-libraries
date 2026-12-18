#!/usr/bin/env bash
# Usage: bash tools/ga3_10/clock-build.sh prepare EMPTY_DIR | ptpool.sh nogpu bash clock-build.sh build
set -euo pipefail
case $1 in
prepare)
    here=$(cd "$(dirname "$0")" && pwd)
    bash "$here/../perfwave9/build.sh" prepare "$2" dp
    test "$(sha256sum "$2/probe.cpp" | cut -c1-64)" = f59d0dc0c742ec3f2db67283c154988d4738fd4da587a3f5d9d43b3acaf07795
    cp "$here/../busyrate9/clock.cpp" "$here/clock-build.sh" "$2/"
    patch --batch --fuzz=0 -p1 -d "$2" < "$here/clock.patch" ;;
build)
    [[ ${HIP_VISIBLE_DEVICES:?} == -1 ]]
    bash build.sh build probe >&2
    /opt/rocm/bin/hipcc --offload-arch=gfx942 -O3 -std=c++17 clock.cpp -o instrument
    sha256sum clock.cpp instrument probe.cpp probe /opt/rocm/{bin/rocprofv3,lib/librocprofiler-sdk.so,lib/libamdhip64.so,share/rocprofiler-sdk/counter_defs.yaml} ;;
*) exit 2 ;;
esac
