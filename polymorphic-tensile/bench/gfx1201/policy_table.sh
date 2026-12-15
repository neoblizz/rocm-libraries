#!/usr/bin/env bash
# Usage: policy_table.sh -o TABLE.csv [-m "M list"] [-n MAXNEW]
#
# Produces the batch-invariant selection policy table for the baseline LLM shape set
# (shapes.sh) on gfx1201, and verifies the policy's picks end to end at the same time:
# for each (shape, M) it records which solution the policy filter lands on, its rank in the
# library's own heuristic ordering (rank 0 = the policy agrees with the default pick), and the
# row-0 output hash. The policy is batch-invariant for a shape exactly when that hash is constant
# down the shape's M column -- so this file IS the verification, not just a description of it.
#
# Resumable on the (shape, M) key. MUST be run through orchestration/gpu-lock.sh.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/gpu_busy_check.sh"
source "$SCRIPT_DIR/shapes.sh"

export OMP_NUM_THREADS="${OMP_NUM_THREADS:-8}"
HARNESS="${HARNESS:-$HOME/pt-data/batch-invariance/invariance_harness}"
OUT=""
M_LIST="1 3 16 17 100 128 512 1000 2048 8192"
MAXNEW=1000000
ROWS="0,1,17,100,1000"

while [ $# -gt 0 ]; do
  case "$1" in
    -o) OUT="$2"; shift 2 ;;
    -m) M_LIST="$2"; shift 2 ;;
    -n) MAXNEW="$2"; shift 2 ;;
    -R) ROWS="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
[ -n "$OUT" ] || { echo "need -o TABLE.csv" >&2; exit 2; }
[ -x "$HARNESS" ] || { echo "harness not built: $HARNESS" >&2; exit 1; }
gpu_busy_check || { echo "GPU busy; refusing to start" >&2; exit 1; }

mkdir -p "$(dirname "$OUT")"
[ -f "$OUT" ] || echo "shape,k,n,m,arm,rank,n_candidates,solution_index,row,row_hash,solution_name" > "$OUT"
DONE=$(mktemp); trap 'rm -f "$DONE"' EXIT
awk -F, 'NR>1 {print $1","$4","$5}' "$OUT" | sort -u > "$DONE"

emit() { # shape k n m arm <harness output>
  local shape=$1 k=$2 n=$3 m=$4 arm=$5; shift 5
  local out="$*"
  local rank ncand idx name
  rank=$(printf '%s\n' "$out" | { grep -m1 '^POLICY ' || true; } | sed -n 's/.*rank=\([0-9]*\).*/\1/p')
  ncand=$(printf '%s\n' "$out" | { grep -m1 '^POLICY ' || true; } | sed -n 's/.*rank=[0-9]* of \([0-9]*\).*/\1/p')
  idx=$(printf '%s\n' "$out" | { grep -m1 '^SOLUTION ' || true; } | sed -n 's/.*index=\([0-9-]*\).*/\1/p')
  name=$(printf '%s\n' "$out" | { grep -m1 '^SOLUTION ' || true; } | sed -n 's/.* name=\([^ ]*\).*/\1/p')
  printf '%s\n' "$out" | { grep '^ROWHASH ' || true; } | while read -r _ row h; do
    echo "$shape,$k,$n,$m,$arm,$rank,$ncand,$idx,$row,$h,$name" >> "$OUT"
  done
}

new=0
for entry in "${SHAPES[@]}"; do
  IFS=: read -r name k n <<< "$entry"
  for m in $M_LIST; do
    grep -qxF "$name,$m,policy" "$DONE" && continue
    if [ "$new" -ge "$MAXNEW" ]; then
      echo "reached -n $MAXNEW; handing the GPU lock back" >&2; exit 0
    fi
    new=$((new + 1))
    if out=$("$HARNESS" --m "$m" --k "$k" --n "$n" --rows "$ROWS" --uso 1 --policy 2>/dev/null); then
      emit "$name" "$k" "$n" "$m" policy "$out"
    else
      msg=$(printf '%s\n' "$out" | { grep -m1 '^ERR ' || true; } | cut -c5- | tr ',' ';')
      echo "$name,$k,$n,$m,policy,,,,,,\"refused: $msg\"" >> "$OUT"
    fi
    # The shipped default, same rows, for the side-by-side column.
    if out=$("$HARNESS" --m "$m" --k "$k" --n "$n" --rows "$ROWS" 2>/dev/null); then
      emit "$name" "$k" "$n" "$m" default "$out"
    fi
    echo "  $name M=$m done" >&2
  done
done
echo "policy_table: $new new (shape,M) cells. Table: $OUT" >&2
