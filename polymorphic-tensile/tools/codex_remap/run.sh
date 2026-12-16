#!/usr/bin/env bash
# Usage: run.sh verify|bench|confirm [q128|down128|gate128|gate512 ...] (locks per problem)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
pt=$(cd "$here/../.." && pwd)
action=${1:?expected verify, bench or confirm}
shift
[[ $action == verify || $action == bench || $action == confirm ]]
if [[ $action == confirm ]] && (($# == 0)); then set -- q128 gate128; fi
if (($# == 0)); then set -- q128 down128 gate128 gate512; fi
export PYTHONDONTWRITEBYTECODE=1
"$here/panels.py" check > "$HOME/pt-data/codex-remap/compare.log"
for case_name in "$@"; do
    "$pt/orchestration/gpu-lock.sh" -w 240 bash -eu -c '
        source "$1/bench/gfx1201/gpu_busy_check.sh"
        if ! utilization=$(rocm-smi --showuse 2>&1) || [[ $utilization == *ERROR* ]]; then
            [[ -c /dev/dxg && ! -e /dev/kfd ]] || exit 1
            echo "WSL: rocm-smi unavailable, checking processes."
        else
            echo "$utilization"
            if grep -Eiq "GPU use.*: *[1-9]" <<<"$utilization"; then exit 1; fi
        fi
        gpu_busy_check || exit 1
        if fuser /dev/dxg >/dev/null 2>&1; then echo "GPU device in use"; exit 1; fi
        export PANEL_UNDER_LOCK=1
        exec timeout 180 python3 "$2/experiment.py" "$3" "$4"
    ' _ "$pt" "$here" "$action" "$case_name"
done
