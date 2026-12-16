#!/usr/bin/env bash
# Usage: client.sh [--r2|--strip] (CPU-only cross-compile, after build.sh)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$HOME/pt-build/codex-remap
name=validate_remap
flags=()
if [[ $# == 1 && $1 == --strip ]]; then
    root+=-r2
    name=validate_strip
    flags=(-DREMAP_STRIP -lcrypto)
elif [[ $# == 1 && $1 == --r2 ]]; then
    root+=-r2
elif (( $# )); then
    exit 2
fi
library=$root/release/library
export PATH="$HOME/.local/bin:/usr/local/bin:/opt/rocm/bin:/usr/bin:/bin"
hipcc --offload-arch=gfx1201 -std=c++20 -O3 -DROCM_USE_FLOAT16 \
    -I"$here/../../../projects/hipblaslt/library/include" -I/opt/rocm/include \
    "$here/client.cpp" -o "$root/$name" -L"$library" -lhipblaslt -Wl,-rpath,"$library" "${flags[@]}"
