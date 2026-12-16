#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: uso_r2_colmode.sh [--colmode-lib DIR] [-R ROUNDS] [--phase gate|time|both]
#
# Session uso-fp8-r2, Task 4: price the column-only USO mode of pt/uso-column-mode (descriptor
# value 2: keep StaggerU, pin StaggerUMapping = 0) on the fp8 strata, against the predictions
# committed beforehand (data/uso_r2_predictions_gfx1201.csv, column pred_colmode_pct, P6 in
# notes/uso-fp8-r2.md). Runs against that branch's libhipblaslt via LD_LIBRARY_PATH (host-only
# change; same device code objects). Cells: every mapping-1 cell (where the mode changes the
# launch) + the 7 f8/f8 t=128 cells as mapping-0 controls (launch identical to OFF, predicted 0).
#
#   gate : uso_r2_gate_harness --solution <pinned idx> --uso 2, column AND row clause, wide fill,
#          alpha 2^-10 (as timed; keeps f16 D finite), 3 repeats, NONFINITE counted (bitwise column gate on exactly the timed solution; row status recorded).
#   time : uso_timing_harness --arm2-uso 2 (arms OFF ON COL NUL, ABBA, in-process).
# One gpu-lock acquisition per invocation.
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$SCRIPT_DIR/../.."
LOCK="$ROOT/orchestration/gpu-lock.sh"
CMLIB="$HOME/pt-build/uso-column-mode/release/library"
TIMER="${TIMER:-$HOME/pt-data/uso-fp8-r2/uso_timing_harness_col}"
GATE="${GATE:-$HOME/pt-data/uso-fp8-r2/uso_r2_gate_harness}"   # alpha + NONFINITE variant
OUT="$HOME/pt-data/uso-fp8-r2/colmode"
ROUNDS=15; PHASE=both
while [ $# -gt 0 ]; do
  case "$1" in
    --colmode-lib) CMLIB="$2"; shift 2 ;;
    -R) ROUNDS="$2"; shift 2 ;;
    --phase) PHASE="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
mkdir -p "$OUT"
python3 -I - "$ROOT/data/uso_r2_predictions_gfx1201.csv" <<'PY' > "$OUT/cells.txt"
import csv, sys
for r in csv.DictReader(open(sys.argv[1])):
    a, rest = r["stratum"].split("/"); b, d = rest.split("->")
    if r["map_OFF"] == "1" or (r["stratum"] == "f8/f8->f32" and r["tokens"] == "128"):
        print(r["shape"], r["K"], r["N_out"], r["tokens"], a, b, d, r["pin"])
PY
while read -r name K NOUT T A B D PIN; do
  tag="${A}_${B}_${D}_${name}_t${T}"
  if [ "$PHASE" != time ]; then
    for mode in col row; do
      g="$OUT/gate_${mode}_${tag}.txt"
      [ -s "$g" ] && grep -q '^SUMMARY' "$g" && continue
      echo "# pin=$PIN" > "$g"
      LD_LIBRARY_PATH="$CMLIB" "$LOCK" -w 7200 "$GATE" "$NOUT" "$K" "$T" --mode "$mode" --a-type "$A" \
        --b-type "$B" --d-type "$D" --layout TN --uso 2 --solution "$PIN" --fill wide \
        --alpha 0.0009765625 --repeat 3 >> "$g" 2>"$g.err"
      echo "$(basename "$g"): $(grep '^SUMMARY' "$g" | sed 's/.*ran=/ran=/')"
    done
  fi
  if [ "$PHASE" != gate ]; then
    t="$OUT/time_${tag}.txt"
    if [ -s "$t" ] && tail -1 "$t" | grep -q DONE; then continue; fi
    echo "# shape=$name K=$K N_out=$NOUT tokens=$T a=$A b=$B d=$D pol=1 colmode=2 pin=$PIN" > "$t"
    LD_LIBRARY_PATH="$CMLIB" "$LOCK" -w 7200 "$TIMER" "$NOUT" "$K" "$T" --a-type "$A" --b-type "$B" \
      --d-type "$D" --arm2-uso 2 --solution "$PIN" --rounds "$ROUNDS" >> "$t" 2>"$t.err"
    echo "$(basename "$t"): $(grep -c '^BLK' "$t") blocks $(tail -1 "$t")"
  fi
done < "$OUT/cells.txt"
