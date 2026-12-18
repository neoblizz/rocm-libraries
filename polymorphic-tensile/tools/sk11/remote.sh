#!/usr/bin/env bash
# Usage: via tools/sk11/pool.sh only. Stage, build or inspect a single CPU-only release.
set -euo pipefail
umask 077
ulimit -c 0
root=$HOME/pt-data/codex-sk11
host=$HOME/pt-data/codex-detaxis/host
base=$host/build-gfx942
test "$PWD" = "$root" && test "$HIP_VISIBLE_DEVICES" = -1
test ! -e "$HOME/pt-locks/pool/HOLD"
if [[ $1 != gate && $1 != timed ]]; then test "$(ps -o ni= -p $$ | xargs)" = 19; fi
export PATH=$HOME/.local/bin:/opt/rocm/bin:/opt/rocm/llvm/bin:/usr/local/bin:/usr/bin:/bin
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 ROCR_VISIBLE_DEVICES=''
export ROCM_PATH=/opt/rocm ROCM_VERSION=7.2.26015
df -B1G --output=avail .; free -g | head -2
(( $(df -B1 --output=avail . | tail -1) >= 12 * 1024**3 ))
(cd "$base"; sha256sum --status -c - <<'SHA'
1d7e95282c5f766d8d5491594f7683902d4d73bb428496ef4730de174a16e78b  library/libhipblaslt.so
8ce886660e7b4cb59f33392a1fde9107cbcb6fbd785c6ade2157d0afd0925d99  tensilelite/libtensilelite-host.so
SHA
)
family=aquavanjaram/gfx942/GridBased
logic=projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/$family
component=projects/hipblaslt/tensilelite
export TENSILELITE_GENERATOR_PYTHON_ROOT=$root/$component
export TENSILELITE_GENERATOR_NATIVE_ROOT=$root/native
export PYTHONPATH=$host/src/$component/scripts/generator-bootstrap:$TENSILELITE_GENERATOR_PYTHON_ROOT:$TENSILELITE_GENERATOR_NATIVE_ROOT
export LD_LIBRARY_PATH=$root/native/stinkytofu:$base/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib
guard() {
    python3 -c '
import os, signal, subprocess, sys, time
from pathlib import Path
hold = Path.home() / "pt-locks/pool/HOLD"
if hold.exists():
    sys.exit(75)
child = subprocess.Popen(sys.argv[1:], start_new_session=True)
end = time.monotonic() + 248
while child.poll() is None:
    if hold.exists() or time.monotonic() >= end:
        os.killpg(child.pid, signal.SIGTERM)
        child.wait(timeout=15)
        sys.exit(75)
    time.sleep(0.5)
sys.exit(child.returncode)
' "$@"
}
case $1 in
    gate|timed)
        [[ $2 =~ ^$1-[0-9a-f]{40}$ ]]
        cd "$2/polymorphic-tensile"
        test "$(git rev-parse HEAD)" = "${2#*-}"
        unset ROCR_VISIBLE_DEVICES LD_LIBRARY_PATH
        export PYTHONPATH=tools
        guard python3 -B -m sk11.controller "$1" run ;;
    stage)
        cp -arn "$host/src/$component/tensilelite" "$component/"
        python3 - "$logic" <<'PY'
from pathlib import Path
import hashlib, json, sys
sources = json.load(open('polymorphic-tensile/graph/sk11/census.json'))['files']
files = sorted(Path(sys.argv[1]).glob('*.yaml'))
assert len(files) == 4
for path in files:
    entry = sources['gfx942/GridBased/' + path.name]
    assert entry['dtype'] == 'f64/f64/f64' and hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256']
    print(entry['layout'], entry['sha256'])
