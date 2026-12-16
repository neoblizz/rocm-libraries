#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: uso_col_gate.sh -s heur|pin [-o CSV] [-R REPEATS] [-c CELLS.csv]
#
# Bitwise gate for the column-only USO mode (notes/uso-column-mode.md section 3), run on exactly
# the solutions that are timed by uso_col_bench.sh:
#   -s pin  : the twelve graph-delta pinned solutions, each run at BOTH 128 and 512 tokens with
#             --solution IDX (so column-0 hashes can also be compared across token counts);
#   -s heur : the heuristic pick per graph-delta cell (no --solution), kernel name recorded so the
#             report can check it is the same solution hipblaslt-bench timed.
# Arms: uso 0 / 2 / 1 (and map0 = uso 0 + TENSILE_FIXED_STAGGERU_MAPPING=0 on the pin set).
# Clauses: col (the gated one) and row (for the record). Each launch is repeated R times in one
# process (run-to-run check). Writes one CSV row per ALGO line of rowcol_equivalence_harness.
#
# MUST be run through orchestration/gpu-lock.sh.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HARNESS="${HARNESS:-$HOME/pt-data/uso-column-mode/rowcol_equivalence_harness}"
OUTDIR="${OUTDIR:-$HOME/pt-data/uso-column-mode}"
SET=pin; CSV=""; REPEATS=3; CELLS=""
while [ $# -gt 0 ]; do
  case "$1" in
    -s) SET="$2"; shift 2 ;;
    -o) CSV="$2"; shift 2 ;;
    -R) REPEATS="$2"; shift 2 ;;
    -c) CELLS="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
[ -n "$CSV" ] || CSV="$OUTDIR/uso_col_gate_${SET}.csv"
LOGS="$OUTDIR/gate_logs"; mkdir -p "$LOGS"

# Local GPU workload check by exact process name (pgrep -x), not by command line: the shared
# gpu_busy_check.sh matches any command line that mentions hipblaslt-bench, including ssh
# commands other sessions send to remote hosts. Mutual exclusion is the gpu-lock flock.
if pgrep -x 'hipblaslt-bench|hipblaslt-test|rowcol_equivale|determinism_har|hipblaslt-seque' >/dev/null; then
  echo "GPU busy (local hipblaslt workload running), refusing to start" >&2; exit 1
fi
[ -x "$HARNESS" ] || { echo "harness not built: $HARNESS" >&2; exit 1; }

declare -a LIST=()
if [ -n "$CELLS" ]; then
  while IFS=, read -r n no t k si _; do [ "$n" = name ] && continue; LIST+=("$n,$no,$t,$k,$si"); done < "$CELLS"
elif [ "$SET" = pin ]; then
  while IFS=, read -r n no t k si _; do
    [ "$n" = name ] && continue
    for tt in 128 512; do LIST+=("$n,$no,$tt,$k,$si"); done
  done < "$SCRIPT_DIR/results/graph_delta_pins_gfx1201.csv"
else
  for s in llama3-8b-q:4096:4096 llama3-8b-kv:4096:1024 llama3-8b-gateup:4096:14336 \
           llama3-8b-down:14336:4096 llama3-70b-q:8192:8192 llama3-70b-gateup:8192:28672 \
           qwen2.5-7b-gateup:3584:18944 qwen2.5-7b-down:18944:3584; do
    IFS=: read -r n k no <<< "$s"
    for t in 128 512; do LIST+=("$n,$no,$t,$k,-1"); done
  done
fi
ARMS=(base col uso1); [ "$SET" = pin ] && ARMS=(base col map0 uso1)

echo "shape,N_out,tokens,K,solution_index,arm,uso,clause,rep,algo,distinct,of,first_diff,hash,col0,kernel" > "$CSV"
for cell in "${LIST[@]}"; do
  IFS=, read -r name nout tokens k si <<< "$cell"
  for arm in "${ARMS[@]}"; do
    uso=0; envv=()
    case "$arm" in col) uso=2 ;; uso1) uso=1 ;; map0) envv=(TENSILE_FIXED_STAGGERU_MAPPING=0) ;; esac
    sel=(); [ "$si" != "-1" ] && sel=(--solution "$si")
    for clause in col row; do
      tag="${name}_t${tokens}_s${si}_${arm}_${clause}"
      env "${envv[@]}" timeout 1200 "$HARNESS" "$nout" "$k" "$tokens" --mode "$clause" \
          --dtype f16 --layout TN --uso "$uso" "${sel[@]}" --repeat "$REPEATS" \
          > "$LOGS/$tag.log" 2> "$LOGS/$tag.err" || true
      rep=0
      while read -r _ algo distinct _ of fd hash col0 kname; do
        rep=$((rep+1))
        echo "$name,$nout,$tokens,$k,$si,$arm,$uso,$clause,$rep,$algo,$distinct,$of,${fd#first_diff=},${hash#hash=},${col0#col0=},${kname#name=}" >> "$CSV"
      done < <(grep '^ALGO ' "$LOGS/$tag.log")
      refused=$(grep -c '^ALGO_REFUSED' "$LOGS/$tag.log" || true)
      [ "$rep" -eq 0 ] && echo "$name,$nout,$tokens,$k,$si,$arm,$uso,$clause,0,,,,,,,NO_RUN refused=$refused" >> "$CSV"
      echo "  $tag -> $(grep '^SUMMARY' "$LOGS/$tag.log" | sed 's/.*ran=/ran=/')"
    done
  done
done
echo "Done. CSV: $CSV"
