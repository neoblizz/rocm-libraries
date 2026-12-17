#!/usr/bin/env bash
# Usage: tools/graph_origami/build.sh [empty-output-directory [full-source-commit]]  (CPU only)
set -euo pipefail
root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
rev=${2:-e10dc9621408af189cd337e3bd4980067c103ba5}
[[ $rev =~ ^[0-9a-f]{40}$ && $(git -C "$root" rev-parse "$rev^{commit}") == "$rev" ]]
dest=${1:-"$HOME/pt-data/codex-origami/stock"}
mkdir -p "$dest"
dest=$(realpath "$dest")
if [[ -n $(ls -A "$dest") ]]; then
    echo 'Use a fresh output directory; not reusing an unrelated CMake cache.' >&2
    exit 2
fi
rocm=${ROCM_PATH:-/opt/rocm}
export CC="$rocm/bin/amdclang" CXX="$rocm/bin/amdclang++"
git -C "$root" archive "$rev" shared/origami bindings/python/rocm-origami | tar -xC "$dest"
flags=(-DCMAKE_BUILD_TYPE=Release -DGPU_TARGETS=gfx1201 -DBUILD_TESTING=OFF)
cmake -S "$dest/shared/origami" -B "$dest/build" "${flags[@]}" \
    -DCMAKE_PREFIX_PATH="$rocm" -DCMAKE_INSTALL_PREFIX="$dest/install" \
    -DORIGAMI_BUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
    -DORIGAMI_ENABLE_FETCH=OFF -DORIGAMI_ENABLE_NN=OFF -DORIGAMI_ENABLE_OLC=OFF
cmake --build "$dest/build" --target install -j2
cmake -S "$dest/bindings/python/rocm-origami" -B "$dest/py" "${flags[@]}" \
    -DPython_EXECUTABLE="$(command -v python3)" -DCMAKE_PREFIX_PATH="$dest/install;$rocm"
cmake --build "$dest/py" -j2
git -C "$root" rev-parse "$rev:shared/origami" "$rev:bindings/python/rocm-origami" > "$dest/trees"
(cd "$dest/py" && sha256sum origami/*.py origami/_pyorigami*.so > ../artifacts.sha256)
echo "Use PYTHONPATH=$dest/py"
