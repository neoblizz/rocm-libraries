#!/usr/bin/env bash
# Usage: build.sh [--r2] [--device-only] or build.sh --r2 --strip (after the panel build)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
project=$(cd "$here/../../../projects/hipblaslt" && pwd)
export REMAP_SESSION=codex-remap
if [[ ${1:-} == --r2 ]]; then
    REMAP_SESSION=codex-remap-r2
    shift
fi
[[ $# == 0 || ( $# == 1 && $1 == --device-only ) || ( $REMAP_SESSION == codex-remap-r2 && $# == 1 && $1 == --strip ) ]]
root=$HOME/pt-build/$REMAP_SESSION
logs=$HOME/pt-data/$REMAP_SESSION
release=$root/release
mkdir -p "$logs" "$root"
export PATH="$HOME/.local/bin:/usr/local/bin:/opt/rocm/bin:/usr/bin:/bin" ROCM_PATH=/opt/rocm
export ROCISA_BACKEND=rocisa PYTHONDONTWRITEBYTECODE=1 CMAKE_BUILD_PARALLEL_LEVEL=6
filter='gfx1201/*/*Alik_Bljk_HHS*'
cd "$project"
if (( $# == 0 )); then
    cmake -B "$release" -S . -DGPU_TARGETS=gfx1201 -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DMSGPACK_USE_BOOST=OFF -DHIPBLASLT_ENABLE_YAML=OFF \
        -DTENSILELITE_BUILD_PARALLEL_LEVEL=6 -DTENSILELITE_LOGIC_FILTER="$filter" \
        -DTENSILELITE_ENABLE_ASM_COMMENTS=ON -DTENSILELITE_KEEP_BUILD_TMP=ON \
        -DHIPBLASLT_ENABLE_BLIS=OFF -DHIPBLASLT_ENABLE_A2A_SDMA_CLIENTS=OFF -DHIPBLASLT_ENABLE_ROCROLLER=OFF \
        '-DCMAKE_PREFIX_PATH=/opt/rocm;/opt/rocm/hcc;/opt/rocm/hip' -DCMAKE_MODULE_PATH=/opt/rocm/hip/cmake \
        -DCPACK_SET_DESTDIR=OFF -DCMAKE_INSTALL_PREFIX="$release/install" \
        -DCPACK_PACKAGING_INSTALL_PREFIX=/opt/rocm -DCMAKE_INSTALL_LIBDIR=lib \
        -DROCM_PATH=/opt/rocm -DROCM_HOME=/opt/rocm \
        -DCMAKE_CXX_COMPILER=/opt/rocm/bin/amdclang++ -DCMAKE_C_COMPILER=/opt/rocm/bin/amdclang \
        -DCMAKE_Fortran_COMPILER=/opt/rocm/llvm/bin/flang \
        -DBLAS_LIBRARIES=/usr/lib/x86_64-linux-gnu/blas/libblas.so.3 \
        '-DLAPACK_LIBRARIES=/usr/lib/x86_64-linux-gnu/lapack/liblapack.so.3;/usr/lib/x86_64-linux-gnu/blas/libblas.so.3'
    cmake --build "$release" --target tensilelite-device-libraries hipblaslt-bench --parallel 6
fi
generate() (
    export TENSILELITE_GENERATOR_PYTHON_ROOT="$1" TENSILELITE_GENERATOR_NATIVE_ROOT="$release/tensilelite/rocisa"
    export PYTHONPATH="$project/tensilelite/scripts/generator-bootstrap:$1:$TENSILELITE_GENERATOR_NATIVE_ROOT"
    export LD_LIBRARY_PATH="$release/tensilelite/rocisa/rocisa:$release/tensilelite/rocisa/stinkytofu:$release/origami:$release/tensilelite:${LD_LIBRARY_PATH:-}"
    cd "$release/device-library"
    python3 -c 'import rocisa, tensilelite; print(tensilelite.__file__, rocisa._rocisa.__file__)'
    python3 -m tensilelite create-library --architecture=gfx1201 --cxx-compiler=/opt/rocm/bin/amdclang++ \
        --jobs=6 --keep-build-tmp --logic-filter="$filter" "$project/library" "$root/$2" HIP > "$logs/$2.log" 2>&1 \
        || { tail -25 "$logs/$2.log"; exit 1; }
)
if [[ ${1:-} == --strip ]]; then
    "$here/strips.py" stage
    generate "$root/strip-python" strip
    "$here/strips.py" check | tee "$logs/strip-compare.log"
    exit 0
fi
"$here/panels.py" stage
generate "$release/tensilelite-generator/python" control
generate "$root/panel-python" panel
"$here/panels.py" check | tee "$logs/compare.log"
