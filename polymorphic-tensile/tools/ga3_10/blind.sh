#!/usr/bin/env bash
# Usage: bash tools/ga3_10/blind.sh roster|forecast [--write] (CPU only, run from polymorphic-tensile/).
set -euo pipefail
case "$1" in roster|forecast) module="ga3_10.$1";; *) exit 2;; esac
shift
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
git -C .. archive 71433c1df17:polymorphic-tensile/tools eval10/{panel,strata}.py perfwave9 |
    tar -xC "$scratch"
touch "$scratch/perfwave9/__init__.py"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1
export PYTHONPATH="$scratch:tools:$HOME/pt-data/codex-busyrate9/native/py"
unshare -rm sh -c 'mount --bind /dev/null /dev/dxg && exec python3 -B -m "$@"' ga3_10 "$module" "$@"
