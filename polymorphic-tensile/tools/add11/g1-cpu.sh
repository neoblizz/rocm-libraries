#!/usr/bin/env bash
# Usage: bash tools/add11/g1-cpu.sh price|pilot|gf [args...] (from polymorphic-tensile/).
set -euo pipefail
case "$1" in price|pilot|gf) module="add11.g1_$1";; *) exit 2;; esac
shift
export HIP_VISIBLE_DEVICES=-1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONPATH="tools:tools/demand:$HOME/pt-data/codex-ga3-10/handoff/pybuild/py"
unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec python3 -B -m "$@"' g1 "$module" "$@"
