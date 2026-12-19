#!/bin/bash
# Usage: ptslurm submit mi355x m12-build-NN --nogpu -- bash ../../stage/build.sh NN
set -euo pipefail
umask 077
ulimit -c 0
[[ $1 =~ ^0[1-9]$ && $SLURM_JOB_NAME == pt-m12-build-"$1"* ]]
[[ $PT_CPU_ONLY:$HIP_VISIBLE_DEVICES:$ROCR_VISIBLE_DEVICES == 1:-1: && $SLURM_CPUS_PER_TASK == 16 ]]
[[ $(cat /opt/rocm/.info/version) == 7.2.2 ]]
base=$HOME/pt-data/codex-burst12
old=$HOME/pt-data/codex-gfx950-11
bundle=$old/bundle
stage=$base/stage
root=$base/equality-build
mkdir -p "$root"
source_dir=$root/src
build=$root/build
device=$root/device-$1
logic=$root/logic-$1
[[ $PWD == "$base/jobs/${SLURM_JOB_NAME#pt-}" ]]
unset PYTHONPATH VIRTUAL_ENV
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export PATH=$ROCM_PATH/bin:$ROCM_PATH/llvm/bin:/usr/local/bin:/usr/bin:/bin
export LD_LIBRARY_PATH=$build/library:$build/tensilelite:$ROCM_PATH/lib:$ROCM_PATH/llvm/lib
space() {
    for disk in / "$base"; do (( $(df -B1 --output=avail "$disk" | tail -1) >= 8 * 1024**3 )); done
}
space
echo "cd51423a45b2d7f9d567e70b672ee289294c07abf9352d36296a87039b9a19c6  $stage/original-build.sh" | sha256sum -c -
echo "23788aa5c1fb281c6257258bea6d5578aa47d6218ab4ae1ab381fac55383c279  $bundle/source.tar.gz" | sha256sum -c -
echo "bb02261c50699b0ffde04781aafedbda083d4704714b3a844a4dfc73d5652dfe  $bundle/DEPS" | sha256sum -c -
(cd "$bundle" && sha256sum --status -c DEPS)
cp "$bundle/DEPS" .
if [[ ! -d $source_dir ]]; then
    mkdir "$root/source-$SLURM_JOB_ID"
    tar --no-same-owner -xzf "$bundle/source.tar.gz" -C "$root/source-$SLURM_JOB_ID"
    mv "$root/source-$SLURM_JOB_ID" "$source_dir"
fi
read -r filter digest < "$stage/equality/$1.filter"
[[ $filter =~ ^gfx950/gfx950_id75a3/Equality/gfx950_[A-Za-z0-9_]+$ ]]
mkdir -p "$logic/${filter%/*}"
cp "$stage/equality/$1.yaml" "$logic/$filter.yaml"
echo "$digest  $logic/$filter.yaml" | sha256sum -c -
[[ $(find "$logic" -name '*.yaml' | wc -l) == 1 ]]
cp "$stage/equality/$1.filter" filter
sed -n '/^if ! cmp -s DEPS /,/^cmake --build /p' "$stage/original-build.sh" > recipe.sh
source recipe.sh
space
mkdir tables
find "$device/library" -type f \( -name '*.dat.zlib' -o -name '*.co' -o -name '*.hsaco' \) -exec cp -t tables/ -- {} +
test -n "$(find tables -name '*.dat.zlib' -print -quit)"
test -n "$(find tables -name '*.co' -print -quit)"
sha256sum "$build/library/libhipblaslt.so" "$build/tensilelite/libtensilelite-host.so" \
    "$ROCM_PATH/lib/libamdhip64.so" "$ROCM_PATH/bin/amdclang++" | sed -E 's@  .*/@  @' >objects.sha256
sha256sum filter DEPS recipe.sh versions objects.sha256 tables/* > files.sha256
echo 'masked release complete'
