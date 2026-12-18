#!/usr/bin/env bash
# Usage: bash tools/gfx950_11/cpu.sh price [--write --ledger] | test (from polymorphic-tensile)
set -euo pipefail
case "$1" in
    price) module=(gfx950_11.price) ;;
    test) module=(unittest discover -s tools/gfx950_11) ;;
    *) exit 2 ;;
esac
shift
export HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES='' OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="tools:tools/demand:$HOME/pt-data/codex-ga3-10/handoff/pybuild/py"
unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec python3 -B -m "$@"' \
    masked "${module[@]}" "$@"
