#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: uso_r2_rule_sweep.sh [-p "a:b ..."] [-e "extents"] [-d "dtypes"] [-r RAWDIR]
#
# Session uso-fp8-r2, Task 3: re-validate the policy rule
#     enable USO  <=>  axis_extent > MT_min_along_axis   (over the admissible set)
# on the fp8/bf8 strata, on BOTH axes, bitwise, around tile boundaries.
#
#   column clause: M=4096 K=4096, N = extent,  --mode col (every column of op(B) identical)
#   row clause   : N=4096 K=4096, M = extent,  --mode row (every row of op(A) identical)
#
# Every admissible algo is run (no cap; --all), USO descriptor off and on, wide fill, TN.
# D=f32 is the unmasked measurement; D=bf16 (USO off only) is run separately so outputs that a
# narrower D masks are counted apart from real uniformity (reviewer correction).
# One harness invocation per gpu-lock acquisition (orchestration/gpu-lock.sh), never a held lock.
# Analyse with tools/uso_r2_rule_check.py.
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCK="$SCRIPT_DIR/../../orchestration/gpu-lock.sh"
HARNESS="${HARNESS:-$HOME/pt-data/uso-fp8/rowcol_harness_v2}"
RAWDIR="$HOME/pt-data/uso-fp8-r2/raw"
PAIRS="f8:f8 bf8:bf8 f8:bf8 bf8:f8"
EXTENTS="16 17 32 33"
MASK_EXTENTS="17 33"
while [ $# -gt 0 ]; do
  case "$1" in
    -p) PAIRS="$2"; shift 2 ;;
    -e) EXTENTS="$2"; shift 2 ;;
    -r) RAWDIR="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
mkdir -p "$RAWDIR"
run() { # axis E a b d uso
  local axis=$1 E=$2 a=$3 b=$4 d=$5 uso=$6 M N
  if [ "$axis" = col ]; then M=4096; N=$E; else M=$E; N=4096; fi
  local out="$RAWDIR/rule_${axis}_${a}_${b}_${d}_E${E}_uso${uso}.txt"
  [ -s "$out" ] && grep -q '^SUMMARY' "$out" && return 0
  "$LOCK" -w 3600 "$HARNESS" "$M" 4096 "$N" --mode "$axis" --a-type "$a" --b-type "$b" \
      --d-type "$d" --layout TN --uso "$uso" --all --fill wide > "$out" 2> "$out.err"
  echo "$(basename "$out"): $(grep '^SUMMARY' "$out" | sed 's/.*ran=/ran=/')"
}
for p in $PAIRS; do
  IFS=: read -r a b <<< "$p"
  for axis in col row; do
    for E in $EXTENTS; do for uso in 0 1; do run $axis $E $a $b f32 $uso; done; done
    for E in $MASK_EXTENTS; do run $axis $E $a $b bf16 0; done
  done
done
