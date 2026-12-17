#!/usr/bin/env bash
# Usage: tools/graph_origami/observer/build.sh <pinned extension build directory> <observer output directory>
set -euo pipefail
ext=$(realpath "${1:?first use tools/graph_origami/build.sh to build the extension}")
out=${2:?supply a separate observer directory}
rev=371a329f7b60774e6f71a7dd1459b8ef8b9a6f05
src=shared/origami/src/origami
for file in gemm_extensions.cpp gemm_traffic.hpp; do
    git show "$rev:$src/$file" | cmp - "$ext/$src/$file"
done
test "$(head -1 "$ext/trees")" = "$(git rev-parse "$rev:shared/origami")"
rocm=${ROCM_PATH:-/opt/rocm}
CXX="$rocm/bin/amdclang++" cmake -S "$(dirname "$0")" -B "$out" -DCMAKE_BUILD_TYPE=Release \
    -DPython_EXECUTABLE="$(command -v python3)" -Dnanobind_DIR="$(python3 -m nanobind --cmake_dir)" \
    -DCMAKE_PREFIX_PATH="$ext/install;$rocm" -DORIGAMI_SRC="$ext/$src"
cmake --build "$out" -j2
