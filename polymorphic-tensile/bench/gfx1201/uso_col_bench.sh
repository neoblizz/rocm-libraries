#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: uso_col_bench.sh args|ab -s heur|pin [-o CSV] [-r REPEATS] [-b MAX_CELLS] [-c CELLS.csv]
#
# uso-column-mode session (notes/uso-column-mode.md). Same binary, same library, same solution per
# cell; arms differ only in the USO request / packed runtime arguments:
#   base  uso 0 (shipped: StaggerU on, shipped mapping)
#   col   uso 2 (NEW column-only mode: StaggerU kept, mapping forced to 0)
#   uso1  uso 1 (shipped two-sided mode: StaggerU, mapping, stride shift all 0)
#   map0  uso 0 + TENSILE_FIXED_STAGGERU_MAPPING=0 (pin set only: col must equal it exactly)
#
#   args : one short launch per (cell, arm) under TENSILE_DB=0x8040; records internalArg0
#          (decoded StaggerU / strideShift / mapping) and the kernel name, so "col changes only the
#          mapping bits" and "col picks the same solution" are checked, not assumed.
#   ab   : ABBA timing per cell with a same-arm noise pair (nA, nB), resumable; -b caps the
#          number of cells per invocation so each gpu-lock hold stays short.
#
# Cells: -s heur = the graph-delta heuristic strata (8 LLM shapes x {128,512} tokens, f16 TN);
#        -s pin  = the graph-delta pinned shipped-mapping-1 solutions
#                  (bench/gfx1201/results/graph_delta_pins_gfx1201.csv, --algo_method index).
#
# MUST be run through orchestration/gpu-lock.sh. BENCH_BIN defaults to this session's build.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BENCH_BIN="${BENCH_BIN:-$HOME/pt-build/uso-column-mode/release/clients/hipblaslt-bench}"
OUTDIR="${OUTDIR:-$HOME/pt-data/uso-column-mode}"
MODE="${1:-}"; shift || true
SET=heur; CSV=""; REPEATS=4; MAX_CELLS=1000; CELLS=""
DTYPE="${DTYPE:-f16_r}"; MEASURE_MS="${MEASURE_MS:-150}"; MAX_MEASURE_MS="${MAX_MEASURE_MS:-800}"
while [ $# -gt 0 ]; do
  case "$1" in
    -s) SET="$2"; shift 2 ;;
    -o) CSV="$2"; shift 2 ;;
    -r) REPEATS="$2"; shift 2 ;;
    -b) MAX_CELLS="$2"; shift 2 ;;
    -c) CELLS="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
case "$MODE" in args|ab) ;; *) sed -n 5,5p "$0"; exit 2 ;; esac
[ -n "$CSV" ] || CSV="$OUTDIR/uso_col_${MODE}_${SET}.csv"
RAW="${CSV%.csv}.raw.log"

# Local GPU workload check by exact process name (pgrep -x), not by command line: the shared
# gpu_busy_check.sh matches any command line that mentions hipblaslt-bench, including ssh
# commands other sessions send to remote hosts. Mutual exclusion is the gpu-lock flock.
if pgrep -x 'hipblaslt-bench|hipblaslt-test|rowcol_equivale|determinism_har|hipblaslt-seque' >/dev/null; then
  echo "GPU busy (local hipblaslt workload running), refusing to start" >&2; exit 1
fi
[ -x "$BENCH_BIN" ] || { echo "hipblaslt-bench not found at $BENCH_BIN" >&2; exit 1; }
mkdir -p "$(dirname "$CSV")"

# cell list: name,N_out,tokens,K,solution_index (-1 = heuristic)
declare -a LIST=()
if [ -n "$CELLS" ]; then
  while IFS=, read -r n no t k si _; do [ "$n" = name ] && continue; LIST+=("$n,$no,$t,$k,$si"); done < "$CELLS"
elif [ "$SET" = pin ]; then
  while IFS=, read -r n no t k si _; do [ "$n" = name ] && continue; LIST+=("$n,$no,$t,$k,$si"); done \
    < "$SCRIPT_DIR/results/graph_delta_pins_gfx1201.csv"
