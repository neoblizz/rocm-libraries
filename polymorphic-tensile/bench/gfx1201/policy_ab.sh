#!/usr/bin/env bash
# Usage: policy_ab.sh -o RESULTS.csv [-m "M list"] [-S "shape names"] [-r REPS] [-n MAXNEW]
#                     [-i ITERS] [--noise]
#
# ABBA A/B of the batch-invariant selection policy against the shipped library default, over the
# baseline LLM shape set (shapes.sh), on gfx1201. Resumable: a (shape,M,rep) key already present
# in RESULTS.csv is skipped, so the sweep survives GPU-lock hand-offs.
#
# Arm A = "default": the library's own heuristic pick, uniform summation order off
#                    (i.e. StaggerU as shipped) -- what hipBLASLt does today.
# Arm B = "policy" : uniform summation order on AND the invariant-class solution filter
#                    (--policy): best-ranked Cijk candidate with GSU=1, LocalSplitU=1, no StreamK.
#
# Each rep runs A,B,B,A (ABBA) back to back so a slow drift in clocks or host load biases both
# arms equally rather than whichever ran first -- required by projects/hipblaslt/harness/
# PROFILING.md, and necessary here because this WSL box cannot pin clocks (no rocm-smi; see
# notes/baseline-gfx1201.md "Environment caveats").
#
# --noise replaces arm B with a second copy of arm A, so the same ABBA machinery measures the
# noise floor (same arm against itself). Report deltas against that floor; never call a
# difference inside it a win or a regression.
#
# MUST be run through polymorphic-tensile/orchestration/gpu-lock.sh.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/gpu_busy_check.sh"
source "$SCRIPT_DIR/shapes.sh"

export OMP_NUM_THREADS="${OMP_NUM_THREADS:-8}"  # shared box: stay well under the core count
HARNESS="${HARNESS:-$HOME/pt-data/batch-invariance/invariance_harness}"
OUT=""
M_LIST="1 3 16 17 100 128 512 1000 2048 8192"
REPS=3
MAXNEW=1000000
ITERS=20
COLD=5
NOISE=0
SHAPE_FILTER=""   # space-separated shape names; empty = every shape in shapes.sh

while [ $# -gt 0 ]; do
  case "$1" in
    -o) OUT="$2"; shift 2 ;;
    -m) M_LIST="$2"; shift 2 ;;
    -r) REPS="$2"; shift 2 ;;
    -n) MAXNEW="$2"; shift 2 ;;
    -i) ITERS="$2"; shift 2 ;;
    --noise) NOISE=1; shift ;;
    -S) SHAPE_FILTER="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
[ -n "$OUT" ] || { echo "need -o RESULTS.csv" >&2; exit 2; }
[ -x "$HARNESS" ] || { echo "harness not built: $HARNESS" >&2; exit 1; }

if ! gpu_busy_check; then
  echo "Refusing to start: GPU appears to be in use." >&2
  exit 1
fi

mkdir -p "$(dirname "$OUT")"
[ -f "$OUT" ] || echo "shape,k,n,m,rep,arm,order,solution_index,us,row0_hash" > "$OUT"

DONE=$(mktemp); trap 'rm -f "$DONE"' EXIT
awk -F, 'NR>1 {print $1","$4","$5}' "$OUT" | sort -u > "$DONE"

# One timed harness call. $1=arm label, $2..: extra harness args. Echoes "us,index,row0hash".
run_one() {
  local m=$1 k=$2 n=$3; shift 3
  local out
  out=$("$HARNESS" --m "$m" --k "$k" --n "$n" --rows 0 --repeat 1 \
        --time --time-iters "$ITERS" --time-cold "$COLD" "$@" 2>/dev/null) || { echo ",,"; return; }
  local us idx h
  us=$(printf '%s\n' "$out" | { grep -m1 '^TIME_US ' || true; } | awk '{print $2}')
  idx=$(printf '%s\n' "$out" | { grep -m1 '^SOLUTION ' || true; } | sed -n 's/.*index=\([0-9-]*\).*/\1/p')
  h=$(printf '%s\n' "$out" | { grep -m1 '^ROWHASH 0 ' || true; } | awk '{print $3}')
  echo "$us,$idx,$h"
}

new=0
for entry in "${SHAPES[@]}"; do
  IFS=: read -r name k n <<< "$entry"
  if [ -n "$SHAPE_FILTER" ] && ! printf '%s\n' $SHAPE_FILTER | grep -qxF "$name"; then continue; fi
  for m in $M_LIST; do
    for rep in $(seq 1 "$REPS"); do
      key="$name,$m,$rep"
      grep -qxF "$key" "$DONE" && continue
      if [ "$new" -ge "$MAXNEW" ]; then
        echo "reached -n $MAXNEW; handing the GPU lock back" >&2
        exit 0
      fi
      new=$((new + 1))

      if [ "$NOISE" -eq 1 ]; then
        bArgs=()           # arm B is a second copy of arm A: the noise floor
        bLabel="noiseB"
      else
        bArgs=(--uso 1 --policy)
        bLabel="policy"
      fi

      # ABBA
      a1=$(run_one "$m" "$k" "$n")
      b1=$(run_one "$m" "$k" "$n" "${bArgs[@]+"${bArgs[@]}"}")
      b2=$(run_one "$m" "$k" "$n" "${bArgs[@]+"${bArgs[@]}"}")
      a2=$(run_one "$m" "$k" "$n")
      echo "$name,$k,$n,$m,$rep,default,1,$(echo "$a1"|cut -d, -f2),$(echo "$a1"|cut -d, -f1),$(echo "$a1"|cut -d, -f3)" >> "$OUT"
      echo "$name,$k,$n,$m,$rep,$bLabel,2,$(echo "$b1"|cut -d, -f2),$(echo "$b1"|cut -d, -f1),$(echo "$b1"|cut -d, -f3)" >> "$OUT"
      echo "$name,$k,$n,$m,$rep,$bLabel,3,$(echo "$b2"|cut -d, -f2),$(echo "$b2"|cut -d, -f1),$(echo "$b2"|cut -d, -f3)" >> "$OUT"
      echo "$name,$k,$n,$m,$rep,default,4,$(echo "$a2"|cut -d, -f2),$(echo "$a2"|cut -d, -f1),$(echo "$a2"|cut -d, -f3)" >> "$OUT"
      echo "  $key done" >&2
    done
  done
done
echo "policy_ab: $new new ABBA cells. Results: $OUT" >&2
