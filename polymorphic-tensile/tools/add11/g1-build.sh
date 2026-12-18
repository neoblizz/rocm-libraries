#!/usr/bin/env bash
# Usage: bash tools/add11/g1-build.sh NEW_DIR [pack|probe] (from polymorphic-tensile, CPU only).
set -euo pipefail
if [[ -e /dev/dxg && ! /dev/null -ef /dev/dxg ]]; then
    exec unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; exec bash "$@"' g1 "$0" "$@"
fi
export HIP_VISIBLE_DEVICES=-1 PATH=/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin
root=$(cd "$(dirname "$0")/../.." && pwd)
host=$HOME/pt-build/gfx1201/release
case "${2:-both}" in pack|probe|both) ;; *) exit 2;; esac
bash "$root/tools/perfwave9/build.sh" prepare "$1"
cd "$1"
if [[ ${2:-both} != probe ]]; then
    sed -i -e 's/gfx942, 304, "gfx942"/gfx1201, 32, "gfx1201"/' pack.cpp
    sed -i 's/--offload-arch=gfx942/--offload-arch=gfx1201/' pack.sh
    grep -q '::gfx1201, 32, "gfx1201"' pack.cpp
    bash pack.sh "$root/.." "$host"
fi
if [[ ${2:-both} != pack ]]; then
    patch --batch --fuzz=0 probe.cpp < "$root/tools/add11/g1-probe.patch"
    hipcc --offload-arch=gfx1201 -O3 -std=c++17 -Wl,--export-dynamic -DROCM_USE_FLOAT16 \
        -I"$root/../projects/hipblaslt/library/include" -I"$host/library/include" -I/opt/rocm/include \
        probe.cpp -L"$host/library" -lhipblaslt -ldl -lcrypto -o probe
    sha256sum probe.cpp probe "$host/library/libhipblaslt.so" | cut -c1-64
fi
