#!/bin/bash
# Usage: bash host.sh gfx1201|gfx942 (ptslurm --nogpu, private ROCm 7.1 prefix).
set -euo pipefail
[[ $SLURM_JOB_NAME == pt-* && $PT_CPU_ONLY == 1 && $HIP_VISIBLE_DEVICES == -1 ]]
[[ $(cat "$ROCM_PATH/.info/version") == 7.1.0 ]]
base=$HOME/pt-data/codex-burst11
arch=$1
case $arch in
    gfx1201) digest=5db7f07abf8a55a8d355efcf95d813c1d4811151a687dc91cde6f47f735ee3f6; marker=ON ;;
    gfx942) digest=c3228a3b66533bb004ea42e7b5e9d3e7453b7cecbd1c18f4606b929edac1a9ce; marker=OFF ;;
    *) exit 2 ;;
esac
export PATH="$base/sdk/py/cmake/data/bin:$base/sdk/py/ninja/data/bin:$base/sdk/py/bin:$PATH"
export PYTHONPATH="$base/sdk/py" PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
src=$base/src-$arch
out=$base/build-$arch
echo "$digest  $base/stage/$arch.tar.xz" | sha256sum -c -
if [[ ! -e $src ]]; then
    mkdir "$src.tmp"
    tar -xJf "$base/stage/$arch.tar.xz" -C "$src.tmp"
    mv -T "$src.tmp" "$src"
fi
free -g
df -B1G --output=avail "$base"
test "$(df -B1 --output=avail "$base" | tail -1)" -ge 4294967296
if [[ ! -e $base/sdk/mp/include/msgpack.hpp ]]; then
    cmake -G Ninja -S "$base/sdk/msgpack" -B "$base/sdk/mp-build" -DCMAKE_INSTALL_PREFIX="$base/sdk/mp" \
        -DMSGPACK_USE_BOOST=OFF -DMSGPACK_CXX17=ON -DMSGPACK_BUILD_TESTS=OFF \
        -DMSGPACK_BUILD_DOCS=OFF -DMSGPACK_BUILD_EXAMPLES=OFF
    cmake --install "$base/sdk/mp-build" > "$PT_JOB_DIR/msgpack.install"
fi
cmake -S "$src/projects/hipblaslt" -B "$out" -G Ninja \
    -DGPU_TARGETS="$arch" -DCMAKE_BUILD_TYPE=Release -DMSGPACK_USE_BOOST=OFF \
    -DHIPBLASLT_ENABLE_YAML=OFF -DHIPBLASLT_ENABLE_DEVICE=OFF -DHIPBLASLT_ENABLE_CLIENT=OFF \
    -DHIPBLASLT_ENABLE_ROCROLLER=OFF -DHIPBLASLT_ENABLE_A2A_SDMA_CLIENTS=OFF -DHIPBLASLT_ENABLE_BLIS=OFF \
    -DHIPBLASLT_ENABLE_MARKER="$marker" -DHIPBLASLT_ENABLE_FETCH=OFF -DFETCHCONTENT_FULLY_DISCONNECTED=ON \
    -DCMAKE_PREFIX_PATH="$ROCM_PATH;$base/sdk/mp" \
    -DROCM_PATH="$ROCM_PATH" -DROCM_HOME="$ROCM_PATH" -DCMAKE_INSTALL_LIBDIR=lib -DCMAKE_BUILD_WITH_INSTALL_RPATH=ON \
    -DCMAKE_CXX_COMPILER="$ROCM_PATH/llvm/bin/amdclang++" -DCMAKE_C_COMPILER="$ROCM_PATH/llvm/bin/amdclang" \
    -DCMAKE_ASM_COMPILER="$ROCM_PATH/llvm/bin/amdclang" \
    -DCMAKE_INSTALL_PREFIX="$out/install" -DCPACK_PACKAGING_INSTALL_PREFIX="$ROCM_PATH"
cmake --build "$out" --target hipblaslt --parallel "${SLURM_CPUS_PER_TASK:?}"
cd "$out"
export LD_LIBRARY_PATH="$out/library:$out/tensilelite:$LD_LIBRARY_PATH"
ldd -r library/libhipblaslt.so > "$PT_JOB_DIR/host.links" 2>&1
if grep -E 'not found|undefined symbol' "$PT_JOB_DIR/host.links"; then exit 3; fi
sha256sum library/libhipblaslt.so tensilelite/libtensilelite-host.so "$ROCM_PATH/lib/libamdhip64.so" > "$PT_JOB_DIR/host.sha256"
if [[ $arch == gfx1201 ]]; then
    cd "$base/kit"
    echo '21b9d9d319ae9472213427bd5d4ddf8dc86a0fb3e406f61a769f9f3e8ad794f7  SHA256SUMS' | sha256sum -c -
    sha256sum --quiet -c SHA256SUMS
    hipcc -O2 -std=c++17 --offload-arch=gfx1201 -DROCM_USE_FLOAT16 \
        -I "$src/projects/hipblaslt/library/include" -I "$out/library/include" -I "$ROCM_PATH/include" \
        events.cpp -L "$out/library" -lhipblaslt -ldl -lcrypto -o pt9events
    ldd -r ./pt9events > "$PT_JOB_DIR/w.links" 2>&1
    if grep -E 'not found|undefined symbol' "$PT_JOB_DIR/w.links"; then exit 3; fi
    sha256sum events.cpp staging.hpp pt9events > "$PT_JOB_DIR/w.sha256"
fi
echo "verified host $arch"
