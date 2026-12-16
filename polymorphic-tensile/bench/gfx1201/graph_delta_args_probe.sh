#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: graph_delta_args_probe.sh [-o CSV] [-m "token counts"]
#
# Reports the EXACT runtime-argument values every arm of the graph-delta A/B actually launches
# with, as the orchestrator steering of 2026-12-15 ~22:45 requires, rather than inferring them
# from the env vars that were set.
#
# `TENSILE_DB=0x40` dumps the kernel arguments (Debug.cpp:72-75) and `0x8000` prints the winning
# kernel name (Debug.cpp:102-105).  internalArg0 carries the stagger triple
# (ContractionSolution.hpp:899-906, packed at ContractionSolution.cpp:2066-2082):
#
#     internalArg0 bits [23:16] = StaggerU
#                       [28:24] = StaggerUStrideShift
#                       [31:29] = StaggerUMapping
#
# Arms: base, map0, map1, su0 (all with the USO descriptor attribute OFF) and uso1 (the attribute
# ON, no env).  The uso1 row is the one that shows the incumbent clamp in action: it must come
# back StaggerU=0, mapping=0, shift=0 whatever the solution shipped, which is exactly why the
# one-axis proposal in notes/graph-delta.md section 7 needs a NEW mode value and cannot be
# obtained by setting the existing attribute.
#
# MUST be run through orchestration/gpu-lock.sh.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BENCH_BIN="${BENCH_BIN:-$HOME/pt-build/gfx1201/release/clients/hipblaslt-bench}"
CSV="${CSV:-$HOME/pt-data/graph-delta/graph_delta_args.csv}"
RAW="${RAW:-$HOME/pt-data/graph-delta/graph_delta_args.raw.log}"
TOKENS_SET="128 512"
DTYPE="${DTYPE:-f16_r}"

while [ $# -gt 0 ]; do
  case "$1" in
    -o) CSV="$2"; shift 2 ;;
    -m) TOKENS_SET="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

# shellcheck source=/dev/null
source "$SCRIPT_DIR/gpu_busy_check.sh"
gpu_busy_check || { echo "GPU busy, refusing to start" >&2; exit 1; }
[ -x "$BENCH_BIN" ] || { echo "hipblaslt-bench not found at $BENCH_BIN" >&2; exit 1; }

SHAPES=(
  "llama3-8b-q:4096:4096"
  "llama3-8b-kv:4096:1024"
  "llama3-8b-gateup:4096:14336"
  "llama3-70b-q:8192:8192"
)

mkdir -p "$(dirname "$CSV")"
: > "$RAW"
echo "shape,K,N_out,tokens,arm,uso_flag,internalArg0,StaggerU,strideShift,StaggerUMapping,kernel" > "$CSV"

for shape in "${SHAPES[@]}"; do
  IFS=: read -r name K NOUT <<< "$shape"
  for tokens in $TOKENS_SET; do
    for arm in base map0 map1 su0 uso1; do
      envv=(); uso=off
      case "$arm" in
        base) ;;
        map0) envv=(TENSILE_FIXED_STAGGERU_MAPPING=0) ;;
        map1) envv=(TENSILE_FIXED_STAGGERU_MAPPING=1) ;;
        su0)  envv=(TENSILE_FIXED_STAGGERU=0) ;;
        uso1) uso=on ;;
      esac
      out=$(env "${envv[@]}" TENSILE_DB=0x8040 "$BENCH_BIN" \
              -m "$NOUT" -n "$tokens" -k "$K" --transA T --transB N \
              --precision "$DTYPE" --compute_type f32_r \
              --uniform_summation_order "$uso" \
              --iters 2 --cold_iters 1 2>&1) || true
      echo "=== $name t=$tokens $arm ===" >> "$RAW"
      echo "$out" >> "$RAW"
      python3 -I -c '
import re, sys
txt = sys.stdin.read()
m = re.findall(r"internalArg0[^0-9a-fA-FxX]*((?:0[xX])?[0-9a-fA-F]+)", txt)
kn = re.findall(r"(Cijk_\S+)", txt)
if m:
    v = int(m[-1], 16) if m[-1].lower().startswith("0x") else int(m[-1])
    su = (v >> 16) & 0xFF
    sh = (v >> 24) & 0x1F
    sm = (v >> 29) & 0x7
    print(f"0x{v:08x},{su},{sh},{sm},{kn[-1] if kn else ''}")
else:
    print(f",,,,{kn[-1] if kn else ''}")
' <<< "$out" | while IFS= read -r parsed; do
        echo "$name,$K,$NOUT,$tokens,$arm,$uso,$parsed" >> "$CSV"
        echo "  $name t=$tokens $arm uso=$uso -> $parsed"
      done
    done
  done
done
echo "Done. CSV: $CSV   raw: $RAW"
