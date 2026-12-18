#!/usr/bin/env bash
# Usage: tools/sweep12p/mask.sh python3 -B -m sweep12p.register P01 --write
set -euo pipefail
export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
exec unshare -mc --keep-caps sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec "$@"' mask "$@"
