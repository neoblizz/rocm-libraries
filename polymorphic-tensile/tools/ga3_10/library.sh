#!/usr/bin/env bash
# Usage: bash tools/ga3_10/library.sh --build | --admit | --verify | --write (from polymorphic-tensile/).
set -euo pipefail
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
peer=02708b6eb3b1e343c52d031ffb223ccb998069fe
git -C .. archive "$peer":polymorphic-tensile/tools eval10/equality.sh steer8/build_libs.sh | tar -xC "$scratch"
if [[ ${1-} == --build ]]; then
    unshare -rm sh -c 'mount --bind /dev/null /dev/dxg && exec bash "$@"' ga3_10 \
        "$scratch/eval10/equality.sh" "$HOME/pt-data/codex-ga3-10/eqbias" "$HOME/pt-data/codex-splitcost/build-gfx942" 3
    exit
fi
git -C .. archive 71433c1df17:polymorphic-tensile/tools eval10/{panel,strata}.py perfwave9 | tar -xC "$scratch"
git -C .. show "$peer":polymorphic-tensile/tools/perfwave9/inventory.py > "$scratch/eval10/eq_inventory.py"
touch "$scratch/perfwave9/__init__.py"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1
export PYTHONPATH="$scratch:tools:$HOME/pt-data/codex-busyrate9/native/py"
unshare -rm sh -c 'mount --bind /dev/null /dev/dxg && exec python3 -B -m ga3_10.library "$@"' ga3_10 "$@"
