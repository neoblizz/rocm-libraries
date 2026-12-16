#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: uso_col_optb_gate.sh [-o CSV] [-R REPEATS] [-a "ARMS"]   (b4c = gsu4c lib: GSU 4, GSUC 1)
#
# Both-axis bitwise gate for option B (notes/uso-column-mode.md section 5) on exactly the solution
# uso_col_optb_ab.sh times: scoped index 729 (full-library 10613) in the single-file libraries of
# uso_col_optb_build.sh. Arms: base (control lib, uso 0), uso1 (control, uso 1), b4/b8/b16 (the
# regenerated GSU=g solution, uso 1). Clauses col and row, R repeats in one process.
# Writes the same CSV schema as uso_col_gate.sh, so `uso_col_report.py gate` reads it.
#
# MUST be run through orchestration/gpu-lock.sh.
set -uo pipefail
HARNESS="${HARNESS:-$HOME/pt-data/uso-column-mode/rowcol_equivalence_harness}"
LIBS="$HOME/pt-build/uso-column-mode/optb"
OUTDIR="$HOME/pt-data/uso-column-mode"; CSV="$OUTDIR/uso_col_optb_gate.csv"; REPEATS=3; SI=729; ARMLIST="base uso1 b4 b8 b16"
while [ $# -gt 0 ]; do
  case "$1" in -o) CSV="$2"; shift 2 ;; -R) REPEATS="$2"; shift 2 ;; -a) ARMLIST="$2"; shift 2 ;; *) echo "unknown arg $1" >&2; exit 2 ;; esac
done
if pgrep -x 'hipblaslt-bench|hipblaslt-test|rowcol_equivale|determinism_har|hipblaslt-seque' >/dev/null; then
  echo "GPU busy (local hipblaslt workload running), refusing to start" >&2; exit 1
fi
LOGS="$OUTDIR/optb_gate_logs"; mkdir -p "$LOGS"
echo "shape,N_out,tokens,K,solution_index,arm,uso,clause,rep,algo,distinct,of,first_diff,hash,col0,kernel" > "$CSV"
for c in "llama3-8b-down:4096:128:14336" "qwen2.5-7b-down:3584:128:18944"; do
  IFS=: read -r name m n k <<< "$c"
  for arm in $ARMLIST; do
    lib=control; uso=1
    case "$arm" in base) uso=0 ;; b4) lib=gsu4 ;; b8) lib=gsu8 ;; b16) lib=gsu16 ;; b4c) lib=gsu4c ;; esac
    for clause in col row; do
      tag="${name}_${arm}_${clause}"
      HIPBLASLT_TENSILE_LIBPATH="$LIBS/$lib/library/gfx1201" timeout 1200 "$HARNESS" "$m" "$k" "$n" \
        --mode "$clause" --dtype f16 --layout TN --uso "$uso" --solution "$SI" --repeat "$REPEATS" \
        > "$LOGS/$tag.log" 2> "$LOGS/$tag.err" || true
      rep=0
      while read -r _ algo distinct _ of fd hash col0 kname; do
        rep=$((rep+1))
        echo "$name,$m,$n,$k,$SI,$arm,$uso,$clause,$rep,$algo,$distinct,$of,${fd#first_diff=},${hash#hash=},${col0#col0=},${kname#name=}" >> "$CSV"
      done < <(grep '^ALGO ' "$LOGS/$tag.log")
      [ "$rep" -eq 0 ] && echo "$name,$m,$n,$k,$SI,$arm,$uso,$clause,0,,,,,,,NO_RUN $(grep -m1 ALGO_REFUSED "$LOGS/$tag.log")" >> "$CSV"
      echo "  $tag -> $(grep '^SUMMARY' "$LOGS/$tag.log" | sed 's/.*ran=/ran=/')"
    done
  done
done
echo "Done. CSV: $CSV"
