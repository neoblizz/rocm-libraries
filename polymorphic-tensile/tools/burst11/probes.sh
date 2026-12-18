#!/bin/bash
# Usage: bash probes.sh prepare ARCHIVE_SHA256 | build a|abi1|abi2v|abi2i|abi2g|add|g1 | check PANEL (ptslurm --nogpu).
set -euo pipefail
[[ $SLURM_JOB_NAME == pt-* && $PT_CPU_ONLY == 1 && $HIP_VISIBLE_DEVICES == -1 && -z $ROCR_VISIBLE_DEVICES ]]
[[ $(cat "$ROCM_PATH/.info/version") == 7.1.0 ]]
base=$HOME/pt-data/codex-burst11
root=$base/d21
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
df -B1G --output=avail "$base"
test "$(df -B1 --output=avail "$base" | tail -1)" -ge 4294967296
if [[ $1 == prepare ]]; then
    [[ $2 =~ ^[a-f0-9]{64}$ ]]
    echo "$2  $base/stage/d21.tar.xz" | sha256sum -c -
    mkdir "$root"
    cd "$root"
    tar --no-same-owner -xf "$base/stage/d21.tar.xz"
    echo '5af836935e0a496f5536c69800abec1b584a4e35e00c36149516f2579bb5a5c8  SHA256SUMS' | sha256sum -c -
    sha256sum --quiet -c SHA256SUMS
    bash tools/eval10/build.sh a
    for abi in abi1 abi2v abi2i abi2g; do bash tools/cover11/prepare.sh "$abi" "$abi"; done
    bash tools/add11/build.sh prepare add
    bash tools/perfwave9/build.sh prepare g1
    sed -i 's/gfx942, 304, "gfx942"/gfx1201, 32, "gfx1201"/' g1/pack.cpp
    grep -q '::gfx1201, 32, "gfx1201"' g1/pack.cpp
    patch --batch --fuzz=0 g1/probe.cpp < tools/add11/g1-probe.patch
    python3 - <<'PY'
import hashlib, json, pathlib
for panel, abi in [('A', 'a'), ('L3', 'abi1'), ('L4', 'abi1'), ('L5', 'abi2v'), ('L6', 'abi2i'), ('L7', 'abi2g')]:
    build = json.loads(pathlib.Path('panels', panel + '.json').read_bytes())['build']
    for program in ('probe', 'pack'):
        if hashlib.sha256(pathlib.Path(abi, program + '.cpp').read_bytes()).hexdigest() != build[program + '_source']:
            raise ValueError('owner source drift: ' + panel + ' ' + program)
    print('owner source verified', panel, abi)
PY
    sha256sum {a,abi1,abi2v,abi2i,abi2g,g1}/{probe,pack}.cpp add/{control,probe}.cpp > "$PT_JOB_DIR/sources.sha256"
    cp "$PT_JOB_DIR/sources.sha256" sources.sha256
    exit 0
fi
cd "$root"
sha256sum --quiet -c sources.sha256
arch=gfx942
case $1 in
    build)
        abi=$2
        case $abi in a|abi1|abi2v|abi2i|abi2g|add) ;; g1) arch=gfx1201 ;; *) exit 2 ;; esac ;;
    check)
        case $2 in A) abi=a ;; L3|L4) abi=abi1 ;; L5) abi=abi2v ;; L6) abi=abi2i ;; L7) abi=abi2g ;; *) exit 2 ;; esac ;;
    *) exit 2 ;;
esac
src=$base/src-$arch
build=$base/build-$arch
export LD_LIBRARY_PATH="$build/library:$build/tensilelite:$ROCM_PATH/lib:$ROCM_PATH/llvm/lib"
cd "$abi"
if [[ $1 == check ]]; then
    sha256sum --quiet -c build.sha256
    ./pack ../inputs < "../panels/$2.input" > "$2.packets"
    cmp "$2.packets" "../panels/$2.tsv"
    sha256sum "$2.packets" > "$PT_JOB_DIR/$2.sha256"
    echo "verified $2 exact serialization"
    exit 0
fi
if [[ $abi == add ]]; then
    hipcc --offload-arch=gfx942 -O3 -std=c++17 control.cpp -o control
    second=control
else
    export CPLUS_INCLUDE_PATH="$base/sdk/mp/include"
    sed -e "s|/opt/rocm/bin/amdclang++|$ROCM_PATH/llvm/bin/amdclang++|g" -e "s|/opt/rocm/|$ROCM_PATH/|g" \
        -e "s/--offload-arch=gfx942/--offload-arch=$arch/" pack.sh | bash -s -- "$src" "$build"
    unset CPLUS_INCLUDE_PATH
    second=pack
fi
hipcc --offload-arch="$arch" -O3 -std=c++17 -Wl,--export-dynamic -DROCM_USE_FLOAT16 \
    -I"$src/projects/hipblaslt/library/include" -I"$build/library/include" -I"$ROCM_PATH/include" \
    probe.cpp -L"$build/library" -lhipblaslt -ldl -lcrypto -o probe
for target in probe "$second"; do
    ldd -r "./$target" > "$PT_JOB_DIR/$abi-$target.links" 2>&1
    if grep -E 'not found|undefined symbol' "$PT_JOB_DIR/$abi-$target.links"; then exit 3; fi
done
sha256sum probe.cpp probe "$second.cpp" "$second" "$ROCM_PATH/lib/libamdhip64.so" \
    "$build/library/libhipblaslt.so" "$build/tensilelite/libtensilelite-host.so" > build.sha256
cp build.sha256 "$PT_JOB_DIR/$abi.sha256"
echo "verified $abi build $arch"
