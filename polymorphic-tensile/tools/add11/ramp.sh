#!/usr/bin/env bash
# Usage: bash tools/add11/ramp.sh prepare NEW_DIR | ptpool.sh nogpu bash ramp.sh build
set -euo pipefail
case "$1" in
prepare)
    here=$(cd "$(dirname "$0")" && pwd)
    bash "$here/build.sh" prepare "$2"
    scratch=$(mktemp -d)
    trap 'rm -rf "$scratch"' EXIT
    bash "$here/../ga3_10/clock-build.sh" prepare "$scratch/controls"
    cp "$scratch/controls/clock.cpp" "$here/ramp.sh" "$2/"
    patch --batch --fuzz=0 -p1 -d "$2" < "$here/ramp.patch" ;;
build)
    [[ ${HIP_VISIBLE_DEVICES:?} == -1 ]]
    bash build.sh build probe >&2
    /opt/rocm/bin/hipcc --offload-arch=gfx942 -O3 -std=c++17 clock.cpp -o instrument
    ln -s "$HOME/pt-data/codex-eval10/l-src/inputs" inputs
    sha256sum probe.cpp probe clock.cpp instrument /opt/rocm/{bin/rocprofv3,lib/librocprofiler-sdk.so,lib/libamdhip64.so,share/rocprofiler-sdk/counter_defs.yaml} ;;
*) exit 2 ;;
esac
