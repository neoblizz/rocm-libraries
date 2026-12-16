#!/usr/bin/env bash
# Usage: uso_fp8_perf_ab.sh [-o CSV] [-r REPEATS] [-i ITERS] [-c COLD_ITERS] [-m "M1 M2 ..."]
#                           [-t "a_type:b_type:d_type" ...]
#
# Task 2 of session uso-fp8: what USO costs on the fp8/bf8 strata, which session `uso`
# measured only for f16. Same ABBA design and same measured-noise-floor discipline as
# uso_perf_ab.sh; the only change is that A, B and D types are set independently so the
# mixed-input kernels (F8B8* = A fp8 / B bf8, B8F8* = A bf8 / B fp8) are actually reached.
# Type spellings and the (a_type,b_type) -> combined computeInputType derivation: see
# tools/logic_dtype_map.py and notes/uso-fp8.md Task 1.
#
# A/B of hipBLASLt's uniform summation order mode (USO) against the stock library on gfx1201.
#   arm A = --uniform_summation_order off   (the shipped default path)
#   arm B = --uniform_summation_order on
#
# Both arms run the SAME binary and the SAME library; the only difference is the mode, which on
# gfx1201 acts purely by clamping StaggerU to 0 at launch (notes/uniform-summation-order.md Q1).
# No kernel assembly differs between the arms, so the ab.md tier-1 "identical asm => identical
# performance" shortcut does NOT apply here: the stagger is a packed runtime argument.
#
# Ordering is ABBA within each (shape, M, repeat) cell to cancel monotonic drift (WSL has no clock
# pinning -- see PROFILING.md and notes/baseline-gfx1201.md). Each cell also runs an A-vs-A pair
# so the noise floor is measured from the same interleaving, not assumed.
#
# Shapes are the LLM projection set from shapes.sh, in hipblaslt-bench terms:
#   -m <N_out> -n <tokens> -k <K_in> --transA T --transB N   (the PyTorch nn.Linear / TN mapping)
#
# Must be run under orchestration/gpu-lock.sh.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BENCH_BIN="${BENCH_BIN:-$HOME/pt-build/gfx1201/release/clients/hipblaslt-bench}"
CSV="${CSV:-$HOME/pt-data/uso-fp8/uso_fp8_perf_ab.csv}"
RAW="${RAW:-$HOME/pt-data/uso-fp8/uso_fp8_perf_ab.raw.log}"
REPEATS=3
MEASURE_MS=150
MAX_MEASURE_MS=400
M_SET="1 16 128 512 2048 8192"
# Each entry is a_type:b_type:d_type. f16 is carried as the cross-check against session `uso`.
TYPE_SETS="${TYPE_SETS:-f8_r:f8_r:f32_r bf8_r:bf8_r:f32_r f8_r:bf8_r:f32_r bf8_r:f8_r:f32_r f16_r:f16_r:f16_r}"

while [ $# -gt 0 ]; do
  case "$1" in
    -o) CSV="$2"; shift 2 ;;
    -r) REPEATS="$2"; shift 2 ;;
    -i) MEASURE_MS="$2"; shift 2 ;;
    -c) MAX_MEASURE_MS="$2"; shift 2 ;;
    -m) M_SET="$2"; shift 2 ;;
    -t) TYPE_SETS="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

# shellcheck source=/dev/null
source "$SCRIPT_DIR/gpu_busy_check.sh"
gpu_busy_check || { echo "GPU busy, refusing to start" >&2; exit 1; }
[ -x "$BENCH_BIN" ] || { echo "hipblaslt-bench not found at $BENCH_BIN" >&2; exit 1; }

# name:K_in:N_out  (from shapes.sh)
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
: > "$RAW"
echo "shape,K,N_out,tokens,a_type,b_type,d_type,rep,arm,uso,us,min_us,cv,status" > "$CSV"

# Runs one bench case and echoes "<mean_us> <min_us> <cv> <status>", or nothing on failure.
#
# --adaptive rather than a fixed --iters: it keeps sampling until the mean's relative standard
# error converges, so a 25us kernel and an 8ms kernel both get a usable measurement without
# a fixed iteration count that is either too noisy for one or absurdly slow for the other.
# It also reports cv and a convergence status, which the analysis uses to drop bad cells
# instead of silently averaging them in.
run_one() {
  local nout="$1" tokens="$2" k="$3" uso="$4"
  # A_T/B_T/D_T are set by the TYPE_SETS loop below.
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
  # Locate columns by name rather than position: the bench header changes with the precision,
  # the epilogue flags and whether --adaptive is on.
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
  local name="$1" k="$2" nout="$3" tokens="$4" rep="$5" arm="$6" uso="$7" res="$8"
  local prefix="$name,$k,$nout,$tokens,$A_T,$B_T,$D_T,$rep,$arm,$uso"
  if [ -z "$res" ]; then
    echo "$prefix,,,," >> "$CSV"
    return
  fi
  # res is "<mean_us> <min_us> <cv> <status>"
  # shellcheck disable=SC2086
  set -- $res
  echo "$prefix,${1:-},${2:-},${3:-},${4:-}" >> "$CSV"
}

total=0
for tset in $TYPE_SETS; do
 IFS=: read -r A_T B_T D_T <<< "$tset"
 echo "=== types $A_T / $B_T -> $D_T ===" | tee -a "$RAW"
 for shape in "${SHAPES[@]}"; do
  IFS=: read -r name K NOUT <<< "$shape"
  for tokens in $M_SET; do
    for rep in $(seq 1 "$REPEATS"); do
      total=$((total+1))
      echo "[$total] $A_T/$B_T->$D_T $name tokens=$tokens rep=$rep" | tee -a "$RAW"
      # ABBA: off, on, on, off -- the two arms sit symmetrically about the cell's midpoint.
      emit "$name" "$K" "$NOUT" "$tokens" "$rep" A1 off "$(run_one "$NOUT" "$tokens" "$K" off)"
      emit "$name" "$K" "$NOUT" "$tokens" "$rep" B1 on  "$(run_one "$NOUT" "$tokens" "$K" on)"
      emit "$name" "$K" "$NOUT" "$tokens" "$rep" B2 on  "$(run_one "$NOUT" "$tokens" "$K" on)"
      emit "$name" "$K" "$NOUT" "$tokens" "$rep" A2 off "$(run_one "$NOUT" "$tokens" "$K" off)"
      # Noise floor from the same interleaving: a second A pair, treated as if it were an arm.
      emit "$name" "$K" "$NOUT" "$tokens" "$rep" N1 off "$(run_one "$NOUT" "$tokens" "$K" off)"
      emit "$name" "$K" "$NOUT" "$tokens" "$rep" N2 off "$(run_one "$NOUT" "$tokens" "$K" off)"
    done
  done
 done
done

echo "Done. CSV: $CSV  raw: $RAW"
