#!/usr/bin/env bash
# Usage: tools/sk11/cpu.sh census [--write --ledger] | test | MODULE [ARG ...]
set -euo pipefail
export HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="tools:tools/demand:$HOME/pt-data/codex-ga3-10/handoff/pybuild/py"
case "$1" in
    test) module=(unittest discover -s tools/sk11) ;;
    smoke) unset PYTHONPATH; exec unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; exec orchestration/bin/ptgate smoke' ;;
    *) module=("sk11.$1") ;;
esac
shift
exec unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec python3 -B -m "$@"' \
    masked "${module[@]}" "$@"
