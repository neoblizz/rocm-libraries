#!/usr/bin/env bash
# Usage: arm_ab.sh -o RESULTS.csv -A "<harness args>" -B "<harness args>" [-N nameA] [-M nameB]
#                  [-m "M list"] [-S "shape names"] [-r REPS] [-n MAXNEW] [-i ITERS]
#                  [-t PINTABLE.csv]
#
# General ABBA A/B of two hipBLASLt selection arms over the baseline LLM shape set (shapes.sh) on
# gfx1201. Each arm is just a set of extra flags for bench/gfx1201/invariance_harness, so the same
# script measures every variant this session needs:
#
#   policy vs shipped default     -A ""            -B "--uso 1 --policy"
#   noise floor (A against A)     -A ""            -B ""
#   the USO/StaggerU cost alone   -A "--uso 0"     -B "--uso 1"      -t PINTABLE.csv
#       (with -t, "@PIN" in an arm's flags is replaced by "--solution_index <that shape's pin>",
#        so both arms run the IDENTICAL solution and only the mode differs)
#   pin one solution per (N,K)    -A ""            -B "--solution_index @PIN" -t PINTABLE.csv
#
# PINTABLE.csv is "shape,solution_index" with a header.
#
# Each rep runs A,B,B,A back to back, so a drift in clocks or host load during a cell biases both
# arms equally rather than whichever ran first (projects/hipblaslt/harness/PROFILING.md). This WSL
# box cannot pin clocks (notes/baseline-gfx1201.md), which is why the noise floor must be measured
# with this same machinery and every delta reported against it.
#
# Two time columns are recorded per call:
#   us        -- per-call latency: one event pair and one synchronize per launch, so host-side work
#                inside hipblasLtMatmul is counted. This is what an LLM serving path actually pays.
#   burst_us  -- timeIters back-to-back launches under one event pair, host cost amortised. This is
#                the GPU-side cost. Comparing the two separates "the kernel got slower" from "the
#                call got more expensive on the host".
#
# Resumable on (shape, M, rep). MUST be run through orchestration/gpu-lock.sh.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/gpu_busy_check.sh"
source "$SCRIPT_DIR/shapes.sh"

export OMP_NUM_THREADS="${OMP_NUM_THREADS:-8}"
HARNESS="${HARNESS:-$HOME/pt-data/batch-invariance/invariance_harness}"
OUT=""; ARGS_A=""; ARGS_B=""; NAME_A="armA"; NAME_B="armB"; TABLE=""; SHAPE_FILTER=""
M_LIST="1 3 16 17 100 128 512 1000 2048 8192"
REPS=3; MAXNEW=1000000; ITERS=10; COLD=5

while [ $# -gt 0 ]; do
  case "$1" in
    -o) OUT="$2"; shift 2 ;;
    -A) ARGS_A="$2"; shift 2 ;;
    -B) ARGS_B="$2"; shift 2 ;;
    -N) NAME_A="$2"; shift 2 ;;
    -M) NAME_B="$2"; shift 2 ;;
    -t) TABLE="$2"; shift 2 ;;
    -m) M_LIST="$2"; shift 2 ;;
    -S) SHAPE_FILTER="$2"; shift 2 ;;
    -r) REPS="$2"; shift 2 ;;
    -n) MAXNEW="$2"; shift 2 ;;
    -i) ITERS="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
[ -n "$OUT" ] || { echo "need -o RESULTS.csv" >&2; exit 2; }
[ -x "$HARNESS" ] || { echo "harness not built: $HARNESS" >&2; exit 1; }
gpu_busy_check || { echo "GPU busy; refusing to start" >&2; exit 1; }

mkdir -p "$(dirname "$OUT")"
[ -f "$OUT" ] || echo "shape,k,n,m,rep,arm,order,solution_index,us,burst_us,row0_hash" > "$OUT"
DONE=$(mktemp); trap 'rm -f "$DONE"' EXIT
awk -F, 'NR>1 {print $1","$4","$5}' "$OUT" | sort -u > "$DONE"

run_one() { # m k n <extra args...>
  local m=$1 k=$2 n=$3; shift 3
  local out
  out=$("$HARNESS" --m "$m" --k "$k" --n "$n" --rows 0 --repeat 1 \
        --time --time-iters "$ITERS" --time-cold "$COLD" "$@" 2>/dev/null) || { echo ",,,"; return; }
  echo "$(printf '%s\n' "$out" | { grep -m1 '^TIME_US ' || true; } | awk '{print $2}'),\
$(printf '%s\n' "$out" | { grep -m1 '^TIME_BURST_US ' || true; } | awk '{print $2}'),\
$(printf '%s\n' "$out" | { grep -m1 '^SOLUTION ' || true; } | sed -n 's/.*index=\([0-9-]*\).*/\1/p'),\
$(printf '%s\n' "$out" | { grep -m1 '^ROWHASH 0 ' || true; } | awk '{print $3}')"
}

emit() { # shape k n m rep arm order "us,burst,idx,hash"
  echo "$1,$2,$3,$4,$5,$6,$7,$(echo "$8"|cut -d, -f3),$(echo "$8"|cut -d, -f1),$(echo "$8"|cut -d, -f2),$(echo "$8"|cut -d, -f4)" >> "$OUT"
}

new=0
for entry in "${SHAPES[@]}"; do
  IFS=: read -r name k n <<< "$entry"
  if [ -n "$SHAPE_FILTER" ] && ! printf '%s\n' $SHAPE_FILTER | grep -qxF "$name"; then continue; fi

  a_args="$ARGS_A"; b_args="$ARGS_B"
  if [ -n "$TABLE" ]; then
    pin=$(awk -F, -v s="$name" 'NR>1 && $1==s {print $2; exit}' "$TABLE")
    if [ -z "$pin" ]; then echo "  no pin for $name; skipping" >&2; continue; fi
    a_args=${a_args//@PIN/--solution_index $pin}
    b_args=${b_args//@PIN/--solution_index $pin}
  fi

  for m in $M_LIST; do
    for rep in $(seq 1 "$REPS"); do
      grep -qxF "$name,$m,$rep" "$DONE" && continue
      [ "$new" -ge "$MAXNEW" ] && { echo "reached -n $MAXNEW; handing the lock back" >&2; exit 0; }
      new=$((new + 1))
      a1=$(run_one "$m" "$k" "$n" $a_args)
      b1=$(run_one "$m" "$k" "$n" $b_args)
      b2=$(run_one "$m" "$k" "$n" $b_args)
      a2=$(run_one "$m" "$k" "$n" $a_args)
      emit "$name" "$k" "$n" "$m" "$rep" "$NAME_A" 1 "$a1"
      emit "$name" "$k" "$n" "$m" "$rep" "$NAME_B" 2 "$b1"
      emit "$name" "$k" "$n" "$m" "$rep" "$NAME_B" 3 "$b2"
      emit "$name" "$k" "$n" "$m" "$rep" "$NAME_A" 4 "$a2"
      echo "  $name M=$m rep=$rep" >&2
    done
  done
done
echo "arm_ab: $new new ABBA cells. Results: $OUT" >&2
