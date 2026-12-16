#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: graph_mag_split.sh --phase probe|time [--rep R] [--cells "id ..."] [--raw DIR]
#                           [--set FILE] [--busy-wait-s 900] [--void-incomplete]
#
# Session graph-mag, deliverable 4 (option-B reduction tier; notes/graph-mag.md section 5):
# option B = USO=1 plus a RUNTIME split-K (GemmTuning splitK, hipblaslt-bench --splitk G with
# --api_method cpp) on each problem's own incumbent (the heuristic top-1 under USO=0, pinned by
# index for every arm), on the predeclared disjoint split set (tools/graph_mag_split.py design).
#
#   --phase probe : configuration only, no timing. Per cell, in ONE gpu-lock hold: the heuristic
#                   top-1 under USO=0 (the pin), then per arm one TENSILE_DB=0x8040 launch dump
#                   (GEMM and PostGSU kernels, internal args, grid) and one --verify_strict run
#                   (CPU reference). The frozen predictions (graph_mag_split.py freeze) are
#                   computed from these files BEFORE --phase time.
#   --phase time  : per cell and repeat, in ONE gpu-lock hold, 12 hipblaslt-bench calls (adaptive
#                   timing, 150 ms target, 800 ms cap) in the mirrored order
#                   base uso1 s2 s4 s8 s8 s4 s2 uso1 base nA nB  (nA, nB = base: the null pair).
# Arms: base (USO 0), uso1 (USO 1), sG (USO 1, --splitk G), all --algo_method index on the pin.
#
# Fail closed, as graph_mag_id.sh/2: busy check inside the lock hold (refuse after --busy-wait-s:
# exit 75); a PROV line binds the bench binary, libhipblaslt, libtensilelite-host and the device
# library tree (HIPBLASLT_TENSILE_LIBPATH must be unset; exit 76 if unresolved); every call's exit
# status is recorded ("RC n") and the file ends "EXIT n"; resume skips only files that are
# terminal for THIS invocation (same header, EXIT 0, DONE, the full slot count); anything else
# stops the driver unless --void-incomplete (renamed *.void-<epoch>, never parsed).
# MUST be run from a shell that is not already holding orchestration/gpu-lock.sh.
set -uo pipefail
DRIVER_TAG="graph_mag_split.sh/1"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
LOCK="$PT_DIR/orchestration/gpu-lock.sh"
BENCH="${BENCH:-$HOME/pt-build/gfx1201/release/clients/hipblaslt-bench}"
RAW="$HOME/pt-data/graph-mag/split"
SET="$PT_DIR/data/graph_mag_split_set_gfx1201.csv"
PHASE=""; REP=0; CELLS=""; BUSYW=900; VOID=0
while [ $# -gt 0 ]; do
  case "$1" in
    --phase) PHASE="$2"; shift 2 ;;
    --rep) REP="$2"; shift 2 ;;
    --cells) CELLS="$2"; shift 2 ;;
    --raw) RAW="$2"; shift 2 ;;
    --set) SET="$2"; shift 2 ;;
    --busy-wait-s) BUSYW="$2"; shift 2 ;;
    --void-incomplete) VOID=1; shift ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
case "$PHASE" in probe|time) ;; *) echo "--phase probe|time required" >&2; exit 2 ;; esac
[[ "$REP" =~ ^[0-9]+$ ]] || { echo "--rep must be a non-negative integer" >&2; exit 2; }
[[ "$BUSYW" =~ ^[0-9]+$ ]] || { echo "--busy-wait-s must be a non-negative integer" >&2; exit 2; }
[ -x "$BENCH" ] || { echo "bench not built: $BENCH" >&2; exit 2; }
[ -z "${HIPBLASLT_TENSILE_LIBPATH:-}" ] || { echo "unset HIPBLASLT_TENSILE_LIBPATH (provenance)" >&2; exit 2; }
[ -s "$SET" ] || { echo "split set missing: $SET" >&2; exit 2; }
mkdir -p "$RAW"
SLOTS="base uso1 s2 s4 s8 s8 s4 s2 uso1 base nA nB"

