#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: graph_delta_pin_ab.sh -j JOBS.csv [-o CSV] [-r REPEATS]
#   JOBS.csv columns: name,N_out,tokens,K,solution_index,shipped_SUM
#
# The decisive test of the REWIRE in notes/graph-delta.md section 4.2 option A.
#
# graph_delta_ab.sh leaves the solution to the heuristic, so if the heuristic already picks a
# StaggerUMapping=0 solution then "map0 == base" shows only that forcing an already-chosen value
# changes nothing. This script removes that confound: it PINS a solution whose shipped mapping is
# 1 (--algo_method index), so the map0 arm is a real flip of the driver from free1 to free0.
#
# Prediction for a pinned shipped-mapping-1 solution on an LLM projection shape, where
# free0 = N_out spans many macro-tiles and free1 = tokens spans few:
#     base ~= map1   (base IS mapping 1)
#     map0 >= base   (spread rises from min(SU_eff, tiles_free1) to min(SU_eff, tiles_free0))
#     su0  is the cost of the incumbent uso:mandatory edit
# If map0 came out materially WORSE than base, the spread model of section 4.3 would be wrong.
#
# Same ABBA discipline, noise pair and cv rule as graph_delta_ab.sh; output schema is identical
# plus a solution_index column, so graph_delta_report.py reads it unchanged.
#
# MUST be run through orchestration/gpu-lock.sh.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BENCH_BIN="${BENCH_BIN:-$HOME/pt-build/gfx1201/release/clients/hipblaslt-bench}"
CSV="${CSV:-$HOME/pt-data/graph-delta/graph_delta_pin_ab.csv}"
RAW="${RAW:-$HOME/pt-data/graph-delta/graph_delta_pin_ab.raw.log}"
JOBS=""
REPEATS=4
DTYPE="${DTYPE:-f16_r}"
MEASURE_MS=150
MAX_MEASURE_MS=400

while [ $# -gt 0 ]; do
  case "$1" in
    -j) JOBS="$2"; shift 2 ;;
    -o) CSV="$2"; shift 2 ;;
    -r) REPEATS="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
[ -n "$JOBS" ] || { echo "need -j JOBS.csv" >&2; exit 2; }

# shellcheck source=/dev/null
source "$SCRIPT_DIR/gpu_busy_check.sh"
gpu_busy_check || { echo "GPU busy, refusing to start" >&2; exit 1; }
[ -x "$BENCH_BIN" ] || { echo "hipblaslt-bench not found at $BENCH_BIN" >&2; exit 1; }

mkdir -p "$(dirname "$CSV")"
echo "shape,K,N_out,tokens,dtype,rep,slot,arm,mean_us,min_us,cv,status,solution_index,shipped_SUM" > "$CSV"

run_one() {
  local nout="$1" tokens="$2" k="$3" arm="$4" si="$5"
  local -a envv=()
  case "$arm" in
    base) ;;
    su0)  envv=(TENSILE_FIXED_STAGGERU=0) ;;
    map0) envv=(TENSILE_FIXED_STAGGERU_MAPPING=0) ;;
    map1) envv=(TENSILE_FIXED_STAGGERU_MAPPING=1) ;;
  esac
  local out hdr data
  out=$(env "${envv[@]}" "$BENCH_BIN" -m "$nout" -n "$tokens" -k "$k" \
          --transA T --transB N --precision "$DTYPE" --compute_type f32_r \
          --algo_method index --solution_index "$si" \
          --adaptive --adaptive_measure_time "$MEASURE_MS" \
          --adaptive_max_measure_time "$MAX_MEASURE_MS" 2>>"$RAW") || return 1
  echo "$out" >> "$RAW"
  hdr=$(echo "$out" | grep -m1 '^\[0\]:' || true)
  data=$(echo "$out" | grep -m1 '^    ' || true)
  { [ -z "$hdr" ] || [ -z "$data" ]; } && return 1
  python3 -I -c '
import sys
hdr=[h.strip() for h in sys.argv[1].split(":",1)[1].split(",")]
data=[d.strip() for d in sys.argv[2].strip().split(",")]
def pick(*names):
    for n in names:
        if n in hdr and hdr.index(n) < len(data): return data[hdr.index(n)]
    return ""
print(pick("mean_us","us"), pick("min_us"), pick("cv"), pick("status"))
' "$hdr" "$data"
}

SLOTS=(base su0 map0 map1 map1 map0 su0 base nA nB)
ARMS=( base su0 map0 map1 map1 map0 su0 base base base)

tail -n +2 "$JOBS" | while IFS=, read -r name NOUT tokens K SI SUM; do
  [ -n "${name:-}" ] || continue
  for rep in $(seq 1 "$REPEATS"); do
    echo "pin cell $name tokens=$tokens sol=$SI SUM=$SUM rep=$rep" | tee -a "$RAW"
    for i in "${!SLOTS[@]}"; do
      res=$(run_one "$NOUT" "$tokens" "$K" "${ARMS[$i]}" "$SI")
      if [ -z "$res" ]; then
        echo "$name,$K,$NOUT,$tokens,$DTYPE,$rep,${SLOTS[$i]},${ARMS[$i]},,,,,$SI,$SUM" >> "$CSV"
      else
        # shellcheck disable=SC2086
        set -- $res
        echo "$name,$K,$NOUT,$tokens,$DTYPE,$rep,${SLOTS[$i]},${ARMS[$i]},${1:-},${2:-},${3:-},${4:-},$SI,$SUM" >> "$CSV"
      fi
    done
  done
done
echo "Done. CSV: $CSV"
