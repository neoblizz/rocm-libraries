#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: uso_r2_gate_pins.sh [--uso 0|1] [--mode col|row]
#
# Session uso-fp8-r2: bitwise gate on EXACTLY the 168 timed pins (data/uso_r2_predictions_gfx1201.csv),
# shipped library, descriptor USO as given (default 0 = shipped behaviour), wide fill, alpha 2^-10,
# 2 repeats, non-finite outputs counted. Tests the committed per-pin prediction `axis_at_risk`
# (the clause can break only on the axis the resolved StaggerUMapping drives, and only if S >= 2).
set -uo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$SCRIPT_DIR/../.."
LOCK="$ROOT/orchestration/gpu-lock.sh"
GATE="${GATE:-$HOME/pt-data/uso-fp8-r2/uso_r2_gate_harness}"
USO=0; MODE=col
while [ $# -gt 0 ]; do
  case "$1" in --uso) USO="$2"; shift 2 ;; --mode) MODE="$2"; shift 2 ;; *) exit 2 ;; esac
done
OUT="$HOME/pt-data/uso-fp8-r2/gatepins"; mkdir -p "$OUT"
python3 -I - "$ROOT/data/uso_r2_predictions_gfx1201.csv" <<'PY' |
import csv, sys
for r in csv.DictReader(open(sys.argv[1])):
    a, rest = r["stratum"].split("/"); b, d = rest.split("->")
    print(r["shape"], r["K"], r["N_out"], r["tokens"], a, b, d, r["pin"])
PY
while read -r name K NOUT T A B D PIN; do
  g="$OUT/gate_${MODE}_uso${USO}_${A}_${B}_${D}_${name}_t${T}.txt"
  [ -s "$g" ] && grep -q '^SUMMARY' "$g" && continue
  echo "# pin=$PIN" > "$g"
  "$LOCK" -w 7200 "$GATE" "$NOUT" "$K" "$T" --mode "$MODE" --a-type "$A" --b-type "$B" --d-type "$D" \
    --layout TN --uso "$USO" --solution "$PIN" --fill wide --alpha 0.0009765625 --repeat 2 >> "$g" 2>"$g.err"
  echo "$(basename "$g"): $(grep '^SUMMARY' "$g" | sed 's/.*ran=/ran=/')"
done
