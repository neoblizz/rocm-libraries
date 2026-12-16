#!/usr/bin/env bash
# Usage: locked.sh DRIVER.py ARGS... (one short local GPU batch)
set -euo pipefail
pt=$(cd "$(dirname "$0")/../.." && pwd)
exec "$pt/orchestration/gpu-lock.sh" -w 240 bash -eu -c '
    source "$1/bench/gfx1201/gpu_busy_check.sh"
    shift
    if ! utilization=$(rocm-smi --showuse 2>&1) || [[ $utilization == *ERROR* ]]; then
        [[ -c /dev/dxg && ! -e /dev/kfd ]] || exit 1
        echo "WSL: rocm-smi unavailable, checking processes."
    else
        echo "$utilization"
        if grep -Eiq "GPU use.*: *[1-9]" <<<"$utilization"; then exit 1; fi
    fi
    gpu_busy_check >/dev/null 2>&1 || { echo "GPU workload in use"; exit 1; }
    command -v fuser >/dev/null
    if fuser /dev/dxg >/dev/null 2>&1; then echo "GPU device in use"; exit 1; fi
    export PANEL_UNDER_LOCK=1
    exec timeout 180 python3 -B "$@"
' _ "$pt" "$@"
