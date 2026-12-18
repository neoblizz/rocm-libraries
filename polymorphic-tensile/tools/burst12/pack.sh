#!/bin/bash
# Usage: ptslurm submit mi355x m12-packets --nogpu -- bash ../../stage/pack.sh
set -euo pipefail
umask 077
ulimit -c 0
[[ $SLURM_JOB_NAME == pt-m12-packets* && $PT_CPU_ONLY:$HIP_VISIBLE_DEVICES:$ROCR_VISIBLE_DEVICES == 1:-1: ]]
[[ $(cat /opt/rocm/.info/version) == 7.2.2 && $SLURM_CPUS_PER_TASK == 16 ]]
base=$HOME/pt-data/codex-burst12
root=$base/equality-build
stage=$base/stage
src=$root/src
build=$root/build
export CPLUS_INCLUDE_PATH=$root/deps/include OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export LD_LIBRARY_PATH="$build/library:$build/tensilelite:$ROCM_PATH/lib:$ROCM_PATH/llvm/lib"
cp "$stage"/{pack.cpp,probe.cpp,compile.sh,pack.sh,sources.sha256} .
sha256sum --status -c sources.sha256
bash compile.sh "$src" "$build" > compiler.log
mkdir reports
for number in 01 02 03 04 05 06 07 08 09; do
    folder=$base/jobs/m12-build-$number
    [[ $(cat "$folder/result") == 0 ]]
    (cd "$folder"; sha256sum --status -c files.sha256)
    cmp "$folder/objects.sha256" "$base/jobs/m12-build-01/objects.sha256"
    files=("$folder"/tables/TensileLibrary_*ID75a3*.dat.zlib)
    [[ ${#files[@]} == 1 && -f ${files[0]} ]]
    cp "$stage/queries/$number.in" reports/
    ./pack "${files[0]}" < "reports/$number.in" > "reports/$number.packets" 2> "reports/$number.diagnostics"
    ./pack "${files[0]}" < "reports/$number.in" > "reports/$number.again" 2> "reports/$number.second"
    cmp "reports/$number.packets" "reports/$number.again"
    cmp "reports/$number.diagnostics" "reports/$number.second"
done
hipcc --offload-arch=gfx950 -O3 -std=c++17 -Wl,--export-dynamic -DROCM_USE_FLOAT16 \
    -I"$src/projects/hipblaslt/library/include" -I"$build/library/include" -I"$ROCM_PATH/include" \
    probe.cpp -L"$build/library" -lhipblaslt -ldl -lcrypto -o probe
ldd -r ./probe > probe.links
if grep -E 'not found|undefined symbol' probe.links; then exit 3; fi
sha256sum "$build/library/libhipblaslt.so" "$build/tensilelite/libtensilelite-host.so" \
    "$ROCM_PATH/lib/libamdhip64.so" "$ROCM_PATH/bin/amdclang++" | sed -E 's@  .*/@  @' >objects.sha256
cmp objects.sha256 "$base/jobs/m12-build-01/objects.sha256"
sha256sum pack probe objects.sha256 reports/* > files.sha256
echo 'repeated packet replay complete'
