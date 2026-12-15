#!/usr/bin/env bash
# Usage: run_baseline.sh [-b BENCH_BIN] [-o OUT_DIR] [-r REPEATS] [-l LAYOUTS] [-m "M1 M2 ..."]
#                        [-i ITERS] [-c COLD_ITERS] [--dry-run]
#
# Representative-shape hipBLASLt baseline for gfx1201, per
# polymorphic-tensile/sessions/baseline-gfx1201 spec task 3. MUST be run through
# polymorphic-tensile/orchestration/gpu-lock.sh (this script does not take the lock itself, so it
# can be invoked standalone for a dry run / cost estimate without touching the GPU).
#
# Shapes/dtype/layout mapping to PyTorch nn.Linear, derived (not assumed) from column-major GEMM
# semantics -- see polymorphic-tensile/notes/baseline-gfx1201.md "Layout mapping" section for the
# derivation. Default layout TN is the one that reproduces F.linear(x, W) bit-for-bit in row-major
# buffers with zero host-side rearrangement: hipblaslt-bench -m N -n M -k K --transA T --transB N,
# A-buffer = weight (row-major [N,K], i.e. PyTorch's native nn.Linear.weight layout),
# B-buffer = activations (row-major [M,K], i.e. [tokens, hidden]).
# NN and NT are included only for layout-sensitivity coverage (-l "TN NN NT"), not because they
# match PyTorch's linear.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/shapes.sh"
source "$SCRIPT_DIR/gpu_busy_check.sh"

BENCH_BIN="${BENCH_BIN:-$HOME/pt-build/gfx1201/release/clients/hipblaslt-bench}"
OUT_DIR="${OUT_DIR:-$HOME/pt-data/baseline-gfx1201}"
REPEATS=3
LAYOUTS="TN"
ITERS=10
COLD_ITERS=3
DTYPES=(f16_r bf16_r)
DRY_RUN=0
M_OVERRIDE=""

while [ $# -gt 0 ]; do
  case "$1" in
    -b) BENCH_BIN="$2"; shift 2 ;;
    -o) OUT_DIR="$2"; shift 2 ;;
    -r) REPEATS="$2"; shift 2 ;;
    -l) LAYOUTS="$2"; shift 2 ;;
    -m) M_OVERRIDE="$2"; shift 2 ;;
    -i) ITERS="$2"; shift 2 ;;
    -c) COLD_ITERS="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

if [ -n "$M_OVERRIDE" ]; then
  read -ra M_SET <<< "$M_OVERRIDE"
fi
read -ra LAYOUT_LIST <<< "$LAYOUTS"

if [ "$DRY_RUN" -eq 0 ] && [ ! -x "$BENCH_BIN" ]; then
  echo "hipblaslt-bench not found/executable at $BENCH_BIN (build first, or pass -b)" >&2
  exit 1
fi
if [ "$DRY_RUN" -eq 0 ] && ! gpu_busy_check; then
  echo "Refusing to start: GPU appears to be in use by another bench/test process. Stop." >&2
  exit 1
fi

mkdir -p "$OUT_DIR"
RAW_LOG="$OUT_DIR/raw_$(date -Is).log"
CSV_OUT="$OUT_DIR/solutions.csv"
META_OUT="$OUT_DIR/run_meta.txt"

n_cases=$(( ${#SHAPES[@]} * ${#M_SET[@]} * ${#DTYPES[@]} * ${#LAYOUT_LIST[@]} * REPEATS ))
echo "Planned cases: $n_cases (shapes=${#SHAPES[@]} M=${#M_SET[@]} dtypes=${#DTYPES[@]} layouts=${#LAYOUT_LIST[@]} repeats=$REPEATS)"

if [ "$DRY_RUN" -eq 1 ]; then
  echo "(dry run, not invoking $BENCH_BIN)"
  exit 0
fi

{
  echo "# baseline-gfx1201 run_baseline.sh"
  echo "date: $(date -Is)"
  echo "host: workstation (see polymorphic-tensile/notes/compute.md; hostname withheld per confidentiality rule)"
  echo "gpu: gfx1201 (RX 9070 XT)"
  echo "rocm_version: $(cat /opt/rocm/.info/version 2>/dev/null || echo unknown)"
  echo "bench_bin: $BENCH_BIN"
  echo "bench_bin_mtime: $(stat -c %y "$BENCH_BIN" 2>/dev/null || echo unknown)"
  echo "commit: $(git -C "$SCRIPT_DIR" rev-parse HEAD 2>/dev/null || echo unknown)"
  echo "iters: $ITERS  cold_iters: $COLD_ITERS  repeats: $REPEATS"
  echo "layouts: ${LAYOUT_LIST[*]}  dtypes: ${DTYPES[*]}"
  echo "clocks: not pinned (no rocm-smi under WSL; see notes caveats)"
} > "$META_OUT"

header_written=0
count=0
for layout in "${LAYOUT_LIST[@]}"; do
  case "$layout" in
    TN) transA=T; transB=N ;;
    NN) transA=N; transB=N ;;
    NT) transA=N; transB=T ;;
    *) echo "unknown layout $layout (want TN/NN/NT)" >&2; exit 2 ;;
  esac
  for shape in "${SHAPES[@]}"; do
    IFS=: read -r name K N <<< "$shape"
    for dtype in "${DTYPES[@]}"; do
      for m in "${M_SET[@]}"; do
        for rep in $(seq 1 "$REPEATS"); do
          count=$((count + 1))
          echo "[$count/$n_cases] $name dtype=$dtype layout=$layout M=$m rep=$rep" >> "$RAW_LOG"
          out=$("$BENCH_BIN" \
            -m "$N" -n "$m" -k "$K" \
            --transA "$transA" --transB "$transB" \
            --precision "$dtype" --compute_type f32_r \
            --iters "$ITERS" --cold_iters "$COLD_ITERS" \
            --print_kernel_info \
            2>>"$RAW_LOG") || { echo "FAILED: $name $dtype $layout M=$m rep=$rep" >> "$RAW_LOG"; continue; }
          echo "$out" >> "$RAW_LOG"
          # bench prints a "[0]:...header..." line then one data line per case. grep -m1 exits 1
          # (no match) when the expected lines aren't there; `|| true` keeps that from tripping
          # `set -e` and killing the whole sweep over one odd case.
          hdr_line=$(echo "$out" | grep -m1 '^\[0\]:' || true)
          data_line=$(echo "$out" | grep -m1 '^    ' || true)
          [ -z "$data_line" ] && continue
          if [ "$header_written" -eq 0 ]; then
            echo "shape,M,K,N,dtype,layout,rep,${hdr_line#\[0\]:}" > "$CSV_OUT"
            header_written=1
          fi
          echo "$name,$m,$K,$N,$dtype,$layout,$rep,${data_line# }" >> "$CSV_OUT"
        done
      done
    done
  done
done

echo "Done. CSV: $CSV_OUT  raw log: $RAW_LOG  meta: $META_OUT"
