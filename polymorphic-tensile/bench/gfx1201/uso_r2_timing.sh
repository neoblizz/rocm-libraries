#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: uso_r2_timing.sh --phase probe|time [-t "a:b:d ..."] [-m "tokens ..."] [-s "name ..."]
#                         [-R ROUNDS] [--mt-n-min 16] [-r RAWDIR]
#
# Session uso-fp8-r2, Tasks 1-2. Drives bench/gfx1201/uso_timing_harness.cpp over the LLM
# projection shapes of round 1 (bench/gfx1201/uso_policy_ab.sh) x token bands x dtype strata.
#
#   --phase probe : one validated launch per arm with TENSILE_DB=0x40, recording the pinned
#                   solution and the RESOLVED stagger triple (StaggerU, stride shift, mapping)
#                   OFF and ON. No timing. These are the graph inputs for the predictions, which
#                   are computed (tools/uso_r2_predict.py) and committed BEFORE --phase time.
#   --phase time  : the in-process ABBA timing (OFF ON POL NUL NUL POL ON OFF) x ROUNDS.
#
# POL is the column policy of round 1 (tokens > MT_N_min => on), delivered per GEMM through
# its own matmul descriptor. Each cell is one gpu-lock acquisition (orchestration/gpu-lock.sh).
# Resumable: a cell whose raw file ends in DONE is skipped.
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCK="$SCRIPT_DIR/../../orchestration/gpu-lock.sh"
HARNESS="${HARNESS:-$HOME/pt-data/uso-fp8-r2/uso_timing_harness}"
RAWDIR="$HOME/pt-data/uso-fp8-r2/timing"
PHASE=""
TYPES="f16:f16:f16 f8:f8:f32 bf8:bf8:f32 f8:bf8:f32"
TOKENS="16 64 128 512 2048 8192"
ROUNDS=15
MT_N_MIN=16
NAMES=""
while [ $# -gt 0 ]; do
  case "$1" in
    --phase) PHASE="$2"; shift 2 ;;
    -t) TYPES="$2"; shift 2 ;;
    -m) TOKENS="$2"; shift 2 ;;
    -s) NAMES="$2"; shift 2 ;;
    -R) ROUNDS="$2"; shift 2 ;;
    --mt-n-min) MT_N_MIN="$2"; shift 2 ;;
    -r) RAWDIR="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
case "$PHASE" in probe|time) ;; *) echo "--phase probe|time required" >&2; exit 2 ;; esac
SHAPES=(
  "llama3-8b-q:4096:4096"
  "llama3-8b-kv:4096:1024"
  "llama3-8b-gateup:4096:14336"
  "llama3-8b-down:14336:4096"
  "llama3-70b-q:8192:8192"
  "qwen2.5-7b-gateup:3584:18944"
  "qwen2.5-7b-down:18944:3584"
)
mkdir -p "$RAWDIR"
for tset in $TYPES; do
  IFS=: read -r A B D <<< "$tset"
  for shape in "${SHAPES[@]}"; do
    IFS=: read -r name K NOUT <<< "$shape"
    if [ -n "$NAMES" ] && ! echo " $NAMES " | grep -q " $name "; then continue; fi
    for T in $TOKENS; do
      POL=0; [ "$T" -gt "$MT_N_MIN" ] && POL=1
      out="$RAWDIR/${PHASE}_${A}_${B}_${D}_${name}_t${T}.txt"
      if [ -s "$out" ] && tail -1 "$out" | grep -q DONE; then continue; fi
      echo "# shape=$name K=$K N_out=$NOUT tokens=$T a=$A b=$B d=$D pol=$POL mt_n_min=$MT_N_MIN" > "$out"
      if [ "$PHASE" = probe ]; then
        TENSILE_DB=0x40 "$LOCK" -w 7200 "$HARNESS" "$NOUT" "$K" "$T" --a-type "$A" --b-type "$B" \
            --d-type "$D" --mt-n-min "$MT_N_MIN" --probe >> "$out" 2>&1
      else
        "$LOCK" -w 7200 "$HARNESS" "$NOUT" "$K" "$T" --a-type "$A" --b-type "$B" --d-type "$D" \
            --mt-n-min "$MT_N_MIN" --rounds "$ROUNDS" >> "$out" 2>"$out.err"
      fi
      echo "$(basename "$out"): $(grep -m1 '^HEUR' "$out") $(grep -c '^BLK' "$out") blocks $(tail -1 "$out" | cut -c1-40)"
    done
  done
done
