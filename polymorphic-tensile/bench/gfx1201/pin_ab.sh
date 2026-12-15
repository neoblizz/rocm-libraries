#!/usr/bin/env bash
# Usage: pin_ab.sh -o RESULTS.csv -t PINTABLE.csv [-m "M list"] [-S "shapes"] [-r REPS]
#                  [-n MAXNEW] [-i ITERS]
#
# The second batch-invariant policy variant: instead of turning uniform summation order on and
# letting the heuristic pick any tile (bench/gfx1201/policy_ab.sh), PIN ONE SOLUTION per (N, K)
# and leave StaggerU exactly as shipped.
#
# This is invariant for the reason established in notes/batch-invariance.md §3: with the solution
# fixed, the stagger an output element receives depends on its own tile coordinate along the
# output-feature axis and on ceil(K/DepthU), neither of which depends on M
# (KernelWriterAssembly.py:8532, :8508-8517). It therefore costs nothing for StaggerU -- but it
# gives up the library's per-M tile adaptation, which is the trade this script measures.
#
# PINTABLE.csv: "shape,solution_index" (header required).
# Arm A = the shipped default (heuristic pick, no USO). Arm B = the pinned solution, no USO.
# ABBA per rep, resumable on (shape, M, rep), exactly as policy_ab.sh.
#
# MUST be run through orchestration/gpu-lock.sh.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/gpu_busy_check.sh"
source "$SCRIPT_DIR/shapes.sh"

export OMP_NUM_THREADS="${OMP_NUM_THREADS:-8}"
HARNESS="${HARNESS:-$HOME/pt-data/batch-invariance/invariance_harness}"
OUT=""; TABLE=""; SHAPE_FILTER=""
M_LIST="1 3 16 17 100 128 512 1000 2048 8192"
REPS=3; MAXNEW=1000000; ITERS=10; COLD=5

while [ $# -gt 0 ]; do
  case "$1" in
    -o) OUT="$2"; shift 2 ;;
    -t) TABLE="$2"; shift 2 ;;
    -m) M_LIST="$2"; shift 2 ;;
    -S) SHAPE_FILTER="$2"; shift 2 ;;
    -r) REPS="$2"; shift 2 ;;
    -n) MAXNEW="$2"; shift 2 ;;
    -i) ITERS="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
[ -n "$OUT" ] && [ -n "$TABLE" ] || { echo "need -o RESULTS.csv -t PINTABLE.csv" >&2; exit 2; }
[ -x "$HARNESS" ] || { echo "harness not built: $HARNESS" >&2; exit 1; }
gpu_busy_check || { echo "GPU busy; refusing to start" >&2; exit 1; }

mkdir -p "$(dirname "$OUT")"
[ -f "$OUT" ] || echo "shape,k,n,m,rep,arm,order,solution_index,us,row0_hash" > "$OUT"
DONE=$(mktemp); trap 'rm -f "$DONE"' EXIT
awk -F, 'NR>1 {print $1","$4","$5}' "$OUT" | sort -u > "$DONE"

run_one() {
  local m=$1 k=$2 n=$3; shift 3
  local out
  out=$("$HARNESS" --m "$m" --k "$k" --n "$n" --rows 0 --repeat 1 \
        --time --time-iters "$ITERS" --time-cold "$COLD" "$@" 2>/dev/null) || { echo ",,"; return; }
  echo "$(printf '%s\n' "$out" | { grep -m1 '^TIME_US ' || true; } | awk '{print $2}'),\
$(printf '%s\n' "$out" | { grep -m1 '^SOLUTION ' || true; } | sed -n 's/.*index=\([0-9-]*\).*/\1/p'),\
$(printf '%s\n' "$out" | { grep -m1 '^ROWHASH 0 ' || true; } | awk '{print $3}')"
}

row() { echo "$1,$2,$3,$4,$5,$6,$7,$(echo "$8"|cut -d, -f2),$(echo "$8"|cut -d, -f1),$(echo "$8"|cut -d, -f3)" >> "$OUT"; }

new=0
for entry in "${SHAPES[@]}"; do
  IFS=: read -r name k n <<< "$entry"
  if [ -n "$SHAPE_FILTER" ] && ! printf '%s\n' $SHAPE_FILTER | grep -qxF "$name"; then continue; fi
  pin=$(awk -F, -v s="$name" 'NR>1 && $1==s {print $2; exit}' "$TABLE")
  if [ -z "$pin" ]; then echo "  no pin for $name; skipping" >&2; continue; fi
  for m in $M_LIST; do
    for rep in $(seq 1 "$REPS"); do
      grep -qxF "$name,$m,$rep" "$DONE" && continue
      [ "$new" -ge "$MAXNEW" ] && { echo "reached -n $MAXNEW; handing the lock back" >&2; exit 0; }
      new=$((new + 1))
      a1=$(run_one "$m" "$k" "$n")
      b1=$(run_one "$m" "$k" "$n" --solution_index "$pin")
      b2=$(run_one "$m" "$k" "$n" --solution_index "$pin")
      a2=$(run_one "$m" "$k" "$n")
      row "$name" "$k" "$n" "$m" "$rep" default 1 "$a1"
      row "$name" "$k" "$n" "$m" "$rep" pinned  2 "$b1"
      row "$name" "$k" "$n" "$m" "$rep" pinned  3 "$b2"
      row "$name" "$k" "$n" "$m" "$rep" default 4 "$a2"
      echo "  $name M=$m rep=$rep (pin=$pin)" >&2
    done
  done
done
echo "pin_ab: $new new ABBA cells. Results: $OUT" >&2
