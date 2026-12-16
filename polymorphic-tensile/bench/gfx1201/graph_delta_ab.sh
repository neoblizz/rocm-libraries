#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: graph_delta_ab.sh [-o CSV] [-r REPEATS] [-m "token counts"] [-b MAX_CELLS] [-d DTYPE]
#
# Validates the two predictions of notes/graph-delta.md on the LLM projection shapes, by running
# FOUR arms of the SAME solution on the SAME binary and library. Nothing but packed runtime
# arguments differ between arms (StaggerU and StaggerUMapping are internal args --
# SolutionStructs/Naming.py:81-91), so no rebuild and no solution change is involved.
#
#   base  : no override                             -- the shipped stagger, the parity target
#   su0   : TENSILE_FIXED_STAGGERU=0                -- USO-mandatory; numerically identical to
#                                                      turning the mode on (notes/uniform-
#                                                      summation-order.md Q3(b) control, [M])
#   map0  : TENSILE_FIXED_STAGGERU_MAPPING=0        -- option A with the driver on free0
#   map1  : TENSILE_FIXED_STAGGERU_MAPPING=1        -- option A with the driver on free1
#
# The predictions being tested (graph_delta.py options, --critical-axis col):
#   P1  map0 ~= base within the noise floor.  On these shapes free0 = N_out spans many macro
#       tiles, so spread = min(SU_eff, tiles_free0) is unchanged by aiming the driver at free0.
#   P2  map1 ~= su0, i.e. map1 LOSES the stagger's value.  free1 = tokens spans 1-4 macro tiles
#       here, so the spread collapses to that tile count and most of the channel diversity is
#       gone.
#   P3  su0 costs what phase 2 measured: ~+14% at 128 tokens, ~+8.5% at 512.
#
# P2 is the falsifiable half: if map1 were as fast as base, the spread model would be wrong and
# the mechanism would be something other than per-macro-tile K-start diversity.
#
# ABBA within each cell (base,su0,map0,map1,map1,map0,su0,base) so a monotonic drift in clocks or
# host load biases every arm equally; this WSL box cannot pin clocks (PROFILING.md,
# notes/baseline-gfx1201.md). Each cell also runs an extra base pair, which is the noise floor
# measured through the same machinery rather than assumed.
#
# Resumable on (shape, tokens, rep): already-complete cells in CSV are skipped. -b caps how many
# new cells one invocation runs, so each GPU lock hold stays short.
#
# MUST be run through orchestration/gpu-lock.sh.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BENCH_BIN="${BENCH_BIN:-$HOME/pt-build/gfx1201/release/clients/hipblaslt-bench}"
CSV="${CSV:-$HOME/pt-data/graph-delta/graph_delta_ab.csv}"
RAW="${RAW:-$HOME/pt-data/graph-delta/graph_delta_ab.raw.log}"
REPEATS=4
TOKENS_SET="128 512"
MAX_CELLS=8
DTYPE="${DTYPE:-f16_r}"
MEASURE_MS=150
MAX_MEASURE_MS=400

while [ $# -gt 0 ]; do
  case "$1" in
    -o) CSV="$2"; shift 2 ;;
    -r) REPEATS="$2"; shift 2 ;;
    -m) TOKENS_SET="$2"; shift 2 ;;
    -b) MAX_CELLS="$2"; shift 2 ;;
    -d) DTYPE="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

# shellcheck source=/dev/null
source "$SCRIPT_DIR/gpu_busy_check.sh"
gpu_busy_check || { echo "GPU busy, refusing to start" >&2; exit 1; }
[ -x "$BENCH_BIN" ] || { echo "hipblaslt-bench not found at $BENCH_BIN" >&2; exit 1; }

# name:K_in:N_out  (the set from shapes.sh; -m N_out -n tokens -k K_in is the PyTorch
# nn.Linear / TN mapping, so free0 = N_out and free1 = tokens)
SHAPES=(
  "llama3-8b-q:4096:4096"
  "llama3-8b-kv:4096:1024"
  "llama3-8b-gateup:4096:14336"
  "llama3-8b-down:14336:4096"
  "llama3-70b-q:8192:8192"
  "llama3-70b-gateup:8192:28672"
  "qwen2.5-7b-gateup:3584:18944"
  "qwen2.5-7b-down:18944:3584"
)

mkdir -p "$(dirname "$CSV")"
if [ ! -f "$CSV" ]; then
  echo "shape,K,N_out,tokens,dtype,rep,slot,arm,mean_us,min_us,cv,status" > "$CSV"
fi

run_one() {
  local nout="$1" tokens="$2" k="$3" arm="$4"
  local -a env=()
  case "$arm" in
    base) ;;
    su0)  env=(TENSILE_FIXED_STAGGERU=0) ;;
    map0) env=(TENSILE_FIXED_STAGGERU_MAPPING=0) ;;
    map1) env=(TENSILE_FIXED_STAGGERU_MAPPING=1) ;;
    *) echo "bad arm $arm" >&2; return 1 ;;
  esac
  local out hdr data
  out=$(env "${env[@]}" "$BENCH_BIN" -m "$nout" -n "$tokens" -k "$k" \
          --transA T --transB N \
          --precision "$DTYPE" --compute_type f32_r \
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

emit() {
  local name="$1" k="$2" nout="$3" tokens="$4" rep="$5" slot="$6" arm="$7" res="$8"
  local prefix="$name,$k,$nout,$tokens,$DTYPE,$rep,$slot,$arm"
  if [ -z "$res" ]; then echo "$prefix,,,," >> "$CSV"; return; fi
  # shellcheck disable=SC2086
  set -- $res
  echo "$prefix,${1:-},${2:-},${3:-},${4:-}" >> "$CSV"
}

# ABBA plus a reversed inner pair, then the noise pair.
SLOTS=(base su0 map0 map1 map1 map0 su0 base nA nB)
ARMS=( base su0 map0 map1 map1 map0 su0 base base base)

done_cells=0
for shape in "${SHAPES[@]}"; do
  IFS=: read -r name K NOUT <<< "$shape"
  for tokens in $TOKENS_SET; do
    for rep in $(seq 1 "$REPEATS"); do
      [ "$done_cells" -ge "$MAX_CELLS" ] && { echo "batch cap $MAX_CELLS reached"; exit 0; }
      # resume: a cell is complete when it already has all 10 slots
      have=$(awk -F, -v s="$name" -v t="$tokens" -v r="$rep" \
               '$1==s && $4==t && $6==r {n++} END{print n+0}' "$CSV")
      [ "$have" -ge 10 ] && continue
      if [ "$have" -gt 0 ]; then
        # partial cell from an interrupted run: drop it and redo, so ABBA stays intact
        grep -v -E "^$name,[^,]*,[^,]*,$tokens,[^,]*,$rep," "$CSV" > "$CSV.tmp" && mv "$CSV.tmp" "$CSV"
      fi
      echo "cell $name tokens=$tokens rep=$rep" | tee -a "$RAW"
      for i in "${!SLOTS[@]}"; do
        emit "$name" "$K" "$NOUT" "$tokens" "$rep" "${SLOTS[$i]}" "${ARMS[$i]}" \
             "$(run_one "$NOUT" "$tokens" "$K" "${ARMS[$i]}")"
      done
      done_cells=$((done_cells+1))
    done
  done
done
echo "all cells complete. CSV: $CSV"
