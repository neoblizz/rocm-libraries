#!/usr/bin/env bash
# Usage: tools/gfx1201_9/diagnose.sh [--write] after the pinned native build.
set -euo pipefail
data=$HOME/pt-data/codex-gfx1201-9
source_dir=shared/origami/src/origami
native=$data/native
export HIP_VISIBLE_DEVICES=-1
for name in gemm_extensions.cpp gemm_traffic.hpp; do
    git show "17645748406:$source_dir/$name" | cmp - "$native/$source_dir/$name"
done
CXX=/opt/rocm/bin/amdclang++ cmake -S tools/graph_origami/observer -B "$data/observer" \
    -DCMAKE_BUILD_TYPE=Release -DPython_EXECUTABLE="$(command -v python3)" \
    -Dnanobind_DIR="$(python3 -m nanobind --cmake_dir)" -DCMAKE_PREFIX_PATH="$native/install;/opt/rocm" \
    -DORIGAMI_SRC="$native/$source_dir" > "$data/observer-config.log" 2>&1
cmake --build "$data/observer" -j2
PYTHONPATH="tools:tools/demand:$native/py:$data/observer" python3 -B -m gfx1201_9.diagnose "$@"
