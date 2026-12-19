#!/bin/bash
# Usage: under the dxg mask, bash tools/sweep12s/c20.sh x3f|x3s
set -euo pipefail
test /dev/dxg -ef /dev/null
case $1 in x3f|x3s) ;; *) exit 2 ;; esac
base=$HOME/pt-data/codex-sweep12s/c20
src=$base/src-gfx942
build=$base/build-gfx942
export ROCM_PATH=$base/sdk
export PATH="$ROCM_PATH/bin:$ROCM_PATH/llvm/bin:/usr/bin:/bin"
export LD_LIBRARY_PATH="$build/library:$build/tensilelite:$ROCM_PATH/lib:$ROCM_PATH/llvm/lib"
export HIP_VISIBLE_DEVICES=-1
cd "$base"
mkdir -p "d21/abi${1#x}"
cd "d21/abi${1#x}"
cp "$HOME/pt-data/codex-cov12/$1-src/"{pack.sh,pack.cpp,probe.cpp} .
export CPLUS_INCLUDE_PATH="$base/sdk/mp/include"
sed -e "s|/opt/rocm/bin/amdclang++|$ROCM_PATH/llvm/bin/amdclang++|g" -e "s|/opt/rocm/|$ROCM_PATH/|g" \
    pack.sh | bash -s -- "$src" "$build"
unset CPLUS_INCLUDE_PATH
hipcc --offload-arch=gfx942 -O3 -std=c++17 -Wl,--export-dynamic -DROCM_USE_FLOAT16 \
    -I"$src/projects/hipblaslt/library/include" -I"$build/library/include" -I"$ROCM_PATH/include" \
    probe.cpp -L"$build/library" -L"$ROCM_PATH/lib" -lhipblaslt -ldl -lcrypto -o probe
ldd -r ./probe >probe.links 2>&1
if grep -E 'not found|undefined symbol' probe.links; then exit 3; fi
sha256sum pack.cpp pack probe.cpp probe "$ROCM_PATH/lib/libamdhip64.so" \
    "$build/library/libhipblaslt.so" "$build/tensilelite/libtensilelite-host.so"
