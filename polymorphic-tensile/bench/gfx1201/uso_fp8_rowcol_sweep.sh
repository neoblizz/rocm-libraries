#!/usr/bin/env bash
# Usage: uso_fp8_rowcol_sweep.sh [-o OUT_CSV] [-m MAX_SOLUTIONS] [-M M] [-K K] [-N N]
#                                [-l LAYOUT] [-f narrow|wide]
#
# Row/column equivalence sweep over the gfx1201 fp8/bf8 strata -- the 288 of 550 benchset rows
# that session `uso` (notes/uniform-summation-order.md, "Residual gaps") could not measure.
#
# Covers the four input pairs the shipped logic actually carries
# (data/logic_dtype_map_gfx1201.csv): f8/f8, bf8/bf8 and the two MIXED pairs f8/bf8 (`F8B8*`)
# and bf8/f8 (`B8F8*`). Each is run against three output widths so that the P7 confound --
# a narrow D quantizing non-uniformity away rather than the summation order being uniform --
# can be separated from a real uniformity result.
#
# Each cell runs both clauses (row, col) with the mode off and on, so the
# "exactly one axis breaks" partition and "USO refuses nothing" can both be checked.
#
# Emits one CSV row per cell. Raw harness output goes to $OUTDIR/raw/.
# Every GPU invocation goes through orchestration/gpu-lock.sh.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
LOCK="$REPO_ROOT/polymorphic-tensile/orchestration/gpu-lock.sh"
HARNESS="${HARNESS:-$HOME/pt-data/uso-fp8/rowcol_equivalence_harness}"
OUTDIR="${OUTDIR:-$HOME/pt-data/uso-fp8}"
OUT_CSV="$OUTDIR/uso_fp8_rowcol.csv"
MAXSOL=150
M=4096; K=2048; N=4096; LAYOUT=TN; FILL=narrow
OUT_CSV_SET=0

while [ $# -gt 0 ]; do
  case "$1" in
    -o) OUT_CSV="$2"; OUT_CSV_SET=1; shift 2 ;;
    -m) MAXSOL="$2"; shift 2 ;;
    -M) M="$2"; shift 2 ;;
    -K) K="$2"; shift 2 ;;
    -N) N="$2"; shift 2 ;;
    -l) LAYOUT="$2"; shift 2 ;;
    -f) FILL="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

# A `wide` run and a `narrow` run are different experiments; keep them in different files.
[ "$OUT_CSV_SET" = 1 ] || OUT_CSV="$OUTDIR/uso_fp8_rowcol_${FILL}.csv"

[ -x "$HARNESS" ] || { echo "no harness at $HARNESS (build_rowcol_harness.sh)" >&2; exit 1; }
mkdir -p "$OUTDIR/raw" "$(dirname "$OUT_CSV")"

# (a_type, b_type) input pairs, including the two mixed ones.
PAIRS="f8:f8 bf8:bf8 f8:bf8 bf8:f8"
# Output widths: 4 bytes, 2 bytes, 1 byte. All three ship for every input pair
# (see data/logic_dtype_map_gfx1201.csv).
DTYPES_OUT="f32 bf16 f8"

HDR="M,K,N,layout,a_type,b_type,d_type,mixed,fill,mode,uso,ran,uniform,nonuniform,refused"
# Resumable: an existing CSV with the right header is appended to, and cells already in it are
# skipped. The GPU is shared, so a sweep that is interrupted must not have to start over.
if [ -s "$OUT_CSV" ] && [ "$(head -1 "$OUT_CSV")" = "$HDR" ]; then
  echo "[uso_fp8_rowcol] resuming: $(( $(wc -l < "$OUT_CSV") - 1 )) cells already done" >&2
else
  echo "$HDR" > "$OUT_CSV"
fi

for pair in $PAIRS; do
  A="${pair%%:*}"; B="${pair##*:}"
  MIXED=$([ "$A" = "$B" ] && echo 0 || echo 1)
  for D in $DTYPES_OUT; do
    for MODE in row col; do
      for USO in 0 1; do
        KEY="$M,$K,$N,$LAYOUT,$A,$B,$D,$MIXED,$FILL,$MODE,$USO,"
        if grep -qF "$KEY" "$OUT_CSV"; then continue; fi
        TAG="${A}_${B}_${D}_${MODE}_uso${USO}_${FILL}_${LAYOUT}_${M}x${K}x${N}"
        RAW="$OUTDIR/raw/fp8_rowcol_${TAG}.txt"
        echo "[uso_fp8_rowcol] $TAG" >&2
        "$LOCK" -w 14400 "$HARNESS" "$M" "$K" "$N" \
            --mode "$MODE" --a-type "$A" --b-type "$B" --d-type "$D" \
            --layout "$LAYOUT" --uso "$USO" --fill "$FILL" \
            --all --max-solutions "$MAXSOL" \
            > "$RAW" 2>"$RAW.err" || { echo "  FAILED (see $RAW.err)" >&2; continue; }
        # SUMMARY mode=.. dtype=a/b/d layout=.. uso=.. M=.. K=.. N=.. ran=.. uniform=.. nonuniform=.. refused=..
        line=$(grep -E '^SUMMARY' "$RAW" || true)
        [ -n "$line" ] || { echo "  no SUMMARY in $RAW" >&2; continue; }
        ran=$(sed -E 's/.* ran=([0-9]+).*/\1/'        <<<"$line")
        uni=$(sed -E 's/.* uniform=([0-9]+).*/\1/'    <<<"$line")
        non=$(sed -E 's/.* nonuniform=([0-9]+).*/\1/' <<<"$line")
        ref=$(sed -E 's/.* refused=([0-9]+).*/\1/'    <<<"$line")
        echo "$M,$K,$N,$LAYOUT,$A,$B,$D,$MIXED,$FILL,$MODE,$USO,$ran,$uni,$non,$ref" >> "$OUT_CSV"
      done
    done
  done
done

echo "wrote $OUT_CSV" >&2
