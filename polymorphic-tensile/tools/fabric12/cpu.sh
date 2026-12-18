#!/usr/bin/env bash
# Usage: tools/fabric12/cpu.sh sign|probe|calibrate|pricing|replay|freeze|test|smoke [args...]
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ -e /dev/dxg && ! /dev/dxg -ef /dev/null ]]; then
    exec unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec "$@"' \
        masked tools/fabric12/cpu.sh "$@"
fi
export HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES='' OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=tools
task=${1:?expected sign, probe, calibrate, pricing, replay, freeze, test or smoke}
shift
case "$task" in
    smoke) unset PYTHONPATH; exec orchestration/bin/ptgate smoke ;;
    test) PYTHONPATH=tools:tools/demand exec python3 -B -m pytest -q -p no:cacheprovider tools/fabric12 "$@" ;;
    pricing|replay|freeze) export PYTHONPATH="tools:tools/demand:$HOME/pt-data/codex-busyrate9/native/py" ;;
    sign|probe|calibrate) ;;
    *) echo "unexpected command: $task" >&2; exit 2 ;;
esac
exec python3 -B -m "fabric12.$task" "$@"
