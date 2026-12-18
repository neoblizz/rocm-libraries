#!/usr/bin/env bash
# Usage: bash tools/add11/cpu.sh adapter|forecast|fp8|l3 [args...] (from polymorphic-tensile/).
set -euo pipefail
case "$1" in adapter|forecast|fp8|l3) module="add11.$1";; *) exit 2;; esac
shift
export HIP_VISIBLE_DEVICES=-1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="tools:$HOME/pt-data/codex-busyrate9/native/py"
unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec python3 -B -m "$@"' add11 "$module" "$@"
