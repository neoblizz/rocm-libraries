#!/usr/bin/env bash
# Usage: tools/attr11/cpu.sh python3 -B -m attr11.plan [--write]
set -euo pipefail
export HIP_VISIBLE_DEVICES=-1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONPATH="tools:$HOME/pt-data/codex-attr11/v1/peer"
exec bash tools/attr11/headroom.sh unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec "$@"' sh "$@"
