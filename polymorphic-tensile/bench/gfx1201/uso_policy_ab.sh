#!/usr/bin/env bash
# Usage: uso_policy_ab.sh [-o CSV] [-r REPEATS] [-m "tokens ..."] [-t "a:b:d ..."]
#                         [--mt-n-min MT] [--policy-threshold N]
#
# Task 3 of session uso-fp8: run the proposed per-GEMM USO policy end to end and price it against
# the two global alternatives, on the LLM projection shape set.
#
#   arm OFF    --uniform_summation_order off   (shipped default; fastest, not equivalent)
#   arm ON     --uniform_summation_order on    (global USO; equivalent, costs ~5.9% geomean)
#   arm POL    off or on per GEMM, decided by tools/uso_predictor.py from graph structure
#
# The policy decision is a pure function of (token count, smallest admissible MT_N): enable USO
# exactly when the token axis spans >= 2 macro-tiles on the smallest admissible tile, i.e. when
# some admissible solution could stagger across it. See notes/uso-fp8.md Task 3 and
# tools/uso_predictor.py. MT_N_min must be passed in; it is measured per problem type by
# uso_fp8_threshold_sweep.sh, NOT assumed.
#
# Ordering is ABBA-with-a-third-arm: OFF ON POL POL ON OFF, so each arm sits symmetrically about
# the cell midpoint and monotonic drift cancels (PROFILING.md; WSL has no clock pinning). Each
# cell also runs two extra OFF measurements so the noise floor is measured, not assumed.
#
# GPU LOCKING IS PER CELL, not for the whole sweep. The full sweep takes hours and the gfx1201
# box is shared, so holding the lock throughout would starve the other session. A cell is the
# unit that has to be measured without interference -- all eight of its interleaved runs happen
# under one acquisition -- so per-cell locking is both fairer and methodologically sufficient.
# Do NOT wrap this script in orchestration/gpu-lock.sh; it takes the lock itself.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
PREDICTOR="$REPO_ROOT/polymorphic-tensile/tools/uso_predictor.py"
BENCH_BIN="${BENCH_BIN:-$HOME/pt-build/gfx1201/release/clients/hipblaslt-bench}"
CSV="${CSV:-$HOME/pt-data/uso-fp8/uso_policy_ab.csv}"
RAW="${RAW:-$HOME/pt-data/uso-fp8/uso_policy_ab.raw.log}"
REPEATS=3
MEASURE_MS=150
MAX_MEASURE_MS=400
M_SET="16 64 128 512 2048"
TYPE_SETS="${TYPE_SETS:-f16_r:f16_r:f16_r f8_r:bf8_r:f32_r}"
MT_N_MIN=""

while [ $# -gt 0 ]; do
  case "$1" in
    -o) CSV="$2"; shift 2 ;;
    -r) REPEATS="$2"; shift 2 ;;
    -m) M_SET="$2"; shift 2 ;;
    -t) TYPE_SETS="$2"; shift 2 ;;
    --mt-n-min) MT_N_MIN="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

[ -n "$MT_N_MIN" ] || { echo "--mt-n-min is required (measure it; do not guess)" >&2; exit 2; }
[ -x "$BENCH_BIN" ] || { echo "hipblaslt-bench not found at $BENCH_BIN" >&2; exit 1; }

SHAPES=(
  "llama3-8b-q:4096:4096"
  "llama3-8b-kv:4096:1024"
  "llama3-8b-gateup:4096:14336"
  "llama3-8b-down:14336:4096"
  "llama3-70b-q:8192:8192"
  "qwen2.5-7b-gateup:3584:18944"
  "qwen2.5-7b-down:18944:3584"
)

mkdir -p "$(dirname "$CSV")"
: > "$RAW"
echo "shape,K,N_out,tokens,a_type,b_type,d_type,rep,arm,uso,policy_decision,us,min_us,cv,status" > "$CSV"