# ---- runs under the GPU lock --------------------------------------------------------------
splitrun() {
  local out="$1" phase="$2" M="$3" N="$4" K="$5" bw="$6" bench="$7" slots="$8" pin="${9:-}"
  local t0=$SECONDS b rc hb tl tlib i=0 arm a idx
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
  hb="$(ldd "$bench" | awk '/libhipblaslt\.so/{print $3; exit}')"
  tl="$(ldd "$bench" | awk '/libtensilelite-host\.so/{print $3; exit}')"
  tlib="$(dirname "$(dirname "$(readlink -f "$hb")")")/Tensile/library"
  if [ ! -f "$hb" ] || [ ! -f "$tl" ] || [ ! -d "$tlib" ]; then
    echo "PROV unresolved hb=$hb tl=$tl tlib=$tlib" >> "$out"; echo "EXIT 76" >> "$out"; return 76
  fi
  echo "PROV bench=$(sha256sum "$bench" | cut -c1-16) hipblaslt=$(sha256sum "$(readlink -f "$hb")" | cut -c1-16) tlhost=$(sha256sum "$(readlink -f "$tl")" | cut -c1-16) devlib=$(cd "$tlib" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-16)" >> "$out"
  local -a common=(-m "$M" -n "$N" -k "$K" --transA T --transB N --precision f16_r
                   --compute_type f32_r --api_method cpp --print_kernel_info)
  armargs() {  # arm -> extra args (pinned index)
    case "$1" in
      base|nA|nB) echo "--uniform_summation_order 0 --algo_method index --solution_index $idx" ;;
      uso1) echo "--uniform_summation_order 1 --algo_method index --solution_index $idx" ;;
      s2|s4|s8) echo "--uniform_summation_order 1 --algo_method index --solution_index $idx --splitk ${1#s}" ;;
      *) return 1 ;;
    esac
  }
  if [ "$phase" = probe ]; then
    echo "== HEUR" >> "$out"
    "$bench" "${common[@]}" --uniform_summation_order 0 --algo_method heuristic \
        --requested_solution 1 --iters 2 --cold_iters 1 >> "$out" 2>&1
    rc=$?; echo "RC $rc" >> "$out"
    [ "$rc" -eq 0 ] || { echo "EXIT $rc" >> "$out"; return "$rc"; }
    idx="$(sed -n '/^== HEUR/,$p' "$out" | awk '/--Solution index:/{print $3; exit}')"
    [[ "$idx" =~ ^[0-9]+$ ]] || { echo "PIN unresolved" >> "$out"; echo "EXIT 77" >> "$out"; return 77; }
    echo "PIN idx=$idx" >> "$out"
    for arm in base uso1 s2 s4 s8; do
      echo "== ARGS $arm" >> "$out"
      # shellcheck disable=SC2046
      TENSILE_DB=0x8040 "$bench" "${common[@]}" $(armargs "$arm") --iters 1 --cold_iters 0 >> "$out" 2>&1
      rc=$?; echo "RC $rc" >> "$out"
      [ "$rc" -eq 0 ] || { echo "EXIT $rc" >> "$out"; return "$rc"; }
    done
    for arm in base uso1 s2 s4 s8; do
      echo "== VERIFY $arm" >> "$out"
      # shellcheck disable=SC2046
      "$bench" "${common[@]}" $(armargs "$arm") --verify_strict --iters 1 --cold_iters 0 >> "$out" 2>&1
      rc=$?; echo "RC $rc" >> "$out"
      [ "$rc" -eq 0 ] || { echo "EXIT $rc" >> "$out"; return "$rc"; }
    done
    echo "DONE" >> "$out"; echo "EXIT 0" >> "$out"; return 0
  fi
  idx="$pin"
  echo "PIN idx=$idx" >> "$out"
  for a in $slots; do
    echo "== SLOT $i $a" >> "$out"
    # shellcheck disable=SC2046
    "$bench" "${common[@]}" $(armargs "$a") --adaptive --adaptive_measure_time 150 \
        --adaptive_max_measure_time 800 >> "$out" 2>&1
    rc=$?; echo "RC $rc" >> "$out"
    [ "$rc" -eq 0 ] || { echo "EXIT $rc" >> "$out"; return "$rc"; }
    i=$((i + 1))
  done
  echo "DONE" >> "$out"; echo "EXIT 0" >> "$out"; return 0
}
export -f splitrun

