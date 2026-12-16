#!/usr/bin/env bash
# Usage: uso_fp8_threshold_sweep.sh [-o OUT_DIR] [-M M] [-K K] [-l LAYOUT] [-f narrow|wide]
#                                   [-n "N1 N2 ..."] [-t "a:b:d ..."] [-m MAX_SOLUTIONS]
#
# Task 3 precondition: is the per-GEMM policy's token threshold actually safe?
#
# notes/uniform-summation-order.md Q3 validated the predictor
#     column clause breaks  <=>  stagger issued AND mapping 1 AND ceil(N / MT_N) >= 2
# at 180/180 -- but only over the FIRST 60 admissible algos at one shape, and in that subset
# MT_N was only ever 64 or 128. The policy it justified ("enable USO at tokens >= 128 for TN")
# follows from MT_N >= 64. The admissible set actually contains MT_N as small as 16
# (measured: MT_N in {16,32,64,80,96,128,192,256,512} for fp8 TN), and ceil(64/16) = 4 >= 2,
# so a small-tile solution should break the column clause well below 128 tokens.
#
# This sweep therefore runs the COLUMN clause with NO algo cap across a range of token counts,
# and records every solution's macro-tile, so the predictor can be scored per solution rather
# than per cell. Column mode only: it hashes contiguous memory and is ~100x cheaper than the
# strided row mode, and TN breaks the column clause.
#
# Raw per-solution output -> $OUT_DIR/raw/, one file per (types, fill, N).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
LOCK="$REPO_ROOT/polymorphic-tensile/orchestration/gpu-lock.sh"
HARNESS="${HARNESS:-$HOME/pt-data/uso-fp8/rowcol_harness_v2}"
OUT_DIR="${OUT_DIR:-$HOME/pt-data/uso-fp8}"
M=4096; K=4096; LAYOUT=TN; FILL=wide; MAXSOL=0
N_SET="16 32 64 128 256 512"
TYPE_SETS="f16:f16:f16 f8:f8:f32 bf8:bf8:f32 f8:bf8:f32"

while [ $# -gt 0 ]; do
  case "$1" in
    -o) OUT_DIR="$2"; shift 2 ;;
    -M) M="$2"; shift 2 ;;
    -K) K="$2"; shift 2 ;;
    -l) LAYOUT="$2"; shift 2 ;;
    -f) FILL="$2"; shift 2 ;;
    -n) N_SET="$2"; shift 2 ;;
    -t) TYPE_SETS="$2"; shift 2 ;;
    -m) MAXSOL="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

[ -x "$HARNESS" ] || { echo "no harness at $HARNESS" >&2; exit 1; }
mkdir -p "$OUT_DIR/raw"
OUT_CSV="$OUT_DIR/uso_fp8_threshold_${FILL}.csv"

HDR="M,K,N,layout,a_type,b_type,d_type,fill,uso,ran,uniform,nonuniform,refused"
if [ -s "$OUT_CSV" ] && [ "$(head -1 "$OUT_CSV")" = "$HDR" ]; then
  echo "[threshold] resuming: $(( $(wc -l < "$OUT_CSV") - 1 )) cells done" >&2
else
  echo "$HDR" > "$OUT_CSV"
fi

for tset in $TYPE_SETS; do
  IFS=: read -r A B D <<< "$tset"
  for N in $N_SET; do
    for USO in 0 1; do
      KEY="$M,$K,$N,$LAYOUT,$A,$B,$D,$FILL,$USO,"
      grep -qF "$KEY" "$OUT_CSV" && continue
      TAG="${A}_${B}_${D}_${FILL}_N${N}_uso${USO}_${LAYOUT}_${M}x${K}"
      RAW="$OUT_DIR/raw/thr_${TAG}.txt"
      echo "[threshold] $TAG" >&2
      "$LOCK" -w 14400 "$HARNESS" "$M" "$K" "$N" \
          --mode col --a-type "$A" --b-type "$B" --d-type "$D" \
          --layout "$LAYOUT" --uso "$USO" --fill "$FILL" \
          --all --max-solutions "$MAXSOL" \
          > "$RAW" 2>"$RAW.err" || { echo "  FAILED" >&2; continue; }
      line=$(grep -E '^SUMMARY' "$RAW" || true)
      [ -n "$line" ] || { echo "  no SUMMARY" >&2; continue; }
      ran=$(sed -E 's/.* ran=([0-9]+).*/\1/'        <<<"$line")
      uni=$(sed -E 's/.* uniform=([0-9]+).*/\1/'    <<<"$line")
      non=$(sed -E 's/.* nonuniform=([0-9]+).*/\1/' <<<"$line")
      ref=$(sed -E 's/.* refused=([0-9]+).*/\1/'    <<<"$line")
      echo "$M,$K,$N,$LAYOUT,$A,$B,$D,$FILL,$USO,$ran,$uni,$non,$ref" >> "$OUT_CSV"
    done
  done
done
echo "wrote $OUT_CSV" >&2