# The policy decision for a token count. Pure arithmetic, no measurement, no library call.
policy_for() {
  if python3 -I "$PREDICTOR" decide --axis col --N "$1" --mt-n-min "$MT_N_MIN" >/dev/null; then
    echo on
  else
    echo off
  fi
}

run_one() {
  local nout="$1" tokens="$2" k="$3" uso="$4"
  local out hdr data
  out=$("$BENCH_BIN" -m "$nout" -n "$tokens" -k "$k" \
          --transA T --transB N \
          --a_type "$A_T" --b_type "$B_T" --c_type "$D_T" --d_type "$D_T" \
          --compute_type f32_r \
          --uniform_summation_order "$uso" \
          --adaptive --adaptive_measure_time "$MEASURE_MS" \
          --adaptive_max_measure_time "$MAX_MEASURE_MS" 2>>"$RAW") || return 1
  echo "$out" >> "$RAW"
  hdr=$(echo "$out" | grep -m1 '^\[0\]:' || true)
  data=$(echo "$out" | grep -m1 '^    ' || true)
  [ -z "$hdr" ] || [ -z "$data" ] && return 1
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
  local name="$1" k="$2" nout="$3" tokens="$4" rep="$5" arm="$6" uso="$7" dec="$8" res="$9"
  local prefix="$name,$k,$nout,$tokens,$A_T,$B_T,$D_T,$rep,$arm,$uso,$dec"
  if [ -z "$res" ]; then echo "$prefix,,,," >> "$CSV"; return; fi
  # shellcheck disable=SC2086
  set -- $res
  echo "$prefix,${1:-},${2:-},${3:-},${4:-}" >> "$CSV"
}

LOCKFILE="$HOME/pt-locks/gpu-local.lock"
mkdir -p "$(dirname "$LOCKFILE")"
exec 9>"$LOCKFILE"

total=0
for tset in $TYPE_SETS; do
 IFS=: read -r A_T B_T D_T <<< "$tset"
 for shape in "${SHAPES[@]}"; do
  IFS=: read -r name K NOUT <<< "$shape"
  for tokens in $M_SET; do
    DEC=$(policy_for "$tokens")
    for rep in $(seq 1 "$REPEATS"); do
      total=$((total+1))
      echo "[$total] $A_T/$B_T->$D_T $name tokens=$tokens policy=$DEC rep=$rep" | tee -a "$RAW"
      # Hold the shared GPU for exactly this cell's eight interleaved runs.
      flock -w 14400 9 || { echo "  lock timeout, skipping cell" >&2; continue; }
      emit "$name" "$K" "$NOUT" "$tokens" "$rep" OFF1 off "$DEC" "$(run_one "$NOUT" "$tokens" "$K" off)"
      emit "$name" "$K" "$NOUT" "$tokens" "$rep" ON1  on  "$DEC" "$(run_one "$NOUT" "$tokens" "$K" on)"
      emit "$name" "$K" "$NOUT" "$tokens" "$rep" POL1 "$DEC" "$DEC" "$(run_one "$NOUT" "$tokens" "$K" "$DEC")"
      emit "$name" "$K" "$NOUT" "$tokens" "$rep" POL2 "$DEC" "$DEC" "$(run_one "$NOUT" "$tokens" "$K" "$DEC")"
      emit "$name" "$K" "$NOUT" "$tokens" "$rep" ON2  on  "$DEC" "$(run_one "$NOUT" "$tokens" "$K" on)"
      emit "$name" "$K" "$NOUT" "$tokens" "$rep" OFF2 off "$DEC" "$(run_one "$NOUT" "$tokens" "$K" off)"
      # Measured noise floor, through the same interleaving.
      emit "$name" "$K" "$NOUT" "$tokens" "$rep" N1 off "$DEC" "$(run_one "$NOUT" "$tokens" "$K" off)"
      emit "$name" "$K" "$NOUT" "$tokens" "$rep" N2 off "$DEC" "$(run_one "$NOUT" "$tokens" "$K" off)"
      flock -u 9
    done
  done
 done
done

echo "Done. CSV: $CSV  raw: $RAW"
