#!/usr/bin/env bash
# Usage: tools/gfx1201_10/issue.sh [--build] [--write]. CPU-only Origami WGM issue estimate.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
if [[ -e /dev/dxg && ! /dev/dxg -ef /dev/null ]]; then
    exec unshare -rm bash -ec 'mount --bind /dev/null /dev/dxg; exec "$@"' _ "$here/issue.sh" "$@"
fi
data=$HOME/pt-data/codex-gfx1201-10
native=$data/native
export HIP_VISIBLE_DEVICES=-1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
if [[ ${1-} == --build ]]; then
    shift
    for file in hardware.hpp gemm.hpp types.hpp; do
        git show "43941be1dd5:shared/origami/include/origami/$file" | cmp - "$native/install/include/origami/$file"
    done
    CXX=/opt/rocm/bin/amdclang++ cmake -S "$here/issue" -B "$data/issue" \
        -DCMAKE_BUILD_TYPE=Release -DPython_EXECUTABLE="$(command -v python3)" \
        -Dnanobind_DIR="$(python3 -m nanobind --cmake_dir)" -DCMAKE_PREFIX_PATH="$native/install;/opt/rocm"
    cmake --build "$data/issue" -j2
fi
export PYTHONPATH="$here/..:$here/../demand:$native/py:$data/issue"
exec python3 -B -m gfx1201_10.issue_predict "$@"
