#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: uso_col_parity_inproc.sh [-c CELLS_CSV] [-R ROUNDS] [-n REPS] [-o OUTDIR] [--phase probe|time|both]
#
# Session uso-col-parity: IN-PROCESS timing of edit E1 (notes/uso-col-parity.md section 4), the
# method of notes/uso-fp8-r2.md (bench/gfx1201/uso_timing_harness.cpp): arms OFF (uso 0), ON (uso 1),
# X (uso 2) and NUL (a second uso-0 descriptor) interleaved inside ONE process, per round the
# palindrome OFF ON X NUL NUL X ON OFF. The harness prints the uso-2 arm as COL whatever library runs.
#
# Each cell runs under two host libraries (same device code objects):
#   e1  : this branch (uso 2 = edit E1)             LD_LIBRARY_PATH=$NEWLIB
#   col : the merged library copied before E1      LD_LIBRARY_PATH=$COLLIB
# so E1/OFF and COL/OFF are each within-process ratios against the same OFF launch, and E1/COL is the
# ratio of the two. uso 0 and uso 1 are untouched by E1, so ON/OFF and NUL/OFF of the two libraries
# form a cross-library A/A (tools/uso_col_parity.py inproc).
#
#   probe : TENSILE_DB=0x8040 --probe: one OFF, ON and uso-2 launch each, behind PROBE_* markers, so
#           the reducer reads every arm's internalArg0 and kernel name. Once per (cell, library).
#   time  : --rounds ROUNDS; REPS processes per (cell, library), library order alternating per rep
#           and per cell. One gpu-lock acquisition per process (short batches).
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$SCRIPT_DIR/../.."
LOCK="$ROOT/orchestration/gpu-lock.sh"
CELLS="$SCRIPT_DIR/results/uso_col_parity_cells_gfx1201.csv"
BUILD="${BUILD:-$HOME/pt-build/uso-col-parity/release}"
NEWLIB="${NEWLIB:-$BUILD/library:$BUILD/tensilelite}"
COLLIB="${COLLIB:-$HOME/pt-data/uso-col-parity/colsnap/library}"
TIMER="${TIMER:-$HOME/pt-data/uso-fp8-r2/uso_timing_harness_col}"
OUT="$HOME/pt-data/uso-col-parity/inproc"
ROUNDS=15; REPS=3; PHASE=both
while [ $# -gt 0 ]; do
  case "$1" in
    -c) CELLS="$2"; shift 2 ;;
    -R) ROUNDS="$2"; shift 2 ;;
    -n) REPS="$2"; shift 2 ;;
    -o) OUT="$2"; shift 2 ;;
    --phase) PHASE="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
mkdir -p "$OUT"
cp "$CELLS" "$OUT/cells.csv"
ty() { echo "${1%_r}"; }
lib_of() { if [ "$1" = e1 ]; then echo "$NEWLIB"; else echo "$COLLIB"; fi; }

ci=0
tail -n +2 "$CELLS" | while IFS=, read -r name a b d nout tokens k si; do
  sol=(); [ "$si" != "-1" ] && sol=(--solution "$si")
  common=("$nout" "$k" "$tokens" --a-type "$(ty "$a")" --b-type "$(ty "$b")" --d-type "$(ty "$d")" --arm2-uso 2)
  hdr="# cell=$name M=$nout K=$k N=$tokens a=$(ty "$a") b=$(ty "$b") d=$(ty "$d") solution=$si rounds=$ROUNDS"
  if [ "$PHASE" != time ]; then
    for lib in e1 col; do
      p="$OUT/probe_${name}_${lib}.txt"
      [ -s "$p" ] && tail -1 "$p" | grep -q '^DONE' && continue
      echo "$hdr lib=$lib phase=probe" > "$p"
      LD_LIBRARY_PATH="$(lib_of "$lib")" TENSILE_DB=0x8040 "$LOCK" -w 3600 "$TIMER" "${common[@]}" "${sol[@]}" \
        --probe >> "$p" 2>"$p.err"
      echo "$(basename "$p"): $(grep -c 'internalArgs:' "$p") arg dumps, $(tail -1 "$p")"
    done
  fi
  if [ "$PHASE" != probe ]; then
    for rep in $(seq 1 "$REPS"); do
      if [ $(( (ci + rep) % 2 )) -eq 0 ]; then order="e1 col"; else order="col e1"; fi
      for lib in $order; do
        t="$OUT/time_${name}_${lib}_r${rep}.txt"
        [ -s "$t" ] && tail -1 "$t" | grep -q '^DONE' && continue
        echo "$hdr lib=$lib rep=$rep phase=time" > "$t"
        LD_LIBRARY_PATH="$(lib_of "$lib")" "$LOCK" -w 3600 "$TIMER" "${common[@]}" "${sol[@]}" \
          --rounds "$ROUNDS" >> "$t" 2>"$t.err"
        echo "$(basename "$t"): $(grep -c '^BLK' "$t") blocks, $(tail -1 "$t")"
      done
    done
  fi
  ci=$((ci + 1))
done
