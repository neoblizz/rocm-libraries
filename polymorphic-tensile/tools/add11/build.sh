#!/usr/bin/env bash
# Usage: bash tools/add11/build.sh prepare NEW_DIR | ptpool.sh nogpu bash counter-build.sh build
set -euo pipefail
case "$1" in
prepare)
    here=$(cd "$(dirname "$0")" && pwd)
    bash "$here/../eval10/build.sh" "$2"
    test "$(sha256sum "$2/probe.cpp" | cut -c1-64)" = 6de8163ade013e52097c481a629e8fde442c74362e88d9c93ddc83a4ae02bd2b
    patch --batch --fuzz=0 -p1 -d "$2" < "$here/probe.patch"
    cp "$here/control.cpp" "$2/"
    cp "$here/build.sh" "$2/counter-build.sh" ;;
build)
    [[ ${HIP_VISIBLE_DEVICES:?} == -1 ]]
    bash build.sh build probe >&2
    /opt/rocm/bin/hipcc --offload-arch=gfx942 -O3 -std=c++17 control.cpp -o control
    ln -s "$HOME/pt-data/codex-eval10/l-src/inputs" inputs
    sha256sum probe.cpp probe control.cpp control /opt/rocm/{bin/rocprofv3,lib/librocprofiler-sdk.so,lib/libamdhip64.so,share/rocprofiler-sdk/counter_defs.yaml} ;;
*) exit 2 ;;
esac
