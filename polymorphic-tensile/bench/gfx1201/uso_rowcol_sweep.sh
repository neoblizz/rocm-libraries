#!/usr/bin/env bash
# Usage: uso_rowcol_sweep.sh [--grid layout|shape|both] [--cap N] [--out DIR]
#
# Sweeps bench/gfx1201/rowcol_equivalence_harness.cpp over the row and column halves of the USO
# contract, with the mode off and on, and emits one CSV row per (shape, dtype, layout, mode, uso).
#
# Shapes are given in hipBLASLt-native (M,K,N): D = op(A)[M,K] * op(B)[K,N], D is [M,N] col-major.
# For a PyTorch nn.Linear (TN) with `tokens` rows, in_features K and out_features F, that is
# M=F, K=K, N=tokens.
#
# Must be run under orchestration/gpu-lock.sh. Raw per-algo logs go to $OUT/logs/.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HARNESS="${HARNESS:-$HOME/pt-data/uso/rowcol_equivalence_harness}"
OUT="${OUT:-$HOME/pt-data/uso}"
GRID=both
CAP=150

while [ $# -gt 0 ]; do
  case "$1" in
    --grid) GRID="$2"; shift 2 ;;
    --cap)  CAP="$2";  shift 2 ;;
    --out)  OUT="$2";  shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

# shellcheck source=/dev/null
source "$SCRIPT_DIR/gpu_busy_check.sh"
gpu_busy_check || { echo "GPU busy, refusing to start" >&2; exit 1; }

[ -x "$HARNESS" ] || { echo "harness not built: $HARNESS (run build_rowcol_harness.sh)" >&2; exit 1; }
mkdir -p "$OUT/logs"
CSV="$OUT/uso_rowcol_sweep.csv"
echo "grid,shape,M,K,N,dtype,layout,mode,uso,ran,uniform,nonuniform,refused" > "$CSV"

run_cell() {
  local grid="$1" name="$2" m="$3" k="$4" n="$5" dt="$6" lay="$7"
  local mode uso tag line
  for mode in row col; do
    for uso in 0 1; do
      tag="${name}_${dt}_${lay}_${mode}_uso${uso}"
      # stderr goes to its own file: the HIP runtime prints warnings at teardown that would
      # otherwise interleave into the middle of the SUMMARY line and break parsing.
      if ! timeout 1800 "$HARNESS" "$m" "$k" "$n" --mode "$mode" --dtype "$dt" \
            --layout "$lay" --uso "$uso" --all --max-solutions "$CAP" \
            > "$OUT/logs/$tag.log" 2> "$OUT/logs/$tag.err"; then
        echo "$grid,$name,$m,$k,$n,$dt,$lay,$mode,$uso,ERROR,,," >> "$CSV"
        continue
      fi
      line=$(grep '^SUMMARY' "$OUT/logs/$tag.log" || true)
      if [ -z "$line" ]; then
        echo "$grid,$name,$m,$k,$n,$dt,$lay,$mode,$uso,NOSUMMARY,,," >> "$CSV"
        continue
      fi
      # SUMMARY ... ran=N uniform=N nonuniform=N refused=N
      local ran uni non ref
      ran=$(sed -n 's/.*ran=\([0-9]*\).*/\1/p' <<<"$line")
      uni=$(sed -n 's/.*[^n]uniform=\([0-9]*\).*/\1/p' <<<"$line")
      non=$(sed -n 's/.*nonuniform=\([0-9]*\).*/\1/p' <<<"$line")
      ref=$(sed -n 's/.*refused=\([0-9]*\).*/\1/p' <<<"$line")
      echo "$grid,$name,$m,$k,$n,$dt,$lay,$mode,$uso,$ran,$uni,$non,$ref" >> "$CSV"
      echo "  $tag -> ran=$ran uniform=$uni nonuniform=$non refused=$ref"
    done
  done
}

# (a) dtype x layout structure, one representative square-ish shape.
if [ "$GRID" = layout ] || [ "$GRID" = both ]; then
  echo "== layout/dtype grid =="
  for dt in f16 bf16; do
    for lay in TN NN NT TT; do
      run_cell layout sq4096 4096 2048 4096 "$dt" "$lay"
    done
  done
fi

# (b) LLM projection shapes at f16/TN (the PyTorch nn.Linear path), swept over token counts.
# M = out_features, K = in_features, N = tokens.
if [ "$GRID" = shape ] || [ "$GRID" = both ]; then
  echo "== shape grid =="
  # name:M(out):K(in)
  PROJ=(
    "llama3-8b-q:4096:4096"
    "llama3-8b-kv:1024:4096"
    "llama3-8b-gateup:14336:4096"
    "llama3-8b-down:4096:14336"
    "llama3-70b-q:8192:8192"
    "qwen2.5-7b-down:3584:18944"
  )
  for tokens in 16 512 4096; do
    for p in "${PROJ[@]}"; do
      IFS=: read -r pname pm pk <<<"$p"
      run_cell shape "${pname}-t${tokens}" "$pm" "$pk" "$tokens" f16 TN
    done
  done
fi

echo "CSV: $CSV"
