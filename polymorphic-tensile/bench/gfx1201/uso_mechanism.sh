#!/usr/bin/env bash
# Usage: uso_mechanism.sh [threshold|mapping|both] [--cap N] [--out DIR]
#
# Two experiments that establish WHY row/column equivalence breaks, rather than just that it does.
# Both run with the mode OFF (uso=0), because the point is to characterise the defect USO removes.
#
#   threshold : sweep the token count (hipBLASLt N) for one shape and find where the column clause
#               starts failing. notes/uniform-summation-order.md Q2 measured 0/150 failures at 16
#               tokens and 150/150 at 512; this locates the crossover.
#
#   mapping   : hold one solution fixed and pin the stagger with TENSILE_FIXED_STAGGERU and
#               TENSILE_FIXED_STAGGERU_MAPPING (AMDGPU.hpp:427-441). The USO clamp sits AFTER
#               those overrides (ContractionSolution.cpp:1698-1710), so with the mode off they
#               decide the launch. If StaggerUMapping is what selects the broken axis -- the claim
#               at clients/tests/src/row_uniformity_gtest.cpp:3835 -- then mapping 0 and mapping 1
#               must break DIFFERENT axes on the same solution and the same shape.
#
# Must be run under orchestration/gpu-lock.sh.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HARNESS="${HARNESS:-$HOME/pt-data/uso/rowcol_equivalence_harness}"
OUT="${OUT:-$HOME/pt-data/uso}"
WHAT="${1:-both}"
CAP=60
[ $# -gt 0 ] && shift
while [ $# -gt 0 ]; do
  case "$1" in
    --cap) CAP="$2"; shift 2 ;;
    --out) OUT="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

# shellcheck source=/dev/null
source "$SCRIPT_DIR/gpu_busy_check.sh"
gpu_busy_check || { echo "GPU busy, refusing to start" >&2; exit 1; }
[ -x "$HARNESS" ] || { echo "harness not built: $HARNESS" >&2; exit 1; }
mkdir -p "$OUT/logs"

# M=4096 (out_features), K=4096 -- llama3-8b-q, f16 TN.
M=4096; K=4096

if [ "$WHAT" = threshold ] || [ "$WHAT" = both ]; then
  CSV="$OUT/uso_threshold.csv"
  echo "tokens,mode,ran,uniform,nonuniform,refused" > "$CSV"
  echo "== threshold sweep (M=$M K=$K, f16 TN, uso=0) =="
  for tokens in 8 16 32 64 128 256 512 1024; do
    for mode in row col; do
      tag="thresh_t${tokens}_${mode}"
      timeout 1800 "$HARNESS" "$M" "$K" "$tokens" --mode "$mode" --dtype f16 --layout TN \
        --uso 0 --all --max-solutions "$CAP" \
        > "$OUT/logs/$tag.log" 2> "$OUT/logs/$tag.err" || true
      line=$(grep '^SUMMARY' "$OUT/logs/$tag.log" || true)
      ran=$(sed -n 's/.*ran=\([0-9]*\).*/\1/p' <<<"$line")
      uni=$(sed -n 's/.*[^n]uniform=\([0-9]*\).*/\1/p' <<<"$line")
      non=$(sed -n 's/.*nonuniform=\([0-9]*\).*/\1/p' <<<"$line")
      ref=$(sed -n 's/.*refused=\([0-9]*\).*/\1/p' <<<"$line")
      echo "$tokens,$mode,$ran,$uni,$non,$ref" >> "$CSV"
      echo "  tokens=$tokens $mode -> ran=$ran uniform=$uni nonuniform=$non"
    done
  done
  echo "CSV: $CSV"
fi

if [ "$WHAT" = mapping ] || [ "$WHAT" = both ]; then
  CSV="$OUT/uso_mapping.csv"
  echo "solution,stagger,mapping,mode,groups,first_diff" > "$CSV"
  echo "== mapping causality (one solution, pinned stagger, uso=0) =="
  # Solutions picked from the 4096x2048x4096 sweep: 10555 broke the column clause there.
  for sol in 10555; do
    for su in 0 8 32; do
      for map in 0 1; do
        for mode in row col; do
          tag="map_s${sol}_su${su}_m${map}_${mode}"
          TENSILE_FIXED_STAGGERU="$su" TENSILE_FIXED_STAGGERU_MAPPING="$map" \
            timeout 900 "$HARNESS" "$M" 2048 4096 --mode "$mode" --dtype f16 --layout TN \
            --uso 0 --solution "$sol" \
            > "$OUT/logs/$tag.log" 2> "$OUT/logs/$tag.err" || true
          # ALGO <idx> <groups> of <total> first_diff=<n> ...
          read -r g fd < <(sed -n 's/^ALGO [0-9]* \([0-9]*\) of [0-9]* first_diff=\(-\?[0-9]*\).*/\1 \2/p' \
                             "$OUT/logs/$tag.log" | head -1)
          echo "$sol,$su,$map,$mode,${g:-},${fd:-}" >> "$CSV"
          echo "  sol=$sol SU=$su mapping=$map $mode -> groups=${g:-?} first_diff=${fd:-?}"
        done
      done
    done
  done
  echo "CSV: $CSV"
fi
