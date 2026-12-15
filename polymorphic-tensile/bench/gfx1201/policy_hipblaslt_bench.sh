#!/usr/bin/env bash
# Usage: policy_hipblaslt_bench.sh -t POLICY_TABLE.csv [-o OUT.csv] [-m "M list"] [--dry-run]
#
# Applies the batch-invariant selection policy through the SHIPPED client, hipblaslt-bench, rather
# than through this session's harness — the spec's "make hipblaslt-bench able to apply it
# (solution index per M)" item. No client patch is needed: hipblaslt-bench already has both flags
# the policy requires.
#
#   --uniform_summation_order on   handle-level uniform summation order (clamps StaggerU to 0)
#   --algo_method index --solution_index <N>   pin the solution the policy chose for this (N,K,M)
#   --uniform_check column         (optional) hipblaslt-bench's own within-run uniformity check.
#                                  COLUMN, not row: in the TN/PyTorch-linear mapping a token's
#                                  output vector is a COLUMN of D, as the client's own help text
#                                  says ("a row-major PyTorch X@W reaches hipBLASLt as W^T X^T, so
#                                  equal rows of X are equal columns of op(B) and its output rows
#                                  are columns of D").
#
# POLICY_TABLE.csv is bench/gfx1201/policy_table.sh's output; this reads the "policy" arm rows and
# uses their solution_index per (shape, M).
#
# Note on scope: hipblaslt-bench checks uniformity WITHIN one run. It cannot check batch
# invariance, which is a comparison ACROSS runs with different M — that is what
# invariance_harness's row hashes are for. This script is about applying the policy through the
# shipped tool and getting the shipped tool's timing, not about re-verifying invariance.
#
# MUST be run through orchestration/gpu-lock.sh (unless --dry-run).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/gpu_busy_check.sh"
source "$SCRIPT_DIR/shapes.sh"

BUILD_DIR="${BUILD_DIR:-$HOME/pt-build/gfx1201/release}"
BENCH="${BENCH:-$BUILD_DIR/clients/hipblaslt-bench}"
TABLE=""; OUT=""; DRY=0
M_LIST="1 16 128 512 2048 8192"

while [ $# -gt 0 ]; do
  case "$1" in
    -t) TABLE="$2"; shift 2 ;;
    -o) OUT="$2"; shift 2 ;;
    -m) M_LIST="$2"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
[ -n "$TABLE" ] || { echo "need -t POLICY_TABLE.csv" >&2; exit 2; }
[ -f "$TABLE" ] || { echo "no such table: $TABLE" >&2; exit 2; }
[ "$DRY" -eq 1 ] || [ -x "$BENCH" ] || { echo "hipblaslt-bench not found at $BENCH" >&2; exit 1; }
[ "$DRY" -eq 1 ] || gpu_busy_check || { echo "GPU busy; refusing to start" >&2; exit 1; }

[ -n "$OUT" ] && { mkdir -p "$(dirname "$OUT")"; [ -f "$OUT" ] || \
  echo "shape,k,n,m,arm,solution_index,gflops,us" > "$OUT"; }

# hipblaslt-bench speaks the GEMM's own dimensions. In the TN/PyTorch-linear mapping
# (notes/baseline-gfx1201.md): -m is the output-feature count N, -n is the token count, -k is K,
# with --transA T --transB N. Passing the model's N as the bench's -m is deliberate, not a typo.
run() { # label shape k n m solution_index <extra flags>
  local label=$1 shape=$2 k=$3 n=$4 m=$5 idx=$6; shift 6
  local cmd=("$BENCH" --precision f16_r --transA T --transB N
             -m "$n" -n "$m" -k "$k" --iters 10 --cold_iters 3 "$@")
  if [ "$idx" != "-" ]; then
    cmd+=(--algo_method index --solution_index "$idx")
  fi
  if [ "$DRY" -eq 1 ]; then printf '%s\n' "${cmd[*]}"; return; fi
  local line
  line=$("${cmd[@]}" 2>/dev/null | grep -E '^[NT],[NT],' | head -1) || true
  # The bench CSV's last columns are hipblaslt-Gflops,hipblaslt-GB/s,us (see the header it prints).
  local g u
  g=$(printf '%s\n' "$line" | awk -F, '{print $(NF-2)}')
  u=$(printf '%s\n' "$line" | awk -F, '{print $NF}')
  echo "  $shape M=$m $label idx=$idx gflops=${g:-?} us=${u:-?}" >&2
  [ -n "$OUT" ] && echo "$shape,$k,$n,$m,$label,$idx,${g:-},${u:-}" >> "$OUT"
}

for entry in "${SHAPES[@]}"; do
  IFS=: read -r name k n <<< "$entry"
  for m in $M_LIST; do
    idx=$(awk -F, -v s="$name" -v mm="$m" \
          'NR>1 && $1==s && $4==mm && $5=="policy" && $8!="" {print $8; exit}' "$TABLE")
    [ -z "$idx" ] && { echo "  no policy pick for $name M=$m; skipping" >&2; continue; }
    run default "$name" "$k" "$n" "$m" -
    run policy  "$name" "$k" "$n" "$m" "$idx" --uniform_summation_order on
  done
done
echo "done${OUT:+; results in $OUT}" >&2
