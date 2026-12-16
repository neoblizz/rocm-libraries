#!/usr/bin/env bash
# Usage: uso_gate_coverage.sh [-n SAMPLE] [-o CSV]
#
# Does the USO gate ever refuse anything on gfx1201, across the dtypes and transposes the
# stratified benchset actually contains?
#
# The numeric harness (rowcol_equivalence_harness) only encodes f16/bf16, so the fp8/int8/mixed
# strata of data/benchset_gfx1201.csv are outside it. This script answers the narrower *gate*
# question for those strata using hipblaslt-bench, which handles every dtype: the API contract
# says hipblasLtMatmul() returns HIPBLAS_STATUS_INVALID_VALUE "when no uniform-safe configuration
# exists for the resolved launch" (hipblaslt.h:442). So a case that succeeds with
# --uniform_summation_order off and fails with it on is a refusal; one that succeeds in both is
# not. It says nothing about whether the result is uniform -- only whether the mode was usable.
#
# Must be run under orchestration/gpu-lock.sh.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BENCH_BIN="${BENCH_BIN:-$HOME/pt-build/gfx1201/release/clients/hipblaslt-bench}"
BENCHSET="${BENCHSET:-$SCRIPT_DIR/../../data/benchset_gfx1201.csv}"
CSV="${CSV:-$HOME/pt-data/uso/uso_gate_coverage.csv}"
SAMPLE=120

while [ $# -gt 0 ]; do
  case "$1" in
    -n) SAMPLE="$2"; shift 2 ;;
    -o) CSV="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

# shellcheck source=/dev/null
source "$SCRIPT_DIR/gpu_busy_check.sh"
gpu_busy_check || { echo "GPU busy, refusing to start" >&2; exit 1; }
[ -x "$BENCH_BIN" ] || { echo "hipblaslt-bench not found at $BENCH_BIN" >&2; exit 1; }
[ -f "$BENCHSET" ] || { echo "benchset not found at $BENCHSET" >&2; exit 1; }

mkdir -p "$(dirname "$CSV")"
echo "dtype,transpose,M,N,K,off_ok,on_ok,verdict" > "$CSV"

# Stratified sample: take up to SAMPLE rows spread evenly over the file so every dtype stratum
# is represented rather than just the first few.
mapfile -t ROWS < <(python3 -I -c "
import csv,sys
rows=list(csv.DictReader(open('$BENCHSET')))
n=min($SAMPLE,len(rows))
step=max(1,len(rows)//n)
for r in rows[::step][:n]:
    print('%s|%s|%s|%s|%s' % (r['dtype'],r['transpose'],r['M'],r['N'],r['K']))
")

declare -i refusals=0 pairs=0 skipped=0
for row in "${ROWS[@]}"; do
  IFS='|' read -r dtype trans M N K <<<"$row"
  case "$trans" in
    TN) tA=T; tB=N ;; NN) tA=N; tB=N ;; NT) tA=N; tB=T ;; TT) tA=T; tB=T ;;
    *) continue ;;
  esac
  # --precision takes the benchset's own dtype token (HHS, BBS, F8B8SS, ...).
  run() {
    "$BENCH_BIN" -m "$M" -n "$N" -k "$K" --transA "$tA" --transB "$tB" \
      --precision "$dtype" --compute_type f32_r \
      --uniform_summation_order "$1" --iters 2 --cold_iters 1 >/dev/null 2>&1
  }
  if run off; then off_ok=1; else off_ok=0; fi
  if run on;  then on_ok=1;  else on_ok=0;  fi

  if [ "$off_ok" -eq 0 ]; then
    verdict=unsupported_both   # the dtype/shape itself is not runnable here; tells us nothing
    skipped+=1
  elif [ "$on_ok" -eq 1 ]; then
    verdict=admitted
    pairs+=1
  else
    verdict=REFUSED_BY_USO
    refusals+=1
    pairs+=1
  fi
  echo "$dtype,$trans,$M,$N,$K,$off_ok,$on_ok,$verdict" >> "$CSV"
done

echo
echo "comparable cases (ran with the mode off): $pairs"
echo "refused once the mode was on          : $refusals"
echo "not runnable either way (no signal)   : $skipped"
echo "CSV: $CSV"
