#!/usr/bin/env bash
# Usage: tools/model12/cpu.sh pricing|replay|ga4|ga2|handoff|test|smoke [args...]
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ -e /dev/dxg && ! /dev/dxg -ef /dev/null ]]; then
    exec unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec "$@"' \
        masked tools/model12/cpu.sh "$@"
fi
export HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
data=$HOME/pt-data
export PYTHONPATH="tools:tools/demand:$data/codex-busyrate9/native/py"
module=$1
shift
case "$module" in
    smoke) unset PYTHONPATH; exec orchestration/bin/ptgate smoke ;;
    test) exec python3 -B -m pytest -q -p no:cacheprovider tools/model12 "$@" ;;
    ga4|handoff|product_replay) export PYTHONPATH="tools:tools/demand:$data/codex-ga3-10/handoff/pybuild/py" ;;
    w_replay) export PYTHONPATH="tools:tools/demand:$data/codex-gfx1201-10/native/py:$data/codex-gfx1201-10/issue" ;;
    pricing|replay|ga2) ;;
    *) echo 'expected pricing|replay|ga4|ga2|handoff|test|smoke' >&2; exit 2 ;;
esac
exec python3 -B -m "model12.$module" "$@"