# terminal(): 0 = terminal for this invocation (skip), 1 = absent, 2 = present but not terminal
terminal() {
  local f="$1" hdr="$2" last n
  [ -e "$f" ] || return 1
  [ "$(head -1 "$f" | sed 's/ ts=.*//')" = "$hdr" ] || return 2
  last="$(tail -1 "$f")"
  case "$last" in "EXIT 0") ;; "EXIT 75"|"EXIT 76") return 2 ;; EXIT\ [0-9]*) return 0 ;; *) return 2 ;; esac
  grep -qx 'DONE' "$f" || return 2
  if [ "$PHASE" = time ]; then
    n="$(grep -c '^== SLOT ' "$f")"; [ "$n" -eq 12 ] || return 2
  fi
  return 0
}

mapfile -t LINES < <(tail -n +2 "$SET")
fails=0; n=0
for line in "${LINES[@]}"; do
  IFS=, read -r cid M N K rest <<< "$line"
  if [ -n "$CELLS" ] && ! echo " $CELLS " | grep -q " $cid "; then continue; fi
  if [ "$PHASE" = probe ]; then out="$RAW/probe_${cid}.txt"; pin=""
  else
    out="$RAW/time_${cid}_rep${REP}.txt"
    pf="$RAW/probe_${cid}.txt"
    [ "$(tail -1 "$pf" 2>/dev/null)" = "EXIT 0" ] || { echo "REFUSE $cid: probe not complete" >&2; exit 1; }
    pin="$(awk '/^PIN idx=/{sub("PIN idx=",""); print; exit}' "$pf")"
    [[ "$pin" =~ ^[0-9]+$ ]] || { echo "REFUSE $cid: no pin in the probe" >&2; exit 1; }
  fi
  hdr="# cell=$cid M=$M N=$N K=$K phase=$PHASE rep=$REP slots=12 driver=$DRIVER_TAG"
  terminal "$out" "$hdr"; st=$?
  [ "$st" -eq 0 ] && continue
  if [ "$st" -eq 2 ]; then
    if [ "$VOID" -eq 1 ]; then
      ts=$(date +%s); mv "$out" "$out.void-$ts"; echo "[void] $cid rep$REP set aside as *.void-$ts"
    else
      echo "REFUSE $out exists but is not terminal for $DRIVER_TAG (--void-incomplete)" >&2; exit 1
    fi
  fi
  echo "$hdr ts=$(date -Is)" > "$out"
  "$LOCK" -w 7200 bash -c 'splitrun "$@"' _ "$out" "$PHASE" "$M" "$N" "$K" "$BUSYW" "$BENCH" \
      "$SLOTS" "$pin"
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
    fails=$((fails + 1)); echo "FAIL $cid rep$REP: exit $rc (kept as a failed cell, not retried)"
    continue
  fi
  terminal "$out" "$hdr" || { echo "ABORT $cid rep$REP: EXIT 0 but frame incomplete" >&2; exit 1; }
  echo "$cid rep$REP: $(grep -m1 '^PIN' "$out") EXIT 0"
done
echo "phase=$PHASE rep=$REP: $n cells run this invocation, $fails failed"
[ "$fails" -eq 0 ]
