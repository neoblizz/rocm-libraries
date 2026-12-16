#!/usr/bin/env bash
# Usage: build.sh native|baseline|square|handoff|coverage|client (CPU; separate build area).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
export COL_DATA_ROOT=$HOME/pt-data/codex-col-transpose
export COL_BUILD_ROOT=$COL_DATA_ROOT/build
export COL_PANEL=square PYTHONDONTWRITEBYTECODE=1
export PATH="$HOME/.local/bin:/usr/local/bin:/opt/rocm/bin:/usr/bin:/bin" ROCM_PATH=/opt/rocm
driver=$here/../col_ring/build.sh
case ${1:-} in
    native|handoff|coverage) "$driver" "$1" ;;
    baseline|square)
        "$driver" "$1"
        python3 "$here/images.py" "$1"
        ;;
    client)
        project=$(cd "$here/../../../projects/hipblaslt" && pwd)
        sed '/^struct Dispatch$/,$d' "$here/../col_ring/client.cpp" > "$COL_BUILD_ROOT/probe_support.hpp"
        hipcc --offload-arch=gfx1201 -std=c++20 -O3 -DROCM_USE_FLOAT16 -I"$project/library/include" \
            -I/opt/rocm/include -I"$COL_BUILD_ROOT" "$here/client.cpp" -o "$COL_BUILD_ROOT/client" \
            -L"$COL_BUILD_ROOT/release/library" -lhipblaslt -lcrypto
        ;;
    *) echo 'usage: build.sh native|baseline|square|handoff|coverage|client' >&2; exit 2 ;;
esac