else
  for s in llama3-8b-q:4096:4096 llama3-8b-kv:4096:1024 llama3-8b-gateup:4096:14336 \
           llama3-8b-down:14336:4096 llama3-70b-q:8192:8192 llama3-70b-gateup:8192:28672 \
           qwen2.5-7b-gateup:3584:18944 qwen2.5-7b-down:18944:3584; do
    IFS=: read -r n k no <<< "$s"
    for t in 128 512; do LIST+=("$n,$no,$t,$k,-1"); done
  done
fi

bench_cmd() {  # nout tokens k si arm extra...
  local nout="$1" tokens="$2" k="$3" si="$4" arm="$5"; shift 5
  local uso=0; local -a envv=()
  case "$arm" in
    base) uso=0 ;;
    col)  uso=2 ;;
    uso1) uso=1 ;;
    map0) uso=0; envv=(TENSILE_FIXED_STAGGERU_MAPPING=0) ;;
    *) echo "bad arm $arm" >&2; return 1 ;;
  esac
  local -a sel=()
  [ "$si" != "-1" ] && sel=(--algo_method index --solution_index "$si")
  env "${envv[@]}" "$@" "$BENCH_BIN" -m "$nout" -n "$tokens" -k "$k" --transA T --transB N \
      --precision "$DTYPE" --compute_type f32_r --uniform_summation_order "$uso" "${sel[@]}" \
      "${EXTRA[@]}"
}

