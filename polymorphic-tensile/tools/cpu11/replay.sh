#!/usr/bin/env bash
# Usage: tools/cpu11/replay.sh wgm|gfx1260 --check|--write  (CPU only, from polymorphic-tensile)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
if [[ -e /dev/dxg && ! /dev/dxg -ef /dev/null ]]; then
    exec unshare -rm bash -ec 'mount --bind /dev/null /dev/dxg; test /dev/dxg -ef /dev/null; exec "$@"' _ "$here/replay.sh" "$@"
fi
export HIP_VISIBLE_DEVICES=-1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
cd "$here/../.."
case "${1:-}" in
    wgm)
        shift
        data="$HOME/pt-data/codex-gfx1201-10"
        export PYTHONPATH="tools:tools/demand:$data/native/py:$data/issue"
        exec python3 -B -m cpu11.native "$@" ;;
    gfx1260)
        shift
        [[ $# == 1 && ( $1 == --check || $1 == --write ) ]] || exit 2
        export PYTHONPATH=tools
        data="$HOME/pt-data/codex-cpu11"
        mkdir -p "$data"
        scratch=$(mktemp -d "$data/replay.XXXXXXXX")
        trap 'rm -rf "$scratch"' EXIT
        pin=$(python3 -B -c 'from cpu11.panels import BASE; print(BASE)')
        git -C .. archive "$pin" shared/origami | tar -xC "$scratch"
        patches="$PWD/handoff/origami-gfx1260"
        (cd "$scratch" && git apply --whitespace=error-all "$patches"/*.patch)
        src="$scratch/shared/origami"
        build="$scratch/build"
        catch=${CATCH_PREFIX:-$HOME/pt-data/codex-demand/catch}
        compiler=/opt/rocm/bin/amdclang++
        cmake -G Ninja -S "$src" -B "$build" -DCMAKE_CXX_COMPILER="$compiler" \
            -DCMAKE_PREFIX_PATH="/opt/rocm;$catch" -DCMAKE_BUILD_TYPE=Release -DGPU_TARGETS=gfx1201 \
            -DORIGAMI_ENABLE_NN=OFF -DORIGAMI_ENABLE_FETCH=OFF -DORIGAMI_ENABLE_OLC=ON \
            -DORIGAMI_BUILD_TESTING=ON -DORIGAMI_BUILD_SHARED_LIBS=ON > "$scratch/configure.log" || {
                tail -40 "$scratch/configure.log"; exit 1; }
        cmake --build "$build" -j2 > "$scratch/build.log" || { tail -40 "$scratch/build.log"; exit 1; }
        "$build/tests/origami-tests" '[gfx1260]'
        ctest --test-dir "$build" --no-tests=error --output-on-failure > "$scratch/ctest.log" || {
            tail -60 "$scratch/ctest.log"; exit 1; }
        tail -4 "$scratch/ctest.log"
        "$compiler" -std=c++17 -D__HIP_PLATFORM_AMD__ -DORIGAMI_ENABLE_NN=0 -DORIGAMI_ENABLE_OLC=1 \
            -I"$src/include" -I"$build/include" -I/opt/rocm/include "$here/mock.cpp" \
            -L"$build" -Wl,-rpath,"$build" -lorigami -o "$scratch/mock"
        LD_LIBRARY_PATH="$build:/opt/rocm/lib" python3 -B -m cpu11.gfx1260 "$scratch/mock" "$@" ;;
    *) echo 'Usage: tools/cpu11/replay.sh wgm|gfx1260 --check|--write' >&2; exit 2 ;;
esac
