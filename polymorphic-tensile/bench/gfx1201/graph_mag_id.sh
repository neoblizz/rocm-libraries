#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: graph_mag_id.sh --phase probe|time [--rep 0|1] [--cells "id ..."] [--max-cells N]
#                        [--rounds 15] [--raw DIR] [--set data/graph_mag_idset_gfx1201.csv]
#
# Session graph-mag, deliverable 1: stagger removal (USO=1 on the matmul descriptor, the
# su_removal family's add_node(USO,mode=1)) on the predeclared DISJOINT identification set
# (tools/graph_mag_design.py), with the in-process, solution-pinned ABBA harness of session
# uso-fp8-r2 (bench/gfx1201/uso_timing_harness.cpp, built by build_uso_timing_harness.sh into
# ~/pt-data/graph-mag/).
#
#   --phase probe : TENSILE_DB=0x40, one validated OFF launch and one ON launch per cell; records
#                   the pinned incumbent (heuristic top-1 under the OFF descriptor), its kernel
#                   name and the resolved launch arguments (stagger triple, WGM, occupancy, GSU,
#                   grid). Configuration only, no timing: the graph's frozen predictions are
#                   computed from these files (tools/graph_mag_id.py freeze) BEFORE --phase time.
#   --phase time  : 15 ABBA rounds (OFF ON POL NUL NUL POL ON OFF) per process; --mt-n-min 2^30
#                   makes POL = OFF, so POL and NUL are both null arms. Two independent processes
#                   per cell: --rep 0 walks the set in file order, --rep 1 in reverse order.
# Each cell is ONE gpu-lock acquisition (orchestration/gpu-lock.sh), so other sessions interleave.
# Resumable: a cell whose raw file ends in DONE is skipped. Refuses to start if another local
# GPU benchmark process is running (WSL: rocm-smi cannot report use; see notes/baseline-gfx1201.md).
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
LOCK="$PT_DIR/orchestration/gpu-lock.sh"
HARNESS="${HARNESS:-$HOME/pt-data/graph-mag/uso_timing_harness}"
RAW="$HOME/pt-data/graph-mag/raw"
SET="$PT_DIR/data/graph_mag_idset_gfx1201.csv"
PHASE=""; REP=0; CELLS=""; MAXC=0; ROUNDS=15
while [ $# -gt 0 ]; do
  case "$1" in
    --phase) PHASE="$2"; shift 2 ;;
    --rep) REP="$2"; shift 2 ;;
    --cells) CELLS="$2"; shift 2 ;;
    --max-cells) MAXC="$2"; shift 2 ;;
    --rounds) ROUNDS="$2"; shift 2 ;;
    --raw) RAW="$2"; shift 2 ;;
    --set) SET="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
case "$PHASE" in probe|time) ;; *) echo "--phase probe|time required" >&2; exit 2 ;; esac
case "$REP" in 0|1) ;; *) echo "--rep 0|1" >&2; exit 2 ;; esac
[ -x "$HARNESS" ] || { echo "harness not built: $HARNESS" >&2; exit 2; }
mkdir -p "$RAW"

busy() { pgrep -a -x 'hipblaslt-bench|hipblaslt-test|rowcol_equivale|uso_r2_gate_har|uso_timing_harn' \
           | grep -v "^$$ " || true; }

mapfile -t LINES < <(tail -n +2 "$SET")
if [ "$PHASE" = time ] && [ "$REP" = 1 ]; then
  mapfile -t LINES < <(printf '%s\n' "${LINES[@]}" | tac)
fi
n=0
for line in "${LINES[@]}"; do
  IFS=, read -r cid shape M N K batch A B D rest <<< "$line"
  if [ -n "$CELLS" ] && ! echo " $CELLS " | grep -q " $cid "; then continue; fi
  if [ "$PHASE" = probe ]; then out="$RAW/probe_${cid}.txt"; else out="$RAW/time_${cid}_rep${REP}.txt"; fi
  if [ -s "$out" ] && tail -1 "$out" | grep -q '^DONE'; then continue; fi
  if [ "$MAXC" -gt 0 ] && [ "$n" -ge "$MAXC" ]; then echo "[stop] --max-cells $MAXC reached"; break; fi
  b="$(busy)"
  if [ -n "$b" ]; then echo "[wait] another GPU benchmark is running: $b" >&2; sleep 20; fi
  echo "# cell=$cid shape=$shape M=$M N=$N K=$K a=$A b=$B d=$D phase=$PHASE rep=$REP rounds=$ROUNDS ts=$(date -Is)" > "$out"
  if [ "$PHASE" = probe ]; then
    TENSILE_DB=0x40 "$LOCK" -w 7200 "$HARNESS" "$M" "$K" "$N" --a-type "$A" --b-type "$B" \
        --d-type "$D" --layout TN --mt-n-min 1073741824 --probe >> "$out" 2>&1
  else
    "$LOCK" -w 7200 "$HARNESS" "$M" "$K" "$N" --a-type "$A" --b-type "$B" --d-type "$D" \
        --layout TN --mt-n-min 1073741824 --rounds "$ROUNDS" >> "$out" 2>"$out.err"
  fi
  n=$((n + 1))
  echo "$cid rep$REP: $(grep -m1 '^PIN' "$out" | cut -c1-24) $(grep -c '^BLK' "$out") blocks $(tail -1 "$out" | cut -c1-30)"
done
echo "phase=$PHASE rep=$REP: $n cells run this invocation"