if [ "$MODE" = args ]; then
  ARMS=(base col uso1); [ "$SET" = pin ] && ARMS=(base col map0 uso1)
  echo "shape,N_out,tokens,K,solution_index,arm,internalArg0,StaggerU,strideShift,StaggerUMapping,kernel" > "$CSV"
  : > "$RAW"
  for cell in "${LIST[@]}"; do
    IFS=, read -r name nout tokens k si <<< "$cell"
    for arm in "${ARMS[@]}"; do
      EXTRA=(--iters 2 --cold_iters 1)
      out=$(bench_cmd "$nout" "$tokens" "$k" "$si" "$arm" TENSILE_DB=0x8040 2>&1) || true
      { echo "=== $name t=$tokens si=$si $arm ==="; echo "$out"; } >> "$RAW"
      parsed=$(python3 -I -c '
import re, sys
t = sys.stdin.read()
m = re.findall(r"internalArgs:\s+(?:[0-9a-fA-F]{2}\s+)+\((\d+)\)", t)
k = re.findall(r"(Cijk_\S+)", t)
if m:
    v = int(m[0]); print(f"0x{v:08x},{(v>>16)&0xFF},{(v>>24)&0x1F},{(v>>29)&0x7},{k[0] if k else ""}")
else:
    print(",,,," + (k[0] if k else "NO_LAUNCH"))
' <<< "$out")
      echo "$name,$nout,$tokens,$k,$si,$arm,$parsed" >> "$CSV"
      echo "  $name t=$tokens si=$si $arm -> ${parsed:0:60}"
    done
  done
  echo "Done. CSV: $CSV"
  exit 0
fi

# ---- ab ----
if [ "$SET" = pin ]; then
  SLOTS=(base col uso1 map0 map0 uso1 col base nA nB); ARMS=(base col uso1 map0 map0 uso1 col base base base)
else
  SLOTS=(base col uso1 uso1 col base nA nB);           ARMS=(base col uso1 uso1 col base base base)
fi
[ -f "$CSV" ] || echo "shape,K,N_out,tokens,solution_index,dtype,rep,slot,arm,mean_us,min_us,cv,status" > "$CSV"
EXTRA=(--adaptive --adaptive_measure_time "$MEASURE_MS" --adaptive_max_measure_time "$MAX_MEASURE_MS"
       --print_kernel_info)
# Sidecar with what each slot actually launched (kernel name / uid as hipblaslt-bench prints them),
# kept out of the timing CSV so its schema stays stable across resumed runs.
KCSV="${CSV%.csv}.kernels.csv"
[ -f "$KCSV" ] || echo "shape,tokens,solution_index,rep,slot,arm,uid,kernel" > "$KCSV"
# Per rep-cell attempt counter: a rep whose slots keep failing is retried at most MAX_ATTEMPTS times.
ATT="${CSV%.csv}.attempts"; touch "$ATT"; MAX_ATTEMPTS="${MAX_ATTEMPTS:-2}"

time_one() {
  local out hdr data
  out=$(bench_cmd "$@" 2>>"$RAW") || return 1
  echo "$out" >> "$RAW"
  hdr=$(echo "$out" | grep -m1 '^\[0\]:' || true)
  data=$(echo "$out" | grep -m1 '^    ' || true)
  { [ -z "$hdr" ] || [ -z "$data" ]; } && return 1
  python3 -I -c '
import sys
h=[x.strip() for x in sys.argv[1].split(":",1)[1].split(",")]
d=[x.strip() for x in sys.argv[2].strip().split(",")]
g=lambda n: d[h.index(n)] if n in h and h.index(n) < len(d) else ""
print(*[x or "-" for x in (g("mean_us") or g("us"), g("min_us"), g("cv"), g("status"))])
' "$hdr" "$data" | tr -d '\n'
  # Launched identity (printed after the data line by --print_kernel_info).
  local uid kn
  uid=$(grep -m1 -e '--Solution UID:' <<< "$out" | awk '{print $NF}')
  kn=$(grep -m1 -e '--kernel name:' <<< "$out" | awk '{print $NF}')
  echo " ${uid:--} ${kn:--}"
}

nslot=${#SLOTS[@]}
done_cells=0
for cell in "${LIST[@]}"; do
  IFS=, read -r name nout tokens k si <<< "$cell"
  for rep in $(seq 1 "$REPEATS"); do
    # A rep-cell is complete only if every slot has a timing (an empty mean_us is a failed slot).
    have=$(awk -F, -v s="$name" -v t="$tokens" -v i="$si" -v r="$rep" \
             '$1==s && $4==t && $5==i && $7==r {n++} END{print n+0}' "$CSV")
    good=$(awk -F, -v s="$name" -v t="$tokens" -v i="$si" -v r="$rep" \
             '$1==s && $4==t && $5==i && $7==r && $10!="" && $10!="-" {n++} END{print n+0}' "$CSV")
    [ "$good" -ge "$nslot" ] && continue
    key="$name,$tokens,$si,$rep"
    tries=$(grep -cxF "$key" "$ATT" || true)
    if [ "$tries" -ge "$MAX_ATTEMPTS" ]; then
      echo "skip $key: $tries attempts, $good/$nslot slots timed (left partial; the report drops it)" | tee -a "$RAW"
      continue
    fi
    [ "$done_cells" -ge "$MAX_CELLS" ] && { echo "batch cap $MAX_CELLS reached"; exit 0; }
    if [ "$have" -gt 0 ]; then
      awk -F, -v s="$name" -v t="$tokens" -v i="$si" -v r="$rep" \
        '!($1==s && $4==t && $5==i && $7==r)' "$CSV" > "$CSV.tmp" && mv "$CSV.tmp" "$CSV"
    fi
    echo "$key" >> "$ATT"
    awk -F, -v s="$name" -v t="$tokens" -v i="$si" -v r="$rep" \
      '!($1==s && $2==t && $3==i && $4==r)' "$KCSV" > "$KCSV.tmp" && mv "$KCSV.tmp" "$KCSV"
    echo "cell $name t=$tokens si=$si rep=$rep" | tee -a "$RAW"
    for i in "${!SLOTS[@]}"; do
      res=$(time_one "$nout" "$tokens" "$k" "$si" "${ARMS[$i]}" || true)
      # shellcheck disable=SC2086
      set -- $res
      echo "$name,$k,$nout,$tokens,$si,$DTYPE,$rep,${SLOTS[$i]},${ARMS[$i]},${1:-},${2:-},${3:-},${4:-}" >> "$CSV"
      echo "$name,$tokens,$si,$rep,${SLOTS[$i]},${ARMS[$i]},${5:-},${6:-}" >> "$KCSV"
    done
    done_cells=$((done_cells+1))
  done
done
echo "all cells complete. CSV: $CSV"
