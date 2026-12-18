#!/usr/bin/env bash
# Usage: tools/gfx1201_10/cpu.sh -m gfx1201_10.closure [--write] (from polymorphic-tensile).
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
tl=$root/../projects/hipblaslt/tensilelite
build=$HOME/pt-build/gfx1201/release
export ROCM_PATH=/opt/rocm ROCISA_BACKEND=rocisa HIP_VISIBLE_DEVICES=-1 PYTHONDONTWRITEBYTECODE=1
export PATH=/opt/rocm/bin:/usr/local/bin:/usr/bin:/bin
export PYTHONPATH=$root/tools:$root/tools/demand:$tl:$tl/tensilelite/Tests:$tl/tensilelite/Tests/unit:$build/tensilelite/rocisa
export LD_LIBRARY_PATH=$build/tensilelite/rocisa/rocisa:$build/tensilelite/rocisa/stinkytofu:$build/origami:$build/tensilelite
if [[ -e /dev/dxg ]]; then
    exec unshare -rm bash -ec 'mount --bind /dev/null /dev/dxg; exec python3 -B "$@"' _ "$@"
fi
exec python3 -B "$@"
