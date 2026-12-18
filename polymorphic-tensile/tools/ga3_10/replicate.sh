#!/usr/bin/env bash
# Usage: bash tools/ga3_10/replicate.sh --check | --admit PEER | --verify | --write (from polymorphic-tensile/).
set -euo pipefail
scratch=$(mktemp -d)
trap 'rm -r -- "$scratch"' EXIT
git -C .. archive 71433c1df17:polymorphic-tensile/tools eval10/{panel,strata}.py perfwave9 | tar -xC "$scratch"
git -C .. show 02708b6eb3b:polymorphic-tensile/tools/perfwave9/inventory.py > "$scratch/eval10/eq_inventory.py"
touch "$scratch/perfwave9/__init__.py"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1
export PYTHONPATH="$scratch:tools:$HOME/pt-data/codex-busyrate9/native/py"
unshare -rm sh -c 'mount --bind /dev/null /dev/dxg && exec python3 -B -m ga3_10.replicate "$@"' ga3_10 "$@"
