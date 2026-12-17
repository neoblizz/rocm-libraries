#!/usr/bin/env bash
# Usage: build.sh archive FILE | host | devices DEST GENERATOR_BUILD | harness (CPU only)
set -euo pipefail
export HIP_VISIBLE_DEVICES=-1 ROCM_PATH=/opt/rocm PYTHONDONTWRITEBYTECODE=1
export PATH="$HOME/.local/bin:/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/local/bin:/usr/bin:/bin"
tip=5ecc792883c8a818715620243f2b4195dc23917e
case $1 in
archive)
    git merge-base --is-ancestor "$tip" origin/pt/handoff-uso2-start-count
    git archive "$tip" CMakeLists.txt CMakePresets.json cmake shared projects/hipblas-common projects/hipblaslt \
        ':!projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full' | gzip -1 > "$2"
    ;;
host)
    test ! -d build-gfx942
    git_id=$(gzip -dc source.tar.gz | git get-tar-commit-id; true) || true
    test "$git_id" = "$tip"
    mkdir src
    tar -xzf source.tar.gz -C src
    sed -e 's/-DCMAKE_BUILD_TYPE=Release/-DCMAKE_BUILD_TYPE=Release -DHIPBLASLT_ENABLE_DEVICE=OFF/' \
        -e 's/--parallel/--target hipblaslt --parallel/' fe2_build.sh | bash -s -- "$PWD" gfx942 unused 3
    sha256sum build-gfx942/{library/libhipblaslt.so,tensilelite/libtensilelite-host.so}
    ;;
devices)
    source_root=$(git rev-parse --show-toplevel)
    build=$(realpath "$3")
    mkdir "$2"
    cd "$2"
    family=aquavanjaram/gfx942
    logic=projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full
    export ROCM_VERSION=7.2.26015 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
    export TENSILELITE_GENERATOR_PYTHON_ROOT="$build/tensilelite-generator/python"
    export TENSILELITE_GENERATOR_NATIVE_ROOT="$build/tensilelite/rocisa"
    export PYTHONPATH="$source_root/projects/hipblaslt/tensilelite/scripts/generator-bootstrap:$TENSILELITE_GENERATOR_PYTHON_ROOT:$TENSILELITE_GENERATOR_NATIVE_ROOT"
    export LD_LIBRARY_PATH="$build/tensilelite/rocisa/rocisa:$build/tensilelite/rocisa/stinkytofu:$build/origami:$build/tensilelite"
    for kind in Equality GridBased; do
        folder=$family/$kind
        mkdir -p "$kind/library/$folder"
        if [[ $kind == Equality ]]; then
            paths=("$source_root/$logic/$folder"/aquavanjaram_Cijk_{Alik,Ailk}_{Bljk,Bjlk}_{HHS,BBS}_BH_UserArgs.yaml)
        else
            paths=("$source_root/$logic/$folder"/aquavanjaram_Cijk_{Alik,Ailk}_{Bljk,Bjlk}_HHS_BH_Bias_HAS_SAV_UserArgs.yaml)
        fi
        for path in "${paths[@]}"; do
            if [[ -f $path ]]; then cp "$path" "$kind/library/$folder/"; fi
        done
        (cd "$kind" && python3 -m tensilelite create-library --architecture=gfx942 \
            --cxx-compiler=/opt/rocm/bin/amdclang++ --jobs=3 "--logic-filter=$folder/*" \
            --disable-asm-comments "$PWD/library" "$PWD/Tensile" HIP)
    done
    ;;
harness)
    build=$PWD/build-gfx942
    export LD_LIBRARY_PATH="$build/library:$build/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib"
    hipcc --offload-arch=gfx942 -O3 -std=c++17 -Wl,--export-dynamic -DROCM_USE_FLOAT16 \
        -Isrc/projects/hipblaslt/library/include -I"$build/library/include" -I/opt/rocm/include \
        frame.cpp -L"$build/library" -lhipblaslt -ldl -lcrypto -o frame
    ldd -r frame > links.txt
    if grep -E 'not found|undefined symbol' links.txt; then exit 3; fi
    sha256sum frame.cpp frame /opt/rocm/lib/libamdhip64.so "$build/library/libhipblaslt.so" \
        "$build/tensilelite/libtensilelite-host.so" | cut -c1-64
    ;;
*) exit 2 ;;
esac
