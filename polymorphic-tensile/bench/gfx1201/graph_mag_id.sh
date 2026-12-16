#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: graph_mag_id.sh --phase probe|time [--rep 0|1] [--cells "id ..."] [--max-cells N]
#                        [--rounds 15] [--raw DIR] [--set FILE] [--busy-wait-s 900]
#                        [--void-incomplete]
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
#
# Driver v2 (tag graph_mag_id.sh/2; adopted after codex-review-3 R4 and before any timing file
# was parsed; the v1 timing files were set aside unparsed):
#   * Each cell is ONE gpu-lock acquisition. Inside the hold, the busy check polls every 15 s for
#     up to --busy-wait-s and REFUSES the cell (exit 75, nothing measured, driver stops) if a
#     GPU benchmark that does not hold the lock is still running (WSL: rocm-smi cannot report use).
#   * Inside the hold, a PROV line binds the run to sha256 (16 hex) of the harness binary, the
#     libhipblaslt and libtensilelite-host it loads (ldd) and the device-library tree it resolves
#     (<build>/Tensile/library; HIPBLASLT_TENSILE_LIBPATH must be unset).
#   * --phase time runs a configuration probe (TENSILE_DB=0x40 --probe, file *.probe.txt) and then
#     the timing process in the same hold; tools/graph_mag_id.py requires the probe to match the
#     frozen probe row, so the timed launch packet is the one the frozen prediction priced.
#   * Every harness exit status is appended as the file's last line "EXIT <rc>". A lock timeout
#     or a busy refusal stops the driver; a harness failure is kept as a failed cell (never
#     retried) and makes the driver exit 1 at the end.
#   * Resume skips a cell only if its files are terminal for THIS invocation: identical header
#     (cell, shape, dims, types, phase, rep, rounds, driver tag), last line EXIT, and for EXIT 0
#     a DONE line plus exactly rounds*8 BLK lines (time). Any other existing file stops the driver;
#     --void-incomplete renames such files to <file>.void-<epoch> (never parsed) and re-runs them.
set -uo pipefail
DRIVER_TAG="graph_mag_id.sh/2"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
LOCK="$PT_DIR/orchestration/gpu-lock.sh"
HARNESS="${HARNESS:-$HOME/pt-data/graph-mag/uso_timing_harness}"
RAW="$HOME/pt-data/graph-mag/raw2"
SET="$PT_DIR/data/graph_mag_idset_gfx1201.csv"
PHASE=""; REP=0; CELLS=""; MAXC=0; ROUNDS=15; BUSYW=900; VOID=0
while [ $# -gt 0 ]; do
  case "$1" in
    --phase) PHASE="$2"; shift 2 ;;
    --rep) REP="$2"; shift 2 ;;
    --cells) CELLS="$2"; shift 2 ;;
    --max-cells) MAXC="$2"; shift 2 ;;
    --rounds) ROUNDS="$2"; shift 2 ;;
    --raw) RAW="$2"; shift 2 ;;
    --set) SET="$2"; shift 2 ;;
    --busy-wait-s) BUSYW="$2"; shift 2 ;;
    --void-incomplete) VOID=1; shift ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
case "$PHASE" in probe|time) ;; *) echo "--phase probe|time required" >&2; exit 2 ;; esac
case "$REP" in 0|1) ;; *) echo "--rep 0|1" >&2; exit 2 ;; esac
[[ "$ROUNDS" =~ ^[1-9][0-9]*$ ]] || { echo "--rounds must be a positive integer" >&2; exit 2; }
[[ "$BUSYW" =~ ^[0-9]+$ ]] || { echo "--busy-wait-s must be a non-negative integer" >&2; exit 2; }
[ -x "$HARNESS" ] || { echo "harness not built: $HARNESS" >&2; exit 2; }
[ -z "${HIPBLASLT_TENSILE_LIBPATH:-}" ] || { echo "unset HIPBLASLT_TENSILE_LIBPATH (provenance)" >&2; exit 2; }
[ -s "$SET" ] || { echo "identification set missing: $SET" >&2; exit 2; }
mkdir -p "$RAW"

# ---- runs under the GPU lock --------------------------------------------------------------
cellrun() {
  local out="$1" phase="$2" M="$3" N="$4" K="$5" A="$6" B="$7" D="$8" rounds="$9" bw="${10}"
  local harness="${11}" t0=$SECONDS b rc hb tl tlib pf
  while :; do
    b="$(pgrep -a -x 'hipblaslt-bench|hipblaslt-test|rowcol_equivale|uso_r2_gate_har|uso_timing_harn' \
         | tr '\n' ';' || true)"
    [ -z "$b" ] && break
    if [ $((SECONDS - t0)) -ge "$bw" ]; then
      echo "BUSY refused waited_s=$((SECONDS - t0)) procs=$b" >> "$out"; echo "EXIT 75" >> "$out"
      return 75
    fi
    sleep 15
  done
  echo "BUSY none waited_s=$((SECONDS - t0))" >> "$out"
  hb="$(ldd "$harness" | awk '/libhipblaslt\.so/{print $3; exit}')"
  tl="$(ldd "$harness" | awk '/libtensilelite-host\.so/{print $3; exit}')"
  tlib="$(dirname "$(dirname "$(readlink -f "$hb")")")/Tensile/library"
  if [ ! -f "$hb" ] || [ ! -f "$tl" ] || [ ! -d "$tlib" ]; then
    echo "PROV unresolved hb=$hb tl=$tl tlib=$tlib" >> "$out"; echo "EXIT 76" >> "$out"; return 76
  fi
  echo "PROV harness=$(sha256sum "$harness" | cut -c1-16) hipblaslt=$(sha256sum "$(readlink -f "$hb")" | cut -c1-16) tlhost=$(sha256sum "$(readlink -f "$tl")" | cut -c1-16) devlib=$(cd "$tlib" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-16)" >> "$out"
  if [ "$phase" = probe ]; then
    TENSILE_DB=0x40 "$harness" "$M" "$K" "$N" --a-type "$A" --b-type "$B" --d-type "$D" \
        --layout TN --mt-n-min 1073741824 --probe >> "$out" 2>&1
    rc=$?; echo "EXIT $rc" >> "$out"; return $rc
  fi
  pf="${out%.txt}.probe.txt"
  { head -1 "$out"; grep '^PROV ' "$out"; } > "$pf"
  TENSILE_DB=0x40 "$harness" "$M" "$K" "$N" --a-type "$A" --b-type "$B" --d-type "$D" \
      --layout TN --mt-n-min 1073741824 --probe >> "$pf" 2>&1
  rc=$?; echo "EXIT $rc" >> "$pf"
  if [ "$rc" -ne 0 ]; then echo "PROBE_FAILED rc=$rc" >> "$out"; echo "EXIT $rc" >> "$out"; return "$rc"; fi
  "$harness" "$M" "$K" "$N" --a-type "$A" --b-type "$B" --d-type "$D" \
      --layout TN --mt-n-min 1073741824 --rounds "$rounds" >> "$out" 2>"$out.err"
  rc=$?; echo "EXIT $rc" >> "$out"; return $rc
}
export -f cellrun

