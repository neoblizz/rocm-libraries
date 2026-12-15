#!/usr/bin/env bash
# Usage: determinism.sh [-o OUT_DIR] [-m "M1 M2 ..."] [-k K] [-n N] [-r REPEATS]
#
# Determinism / batch-invariance check for baseline-gfx1201 (spec task 4). Compiles
# determinism_harness.cpp against the just-built hipBLASLt (same build tree run_baseline.sh uses),
# then for a fixed (K,N) shape and a set of M values:
#   (a) runs each M REPEATS times and checks the full-output hash is identical across repeats
#       (same GEMM run N times -> bitwise compare outputs)
#   (b) checks the row-0 hash (row 0 of the activations is filled independently of M -- see
#       determinism_harness.cpp) is identical across every M value (batch-invariance / "zero logP
#       difference")
# and records the selected solution index/name/kernel name per M.
#
# MUST be run through polymorphic-tensile/orchestration/gpu-lock.sh. Does not take the lock itself.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/gpu_busy_check.sh"
BUILD_DIR="${BUILD_DIR:-$HOME/pt-build/gfx1201/release}"
ROCM_PATH="${ROCM_PATH:-/opt/rocm}"
OUT_DIR="${OUT_DIR:-$HOME/pt-data/baseline-gfx1201}"
M_SET_STR="1 16 128 512 2048 8192"
K=4096
N=4096
REPEATS=3

while [ $# -gt 0 ]; do
  case "$1" in
    -o) OUT_DIR="$2"; shift 2 ;;
    -m) M_SET_STR="$2"; shift 2 ;;
    -k) K="$2"; shift 2 ;;
    -n) N="$2"; shift 2 ;;
    -r) REPEATS="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
read -ra M_SET <<< "$M_SET_STR"

HIPBLASLT_INCLUDE="$SCRIPT_DIR/../../../projects/hipblaslt/library/include"
HARNESS_SRC="$SCRIPT_DIR/determinism_harness.cpp"
HARNESS_BIN="$OUT_DIR/determinism_harness"
mkdir -p "$OUT_DIR"

if ! gpu_busy_check; then
  echo "Refusing to start: GPU appears to be in use by another bench/test process. Stop." >&2
  exit 1
fi

LIBHIPBLASLT=$(find "$BUILD_DIR" -maxdepth 4 -name 'libhipblaslt.so*' 2>/dev/null | head -1)
if [ -z "$LIBHIPBLASLT" ]; then
  echo "could not find libhipblaslt.so under $BUILD_DIR -- build first" >&2
  exit 1
fi
LIBDIR=$(dirname "$LIBHIPBLASLT")

echo "Compiling determinism_harness against $LIBDIR"
# -DROCM_USE_FLOAT16: hipblaslt's own CMakeLists.txt (target_compile_definitions(hipblaslt ...))
# defines this for every hipBLASLt translation unit; without it hipblasLtHalf is a uint16_t-wrapping
# struct instead of the compiler's native _Float16, and plain float<->half casts don't compile.
"$ROCM_PATH/bin/hipcc" -std=c++17 -O2 -DROCM_USE_FLOAT16 \
  -I"$HIPBLASLT_INCLUDE" -I"$ROCM_PATH/include" \
  "$HARNESS_SRC" -o "$HARNESS_BIN" \
  -L"$LIBDIR" -lhipblaslt -Wl,-rpath,"$LIBDIR" \
  --offload-arch=gfx1201

RAW_LOG="$OUT_DIR/determinism_raw_$(date -Is).log"
REPORT="$OUT_DIR/determinism_report.md"
CSV="$OUT_DIR/determinism_solutions.csv"
echo "shape_K,shape_N,M,repeat,full_hash,row0_hash,solution_index,solution_name,kernel_name" > "$CSV"

declare -A row0_by_m
declare -A full_hashes_by_m
declare -A sol_by_m

for m in "${M_SET[@]}"; do
  echo "=== M=$m K=$K N=$N ===" | tee -a "$RAW_LOG"
  out=$("$HARNESS_BIN" "$m" "$K" "$N" --repeat "$REPEATS" --seed 1 2>>"$RAW_LOG")
  echo "$out" >> "$RAW_LOG"
  # `|| true` on each: under `set -o pipefail`, a grep with no match (exit 1) would otherwise trip
  # `set -e` and kill the whole M-sweep over one malformed/missing harness output line.
  sol_idx=$(echo "$out" | { grep '^SOLUTION_INDEX' || true; } | awk '{print $2}')
  sol_name=$(echo "$out" | { grep '^SOLUTION_NAME' || true; } | cut -d' ' -f2-)
  kern_name=$(echo "$out" | { grep '^KERNEL_NAME' || true; } | cut -d' ' -f2-)
  row0=$(echo "$out" | { grep '^ROW0_HASH' || true; } | awk '{print $2}')
  row0_by_m[$m]="$row0"
  sol_by_m[$m]="$sol_idx|$sol_name|$kern_name"
  all_full=$(echo "$out" | { grep '^FULL_HASH_' || true; } | awk '{print $2}')
  full_hashes_by_m[$m]="$all_full"
  rep_i=0
  while read -r fh; do
    echo "$K,$N,$m,$rep_i,$fh,$row0,$sol_idx,\"$sol_name\",\"$kern_name\"" >> "$CSV"
    rep_i=$((rep_i + 1))
  done <<< "$all_full"
done

{
  echo "# determinism report: K=$K N=$N (TN / PyTorch-linear layout)"
  echo
  echo "## (a) same-GEMM-repeat bitwise identity (per M, $REPEATS repeats)"
  a_pass=1
  for m in "${M_SET[@]}"; do
    uniq_count=$(echo "${full_hashes_by_m[$m]}" | sort -u | wc -l)
    if [ "$uniq_count" -eq 1 ]; then
      echo "- M=$m: PASS (all $REPEATS repeats bitwise identical, hash ${full_hashes_by_m[$m]%%$'\n'*})"
    else
      echo "- M=$m: **FAIL** ($uniq_count distinct hashes across $REPEATS repeats)"
      a_pass=0
    fi
  done
  echo
  echo "## (b) batch-invariance: row 0 identical across M (zero logP difference)"
  ref_m="${M_SET[0]}"
  ref_hash="${row0_by_m[$ref_m]}"
  b_pass=1
  for m in "${M_SET[@]}"; do
    if [ "${row0_by_m[$m]}" = "$ref_hash" ]; then
      echo "- M=$m: PASS (row0 hash matches M=$ref_m: $ref_hash)"
    else
      echo "- M=$m: **FAIL** (row0 hash ${row0_by_m[$m]} != M=$ref_m hash $ref_hash)"
      b_pass=0
    fi
  done
  echo
  echo "## Selected solution per M"
  echo
  echo "| M | solution_index | solution_name | kernel_name |"
  echo "|---|---|---|---|"
  for m in "${M_SET[@]}"; do
    IFS='|' read -r si sn kn <<< "${sol_by_m[$m]}"
    echo "| $m | $si | $sn | $kn |"
  done
  echo
  if [ "$a_pass" -eq 1 ] && [ "$b_pass" -eq 1 ]; then
    echo "**Overall: both checks PASS for this shape.**"
  else
    echo "**Overall: at least one check FAILED for this shape -- see above.**"
  fi
} | tee "$REPORT"

echo
echo "Raw log: $RAW_LOG"
echo "CSV: $CSV"
echo "Report: $REPORT"
