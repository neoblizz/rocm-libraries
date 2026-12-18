#!/usr/bin/env bash
# Usage: bash ../../bundle/build.sh (only via job.sh in a masked Slurm allocation)
set -euo pipefail
umask 077
test "${SLURM_JOB_NAME:?}" = "pt-p5-${PWD##*/}"
test "$PT_CPU_ONLY:$HIP_VISIBLE_DEVICES:$ROCR_VISIBLE_DEVICES" = '1:-1:'
test "$SLURM_NNODES:$SLURM_NTASKS:$SLURM_CPUS_PER_TASK" = '1:1:16'
root=$HOME/pt-data/codex-gfx950-11
bundle=$root/bundle
source_dir=$root/src
build=$root/build
test "$PWD" = "$root/jobs/${PWD##*/}"
ulimit -c 0
export ROCM_PATH=/opt/rocm OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONNOUSERSITE=1
export PATH=$ROCM_PATH/bin:$ROCM_PATH/llvm/bin:/usr/local/bin:/usr/bin:/bin
export LD_LIBRARY_PATH=$build/library:$build/tensilelite:$ROCM_PATH/lib:$ROCM_PATH/llvm/lib
unset PYTHONPATH VIRTUAL_ENV
space() {
    df -B1G --output=avail /
    for disk in / "$root"; do (( $(df -B1 --output=avail "$disk" | tail -1) >= 4 * 1024**3 )); done
}
space
(cd "$bundle" && sha256sum --status -c SHA256SUMS && sha256sum --status -c DEPS)
cp "$bundle"/{SHA256SUMS,DEPS,*.commit,filter} .
printf '%s' "$SLURMD_NODENAME" | sha256sum | cut -c1-64 >node.sha256
filter=$(cat filter)
case $filter in
    gfx950/gfx950/GridBased/gfx950_Cijk_Ailk_Bjlk_BBS_BH_Bias_BiasSrcB_SAV_UserArgs) release=GradB; family=build ;;
    gfx950/gfx950/GridBased/gfx950_Cijk_Ailk_Bjlk_I8II_BH_UserArgs) release=PlainI8; family=ga4 ;;
    *) exit 2 ;;
esac
test "${PWD##*/}" = "$family-${PWD##*-}"
logic=$root/logic-$release
device=$root/device-$release
if [[ ! -f $root/archive.sha256 ]]; then
    mkdir -p "$source_dir"
    tar -xzf "$bundle/source.tar.gz" -C "$source_dir"
    sha256sum "$bundle/source.tar.gz" >"$root/archive.sha256"
