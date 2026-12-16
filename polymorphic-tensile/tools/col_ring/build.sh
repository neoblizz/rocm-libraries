#!/usr/bin/env bash
# Usage: build.sh native|baseline|ring|client|square (CPU); handoff|coverage for the isolated host series.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
project=$(cd "$here/../../../projects/hipblaslt" && pwd)
root=${COL_BUILD_ROOT:-$HOME/pt-build/codex-col-parity}
release=$root/release
data=${COL_DATA_ROOT:-$HOME/pt-data/codex-col-parity}
export PATH="$HOME/.local/bin:/usr/local/bin:/opt/rocm/bin:/usr/bin:/bin" ROCM_PATH=/opt/rocm
export ROCISA_BACKEND=rocisa PYTHONDONTWRITEBYTECODE=1 CMAKE_BUILD_PARALLEL_LEVEL=4
mkdir -p "$data" "$root"
cd "$project"

generate() (
    export TENSILELITE_GENERATOR_PYTHON_ROOT="$1" TENSILELITE_GENERATOR_NATIVE_ROOT="$release/tensilelite/rocisa"
    export PYTHONPATH="$project/tensilelite/scripts/generator-bootstrap:$1:$TENSILELITE_GENERATOR_NATIVE_ROOT"
    export LD_LIBRARY_PATH="$release/tensilelite/rocisa/rocisa:$release/tensilelite/rocisa/stinkytofu:$release/origami:$release/tensilelite"
    cd "$release/device-library"
    python3 -c 'import rocisa,tensilelite; print(tensilelite.__file__,rocisa._rocisa.__file__)'
    python3 -m tensilelite create-library --architecture=gfx1201 --cxx-compiler=/opt/rocm/bin/amdclang++ \
        --jobs=4 --keep-build-tmp --logic-filter='gfx1201/*/*' "$root/logic" "$root/$2" HIP >"$data/$2.log" 2>&1 \
        || { tail -25 "$data/$2.log"; exit 1; }
)

source_python=$release/tensilelite-generator/python
case ${1-} in
    native|handoff)
        targets=(hipblaslt tensilelite-generator)
        if [[ $1 = handoff ]]; then
            release=$root/handoff
            targets=(tensilelite-host)
        fi
        cmake -B "$release" -S . -DGPU_TARGETS=gfx1201 -DCMAKE_BUILD_TYPE=Release \
            -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DMSGPACK_USE_BOOST=OFF -DHIPBLASLT_ENABLE_YAML=OFF \
            -DTENSILELITE_BUILD_PARALLEL_LEVEL=4 -DTENSILELITE_LOGIC_FILTER='gfx1201/GridBased/*Alik_Bljk_HHS*' \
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
        cmake --build "$release" --target "${targets[@]}" --parallel 4
        ;;
    baseline)
        dir=library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full
        for dtype in HHS B8SS F8B8SS F8SS; do
            files=("$dir"/gfx1201/*/gfx1201_Cijk_Alik_Bljk_"${dtype}"_BH_Bias_SHB_HA_S_SAB_SCD_SAV_UserArgs.yaml)
            [[ ${#files[@]} == 1 && -f ${files[0]} ]]
            target=$root/logic/${files[0]#"$dir"/}
            mkdir -p "$(dirname "$target")"
            cp "${files[0]}" "$target"
        done
        generate "$source_python" base
        generate "$source_python" repeat
        ;;
    ring)
        "$here/generate.py" stage
        generate "$root/ring-python" ring
        "$here/generate.py" check
        ;;
    square)
        "$here/square.py" stage
        generate "$root/square-python" square
        "$here/square.py" check
        ;;
    client)
        hipcc --offload-arch=gfx1201 -std=c++20 -O3 -DROCM_USE_FLOAT16 -I"$project/library/include" \
            -I/opt/rocm/include "$here/client.cpp" -o "$root/client" -L"$release/library" \
            -lhipblaslt -Wl,-rpath,"$release/library" -lcrypto
        ;;
    coverage)
        host=$root/handoff
        /opt/rocm/bin/amdclang++ -std=gnu++20 -O1 -DNDEBUG -DMSGPACK_DEFAULT_API_VERSION=3 \
            -DHIPBLASLT_ENABLE_MXDATAGENERATOR -DORIGAMI_ENABLE_NN=0 -DORIGAMI_ENABLE_OLC=1 \
            -DORIGAMI_STATIC -DTENSILE_MSGPACK -DUSE_PROF_API=1 -D__HIP_HCC_COMPAT_MODE__=1 \
            -D__HIP_PLATFORM_AMD__=1 -Itensilelite/include -I"$host/tensilelite/include" -Itensilelite/rocisa \
            -I../../shared/origami/include -I"$host/origami/include" -I../../shared/mxdatagenerator/lib/include \
            -isystem /opt/rocm/include -x hip --offload-arch=gfx1201 --offload-host-only \
            tensilelite/tests/ContractionSolutionCoverage_test.cpp -L"$host/tensilelite" -L/usr/local/lib \
            -Wl,-rpath,"$host/tensilelite" -ltensilelite-host -L/opt/rocm/lib -lamdhip64 \
            -lgtest_main -lgtest -lpthread -o "$host/coverage"
        ;;
    *) echo "usage: $0 native|baseline|ring|client|square|handoff|coverage" >&2; exit 2 ;;
esac
