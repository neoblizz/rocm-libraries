#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: graph_delta_axis.sh [-o CSV] [--cap N]
#
# The numerics half of notes/graph-delta.md: does aiming StaggerU's driver at free0 restore
# bitwise uniformity along free1 (the token axis) WITHOUT switching the stagger off?
#
# The recorded control (bench/gfx1201/results/uso_control.csv, notes/uniform-summation-order.md
# Q3(b)) measured, at llama3-8b-q with 512 tokens, f16 TN, mode off:
#     base : row 0/60 non-uniform, col 60/60 non-uniform
#     su0  : row 0/60,             col 0/60       (the stagger is the whole defect)
# so the library resolves StaggerUMapping=1 there and breaks exactly the axis the RL
# "zero logP difference" goal needs.
#
# Prediction under the axis theorem (graph_delta.py mechanism):
#     map0 : col 0/60 non-uniform  AND  row 60/60 non-uniform
#     map1 : col 60/60             AND  row 0/60      (reproduces base)
# i.e. the uniformity moves to the other axis while the stagger, and therefore the channel
# spread, stays on. If map0 leaves ANY column non-uniform the theorem is false.
#
# Arms are env overrides on the same binary and library; the USO clamp sits after them
# (ContractionSolution.cpp:1698-1710) and the mode is off here, so they decide the launch.
#
# MUST be run through orchestration/gpu-lock.sh.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HARNESS="${HARNESS:-$HOME/pt-data/uso/rowcol_equivalence_harness}"
OUT="${OUT:-$HOME/pt-data/graph-delta}"
CSV="$OUT/graph_delta_axis.csv"
CAP=60

while [ $# -gt 0 ]; do
  case "$1" in
    -o) CSV="$2"; shift 2 ;;
    --cap) CAP="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

# shellcheck source=/dev/null
source "$SCRIPT_DIR/gpu_busy_check.sh"
gpu_busy_check || { echo "GPU busy, refusing to start" >&2; exit 1; }
[ -x "$HARNESS" ] || { echo "harness not built: $HARNESS" >&2; exit 1; }
mkdir -p "$OUT/logs"

# name:free0(N_out):K:free1(tokens).  The two cells the recorded control covers, so the base
# arm is a replication rather than a fresh baseline.
CELLS=(
  "llama3-8b-q-t128:4096:4096:128"
  "llama3-8b-q-t512:4096:4096:512"
  "llama3-8b-q-t2048:4096:4096:2048"
  "llama3-8b-gateup-t512:14336:4096:512"
  "llama3-70b-q-t512:8192:8192:512"
  "sq4096:4096:2048:4096"
)

echo "shape,free0,K,free1,mode,arm,uso_flag,ran,uniform,nonuniform,refused" > "$CSV"

for cell in "${CELLS[@]}"; do
  IFS=: read -r name F0 K F1 <<< "$cell"
  for arm in base map0 map1 su0 uso1; do
    USO=0
    case "$arm" in
      base) ENVV=() ;;
      map0) ENVV=(TENSILE_FIXED_STAGGERU_MAPPING=0) ;;
      map1) ENVV=(TENSILE_FIXED_STAGGERU_MAPPING=1) ;;
      su0)  ENVV=(TENSILE_FIXED_STAGGERU=0) ;;
      uso1) ENVV=(); USO=1 ;;   # the shipped two-sided mode, for the record
    esac
    for mode in row col; do
      tag="${name}_${arm}_${mode}"
      env "${ENVV[@]}" timeout 2400 "$HARNESS" "$F0" "$K" "$F1" --mode "$mode" \
          --dtype f16 --layout TN --uso "$USO" --all --max-solutions "$CAP" \
          > "$OUT/logs/$tag.log" 2> "$OUT/logs/$tag.err" || true
      line=$(grep '^SUMMARY' "$OUT/logs/$tag.log" || true)
      ran=$(sed -n 's/.*ran=\([0-9]*\).*/\1/p' <<<"$line")
      uni=$(sed -n 's/.*[^n]uniform=\([0-9]*\).*/\1/p' <<<"$line")
      non=$(sed -n 's/.*nonuniform=\([0-9]*\).*/\1/p' <<<"$line")
      ref=$(sed -n 's/.*refused=\([0-9]*\).*/\1/p' <<<"$line")
      echo "$name,$F0,$K,$F1,$mode,$arm,$USO,$ran,$uni,$non,$ref" >> "$CSV"
      echo "  $name $arm $mode -> ran=$ran uniform=$uni nonuniform=$non"
    done
  done
done
echo "Done. CSV: $CSV"