fi
sha256sum --status -c "$root/archive.sha256"
mkdir -p "$logic/${filter%/*}"
if ! cmp -s "$bundle/logic.yaml" "$logic/$filter.yaml"; then cp "$bundle/logic.yaml" "$logic/$filter.yaml"; fi
test "$(find "$logic" -type f -name '*.yaml' | wc -l)" = 1
if ! cmp -s DEPS "$root/installed.deps"; then
    space
    python3 -m venv --without-pip "$root/venv"
    python3 -m pip --isolated --python "$root/venv/bin/python" install --no-index --no-deps "$bundle"/wheels/*.whl
    mkdir -p "$root/msgpack"
    tar --strip-components=1 -xzf "$bundle/msgpack.tar.gz" -C "$root/msgpack"
    space
    cmake -S "$root/msgpack" -B "$root/msgpack-build" -DMSGPACK_USE_BOOST=OFF -DMSGPACK_CXX17=ON \
        -DMSGPACK_BUILD_TESTS=OFF -DMSGPACK_BUILD_EXAMPLES=OFF -DMSGPACK_BUILD_DOCS=OFF \
        -DCMAKE_INSTALL_PREFIX="$root/deps"
    cmake --install "$root/msgpack-build" >msgpack.log
    cp DEPS "$root/installed.deps"
fi
cmp DEPS "$root/installed.deps"
export VIRTUAL_ENV=$root/venv PATH=$root/venv/bin:$PATH PIP_NO_INDEX=1
export CPLUS_INCLUDE_PATH=$root/deps/include
{
    python3 --version
    cmake --version
    ninja --version
    amdclang++ --version
    hipconfig --version
    python3 -m nanobind --cmake_dir
} >versions
space
cmake -G Ninja -B "$build" -S "$source_dir/projects/hipblaslt" -DGPU_TARGETS=gfx950 \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX="$root/install" -DCMAKE_INSTALL_LIBDIR=lib \
    -DCMAKE_PREFIX_PATH="$root/deps;$ROCM_PATH" -DROCM_PATH="$ROCM_PATH" \
    -DCMAKE_CXX_COMPILER="$ROCM_PATH/bin/amdclang++" -DCMAKE_C_COMPILER="$ROCM_PATH/bin/amdclang" \
    -DPython_EXECUTABLE="$VIRTUAL_ENV/bin/python" -DPython3_EXECUTABLE="$VIRTUAL_ENV/bin/python" \
    -DFETCHCONTENT_TRY_FIND_PACKAGE_MODE=ALWAYS -Dnanobind_DIR="$(python3 -m nanobind --cmake_dir)" \
    -DFETCHCONTENT_FULLY_DISCONNECTED=ON -DMSGPACK_USE_BOOST=OFF -DTENSILELITE_BUILD_PARALLEL_LEVEL=16 \
    -DORIGAMI_ENABLE_NN=OFF -DORIGAMI_ENABLE_OLC=OFF -DHIPBLASLT_ENABLE_ROCROLLER=OFF \
    -DHIPBLASLT_ENABLE_CLIENT=OFF -DHIPBLASLT_ENABLE_MARKER=OFF -DHIPBLASLT_ENABLE_AMD_SMI=OFF \
    -DHIPBLASLT_ENABLE_DEVICE=ON -DHIPBLASLT_ENABLE_MATRIX_TRANSFORM=OFF -DHIPBLASLT_ENABLE_EXTOPS=OFF \
    -DHIPBLASLT_BUILD_TESTING=OFF -DHIPBLASLT_ENABLE_SAMPLES=OFF -DHIPBLASLT_ENABLE_BLIS=OFF \
    -DHIPBLASLT_ENABLE_YAML=OFF -DTENSILELITE_ENABLE_ASM_COMMENTS=OFF \
    -DHIPBLASLT_LIBLOGIC_PATH="$logic" -DHIPBLASLT_TENSILE_LIBPATH="$device" -DTENSILELITE_LOGIC_FILTER="$filter"
space
cmake --build "$build" --parallel 16 --target hipblaslt tensilelite-device-libraries
space
mkdir -p tables
mapfile -t images < <(find "$device/library" -type f \( -name '*.dat.zlib' -o -name '*.co' -o -name '*.hsaco' \))
test "${#images[@]}" -gt 0
cp "${images[@]}" tables/
test "$(find tables -type f | wc -l)" = "${#images[@]}"
ln -s tables "$release"
cp "$bundle"/{pack.cpp,pack.py,pack.sh,probe.cpp,reserved.json} .
sha256sum "$build/library/libhipblaslt.so" "$build/tensilelite/libtensilelite-host.so" \
    "$ROCM_PATH/lib/libamdhip64.so" "$ROCM_PATH/bin/amdclang++" | sed -E 's@  .*/@  @' >objects.sha256
bash pack.sh "$source_dir" "$build"
python3 -B pack.py tables reserved.json >inputs.txt
./pack . <inputs.txt >packets.txt
./pack . <inputs.txt | cmp - packets.txt
sha256sum pack >>objects.sha256
if [[ $family = build ]]; then
    space
    hipcc --offload-arch=gfx950 -O3 -std=c++17 -Wl,--export-dynamic -DROCM_USE_FLOAT16 \
        -I"$source_dir/projects/hipblaslt/library/include" -I"$build/library/include" -I"$ROCM_PATH/include" \
        probe.cpp -L"$build/library" -lhipblaslt -ldl -lcrypto -o probe
    sha256sum probe >>objects.sha256
fi
sha256sum *commit filter versions DEPS SHA256SUMS reserved.json objects.sha256 node.sha256 \
    tables/* inputs.txt packets.txt >files.sha256
echo 'masked pack complete'