PY
        cmake --version | head -1; python3 -m nanobind --cmake_dir | wc -l
        python3 -c 'import importlib.util as util; print({m:bool(util.find_spec(m)) for m in "pandas filelock networkx elftools".split()})'
        ;;
    generator)
        cmake -S "$host/src/$component/rocisa" -B native -DCMAKE_BUILD_TYPE=Release -DGPU_TARGETS=gfx942 \
            -DROCM_PATH=/opt/rocm -DCMAKE_CXX_COMPILER=/opt/rocm/bin/amdclang++ -DCMAKE_PREFIX_PATH="$root;/opt/rocm" \
            -DCMAKE_MODULE_PATH="$root/share/rocmcmakebuildtools/cmake" \
            -Dnanobind_DIR="$(python3 -m nanobind --cmake_dir)" -DORIGAMI_ENABLE_FETCH=OFF \
            -DFETCHCONTENT_FULLY_DISCONNECTED=ON -DORIGAMI_ENABLE_NN=OFF >configure.log 2>&1 || { tail -20 configure.log; exit 1; }
        guard cmake --build native --target _rocisa --parallel 16 >generator.log 2>&1 || { tail -20 generator.log; exit 1; }
        sha256sum native/rocisa/_rocisa*.so
        python3 -m tensilelite create-library --help > generator.help
        ;;
    library)
        [[ $2 =~ ^[NT][NT]$ ]]
        [[ ${2:0:1} == T ]] && left=Alik || left=Ailk
        [[ ${2:1:1} == T ]] && right=Bjlk || right=Bljk
        folder="$root/$2"
        mkdir -p "$folder/library/$family"
        test ! -f "$folder/device.sha256"
        cp "$logic/aquavanjaram_Cijk_${left}_${right}_D_B_UserArgs.yaml" "$folder/library/$family/"
        cd "$folder"
        sha256sum library/$family/*.yaml >logic.sha256
        guard python3 -m tensilelite create-library --architecture=gfx942 --cxx-compiler=/opt/rocm/bin/amdclang++ \
            --jobs=16 "--logic-filter=$family/*" --disable-asm-comments "$PWD/library" "$PWD/Tensile" HIP \
            >build.log 2>&1 || { tail -c 1900 build.log; exit 1; }
        (cd Tensile/library/gfx942; sha256sum *) >device.sha256
        du -sh Tensile; cat device.sha256 ;;
    build)
        cp tools/sk11/pack.cpp .
        sed 's@-ltensilelite-host @-ltensilelite-host -L"$build/origami" -lorigami @' tools/detaxis/pack.sh > pack.sh
        sha256sum "$base/origami/liborigami.a" | cut -c1-64
        guard bash pack.sh "$host/src" "$base" ;;
    packets|controls)
        cmp pack.cpp tools/sk11/pack.cpp
        export PYTHONPATH=$root/tools
        guard python3 -B -m sk11.capture "$1" ;;
    probe)
        cd probe
        for layout in NN NT TN TT; do
            (cd "../$layout/Tensile/library/gfx942"; sha256sum --status -c "$root/$layout/device.sha256")
            mkdir -p inputs
            ln -sfn "$root/$layout/Tensile/library/gfx942" "inputs/$layout"
        done
        guard bash build.sh build probe
        export LD_LIBRARY_PATH=$base/library:$base/tensilelite:/opt/rocm/lib:/opt/rocm/llvm/lib
        ldd -r probe > probe.links
        if grep -E 'not found|undefined symbol' probe.links; then exit 3; fi
        python3 -B - "$base" <<'PY'
import hashlib, json, sys
from pathlib import Path
def digest(file):
    return hashlib.sha256(Path(file).read_bytes()).hexdigest()
tables = json.load(open('binding.json'))['files']
images = {path.name: {file.name: digest(file) for file in path.iterdir()} for path in Path('inputs').iterdir()}
assert images == {name: table['files'] for name, table in tables.items()}
libraries = {key: digest(Path(sys.argv[1]) / key) for key in ('library/libhipblaslt.so', 'tensilelite/libtensilelite-host.so')}
build = dict(probe=digest('probe'), probe_source=digest('probe.cpp'), hip=digest('/opt/rocm/lib/libamdhip64.so'),
             probe_inputs=True, libraries=libraries, releases=images, binding=digest('binding.json'))
Path('../build.json').write_text(json.dumps(build, sort_keys=True, separators=(',', ':')) + '\n')
PY
        ;;
    *) exit 2 ;;
esac