# terminal(): 0 = terminal file for this invocation (skip), 1 = absent, 2 = present but not terminal
terminal() {
  local f="$1" hdr="$2" last pf
  [ -e "$f" ] || return 1
  [ "$(head -1 "$f" | sed 's/ ts=.*//')" = "$hdr" ] || return 2
  last="$(tail -1 "$f")"
  case "$last" in "EXIT 0") ;; "EXIT 75"|"EXIT 76") return 2 ;; EXIT\ [0-9]*) return 0 ;; *) return 2 ;; esac
  grep -qx 'DONE' "$f" || return 2
  if [ "$PHASE" = time ]; then
    [ "$(grep -c '^BLK ' "$f")" -eq $((ROUNDS * 8)) ] || return 2
    pf="${f%.txt}.probe.txt"
    [ -s "$pf" ] && [ "$(tail -1 "$pf")" = "EXIT 0" ] && grep -qx 'DONE' "$pf" || return 2
  fi
  return 0
}

mapfile -t LINES < <(tail -n +2 "$SET")
if [ "$PHASE" = time ] && [ "$REP" = 1 ]; then
  mapfile -t LINES < <(printf '%s\n' "${LINES[@]}" | tac)
fi
n=0; fails=0
for line in "${LINES[@]}"; do
  IFS=, read -r cid shape M N K batch A B D rest <<< "$line"
  if [ -n "$CELLS" ] && ! echo " $CELLS " | grep -q " $cid "; then continue; fi
  if [ "$PHASE" = probe ]; then out="$RAW/probe_${cid}.txt"; else out="$RAW/time_${cid}_rep${REP}.txt"; fi
  hdr="# cell=$cid shape=$shape M=$M N=$N K=$K a=$A b=$B d=$D phase=$PHASE rep=$REP rounds=$ROUNDS driver=$DRIVER_TAG"
  terminal "$out" "$hdr"; st=$?
  [ "$st" -eq 0 ] && continue
  if [ "$st" -eq 2 ]; then
    if [ "$VOID" -eq 1 ]; then
      ts=$(date +%s)
      for f in "$out" "$out.err" "${out%.txt}.probe.txt"; do [ -e "$f" ] && mv "$f" "$f.void-$ts"; done
      echo "[void] $cid rep$REP: non-terminal file set aside as *.void-$ts"
    else
      echo "REFUSE $out exists but is not terminal for $DRIVER_TAG with these arguments (--void-incomplete)" >&2
      exit 1
    fi
  fi
  if [ "$MAXC" -gt 0 ] && [ "$n" -ge "$MAXC" ]; then echo "[stop] --max-cells $MAXC reached"; break; fi
  echo "$hdr ts=$(date -Is)" > "$out"
  "$LOCK" -w 7200 bash -c 'cellrun "$@"' _ "$out" "$PHASE" "$M" "$N" "$K" "$A" "$B" "$D" \
      "$ROUNDS" "$BUSYW" "$HARNESS"
  rc=$?
  n=$((n + 1))
  last="$(tail -1 "$out")"
  if [ "$last" != "EXIT $rc" ]; then
    echo "ABORT $cid rep$REP: lock/wrapper failure rc=$rc (last line: ${last:0:40})" >&2; exit 1
  fi
  if [ "$rc" -eq 75 ] || [ "$rc" -eq 76 ]; then
    echo "ABORT $cid rep$REP: $(grep -m1 '^BUSY\|^PROV' "$out" | tail -1 | cut -c1-160)" >&2; exit 1
  fi
  if [ "$rc" -ne 0 ]; then
    fails=$((fails + 1)); echo "FAIL $cid rep$REP: harness exit $rc (kept as a failed cell, not retried)"
    continue
  fi
  terminal "$out" "$hdr" || { echo "ABORT $cid rep$REP: EXIT 0 but frame incomplete" >&2; exit 1; }
  echo "$cid rep$REP: idx=$(grep -m1 '^PIN' "$out" | sed 's/^PIN idx=\([0-9]*\).*/\1/') blk=$(grep -c '^BLK ' "$out") EXIT 0"
done
echo "phase=$PHASE rep=$REP: $n cells run this invocation, $fails failed"
[ "$fails" -eq 0 ]
