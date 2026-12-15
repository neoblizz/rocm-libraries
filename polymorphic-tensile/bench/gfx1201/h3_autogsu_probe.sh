#!/usr/bin/env bash
# Usage: h3_autogsu_probe.sh -o OUT.csv [-i "SOLUTION INDICES"] [-s "K:N"] [-m "M list"]
#
# Hypothesis H3, auto-GSU clause. calculateAutoGSU (tensilelite/src/ContractionSolution.cpp:1732)
# computes
#     numWGs    = ceil(freeSizeA/MT0) * ceil(freeSizeB/MT1)        (getNumWorkGroups, :1430)
#     GSULimit1 = max(1, floor(numCUs / numWGs))
#     GSULimit2 = max(1, floor(K / DepthU / 3))
#     gsu       = min(GSULimit2, max(1, GSULimit1))
# and freeSizeB is the token dimension in the TN/PyTorch-linear mapping, so a GlobalSplitU=-1
# ("auto") solution resolves to a DIFFERENT K split at different M. Uniform summation order does
# not exclude it, because GlobalAccumulation=MultipleBuffer is row-uniform within a launch
# (ContractionSolution.cpp:7310-7320).
#
# This probe tests that end to end: it runs pinned auto-GSU solutions across M with
# TENSILE_AUTO_GSU_ALGO set (which makes the library print the resolved value, :1806-1808) and
# records both the printed GSU and the output row hash, so "the GSU changed" and "the bits
# changed" are observed in the same run rather than inferred from each other.
#
# Shapes with a SMALL output dimension are the ones where this fires: numWGs stays under the CU
# count up to a larger M. llama3-8b-kv (K=4096, N=1024) is the designed case.
#
# MUST be run through orchestration/gpu-lock.sh.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/gpu_busy_check.sh"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-8}"
HARNESS="${HARNESS:-$HOME/pt-data/batch-invariance/invariance_harness}"

OUT=""
INDICES=""
SHAPE="4096:1024"
M_LIST="1 16 100 128 512 2048 8192"

while [ $# -gt 0 ]; do
  case "$1" in
    -o) OUT="$2"; shift 2 ;;
    -i) INDICES="$2"; shift 2 ;;
    -s) SHAPE="$2"; shift 2 ;;
    -m) M_LIST="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
[ -n "$OUT" ] && [ -n "$INDICES" ] || { echo "need -o OUT.csv -i \"indices\"" >&2; exit 2; }
IFS=: read -r K N <<< "$SHAPE"
gpu_busy_check || { echo "GPU busy; refusing to start" >&2; exit 1; }

mkdir -p "$(dirname "$OUT")"
[ -f "$OUT" ] || echo "k,n,m,uso,solution_index,resolved_gsu,row0_hash,status,solution_name" > "$OUT"

for idx in $INDICES; do
  for uso in -1 1; do
    for m in $M_LIST; do
      # TENSILE_AUTO_GSU_ALGO makes calculateAutoGSU print the value it resolved; it goes to
      # stdout, interleaved with the harness's own lines, so take the LAST one printed before the
      # hash (the heuristic may call it more than once while ranking).
      out=$(TENSILE_AUTO_GSU_ALGO=1 "$HARNESS" --m "$m" --k "$K" --n "$N" --rows 0 \
            --solution_index "$idx" $( [ "$uso" -ge 0 ] && echo --uso "$uso" ) 2>/dev/null) \
            && rc=0 || rc=$?
      gsu=$(printf '%s\n' "$out" | { grep 'autoGSU is calculated' || true; } | tail -1 | awk '{print $NF}')
      h=$(printf '%s\n' "$out" | { grep -m1 '^ROWHASH 0 ' || true; } | awk '{print $3}')
      name=$(printf '%s\n' "$out" | { grep -m1 '^SOLUTION ' || true; } | sed -n 's/.* name=\([^ ]*\).*/\1/p')
      st=ok
      [ "$rc" -ne 0 ] && st=$(printf '%s\n' "$out" | { grep -m1 '^ERR ' || true; } | cut -c5- | tr ',' ';')
      echo "$K,$N,$m,$uso,$idx,${gsu:-},${h:-},\"$st\",$name" >> "$OUT"
      echo "  idx=$idx uso=$uso M=$m gsu=${gsu:-?} hash=${h:-none}" >&2
    done
  done
done
echo "h3 probe written to $OUT" >&2
