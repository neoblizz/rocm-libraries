#!/usr/bin/env bash
# Usage: tools/cover11/cpu.sh python3 -B -m cover11.census [--write] (from polymorphic-tensile/)
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="tools:$HOME/pt-data/codex-busyrate9/native/py"
exec unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec "$@"' cover11 "$@"
