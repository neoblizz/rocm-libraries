#!/usr/bin/env bash
# Usage: invariance_sweep.sh -p PLAN.csv -o RESULTS.csv [-r REPEATS] [-s SEED] [-R rows] [-n MAX]
#
# Plan-driven, resumable batch-invariance sweep. Each plan row is one harness invocation:
#
#   exp,m,k,n,solution_index,uso
#
# (header required; solution_index -1 = let the library's heuristic pick; uso -1 = library
# default, 0 = off, 1 = on). Results are appended to RESULTS.csv as:
#
#   exp,m,k,n,requested_index,uso,status,solution_index,row,row_hash,full_hash0,solution_name
#
# with one row per hashed output row (status=ok), or a single status!=ok row carrying the
# harness's refusal message in place of a hash. A plan row whose (exp,m,k,n,requested_index,uso)
# key is already present in RESULTS.csv is SKIPPED, so the sweep can be stopped and restarted
# across GPU-lock hand-offs without losing work (see the spec's GPU etiquette).
#
# -n MAX stops after MAX newly-executed plan rows, so one lock hold stays short (<= ~10 min).
#
# MUST be run through polymorphic-tensile/orchestration/gpu-lock.sh. Does not take the lock itself.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/gpu_busy_check.sh"

export OMP_NUM_THREADS="${OMP_NUM_THREADS:-8}"  # shared box: stay well under the core count
HARNESS="${HARNESS:-$HOME/pt-data/batch-invariance/invariance_harness}"
PLAN=""
OUT=""
REPEATS=1
SEED=1
ROWS="0,1,17,100,1000"
MAXNEW=1000000

while [ $# -gt 0 ]; do
  case "$1" in
    -p) PLAN="$2"; shift 2 ;;
    -o) OUT="$2"; shift 2 ;;
    -r) REPEATS="$2"; shift 2 ;;
    -s) SEED="$2"; shift 2 ;;
    -R) ROWS="$2"; shift 2 ;;
    -n) MAXNEW="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
[ -n "$PLAN" ] && [ -n "$OUT" ] || { echo "need -p PLAN.csv -o RESULTS.csv" >&2; exit 2; }
[ -x "$HARNESS" ] || { echo "harness not built: $HARNESS (run build_invariance_harness.sh)" >&2; exit 1; }

if ! gpu_busy_check; then
  echo "Refusing to start: GPU appears to be in use by another bench/test process." >&2
  exit 1
fi

mkdir -p "$(dirname "$OUT")"
if [ ! -f "$OUT" ]; then
  echo "exp,m,k,n,requested_index,uso,status,solution_index,row,row_hash,full_hash0,solution_name" > "$OUT"
fi

# Keys already done, so a restart is a no-op for them.
DONE_KEYS=$(mktemp); trap 'rm -f "$DONE_KEYS"' EXIT
awk -F, 'NR>1 {print $1","$2","$3","$4","$5","$6}' "$OUT" | sort -u > "$DONE_KEYS"

new=0
skipped=0
while IFS=, read -r exp m k n idx uso; do
  [ "$exp" = "exp" ] && continue
  [ -z "${exp:-}" ] && continue
  key="$exp,$m,$k,$n,$idx,$uso"
  if grep -qxF "$key" "$DONE_KEYS"; then
    skipped=$((skipped + 1))
    continue
  fi
  if [ "$new" -ge "$MAXNEW" ]; then
    echo "reached -n $MAXNEW new rows; stopping so the GPU lock can be handed off" >&2
    break
  fi

  args=(--m "$m" --k "$k" --n "$n" --rows "$ROWS" --repeat "$REPEATS" --seed "$SEED")
  [ "$idx" -ge 0 ] 2>/dev/null && args+=(--solution_index "$idx")
  [ "$uso" -ge 0 ] 2>/dev/null && args+=(--uso "$uso")

  # The harness exits 3 on a refusal (no solution / pinned index invalid / USO refused the
  # launch). That is data, not a failure, so don't let `set -e` kill the sweep.
  out=$("$HARNESS" "${args[@]}" 2>/dev/null) && rc=0 || rc=$?
  new=$((new + 1))

  if [ "$rc" -ne 0 ]; then
    msg=$(printf '%s\n' "$out" | { grep -m1 '^ERR ' || true; } | cut -c5- | tr ',' ';')
    [ -z "$msg" ] && msg="harness exit $rc"
    echo "$key,refused,,,,,\"$msg\"" >> "$OUT"
    echo "  $key -> REFUSED: $msg" >&2
    continue
  fi

  sol=$(printf '%s\n' "$out" | { grep -m1 '^SOLUTION ' || true; })
  sol_idx=$(printf '%s\n' "$sol" | sed -n 's/.*index=\([0-9-]*\).*/\1/p')
  sol_name=$(printf '%s\n' "$sol" | sed -n 's/.* name=\([^ ]*\).*/\1/p')
  full0=$(printf '%s\n' "$out" | { grep -m1 '^FULLHASH 0 ' || true; } | awk '{print $3}')

  # Repeats beyond the first are the run-to-run determinism check; fold a disagreement into the
  # status rather than silently reporting only repeat 0.
  nuniq=$(printf '%s\n' "$out" | { grep '^FULLHASH ' || true; } | awk '{print $3}' | sort -u | wc -l)
  status="ok"
  [ "$nuniq" -gt 1 ] && status="nondeterministic"

  printf '%s\n' "$out" | { grep '^ROWHASH ' || true; } | while read -r _ row h; do
    echo "$key,$status,$sol_idx,$row,$h,$full0,$sol_name" >> "$OUT"
  done
  echo "  $key -> $status sol=$sol_idx full0=$full0" >&2
done < "$PLAN"

echo "sweep: $new new rows executed, $skipped already present. Results: $OUT" >&2
