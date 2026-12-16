#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: uso_col_parity_ab.sh args|ab|gate [-c CELLS.csv] [-o OUTDIR] [-r REPEATS] [-b MAX_REP_CELLS] [--d1]
#
# Session uso-col-parity (notes/uso-col-parity.md). Same hipblaslt-bench binary and device code objects
# for every arm; arms differ in the host library and the USO request only:
#   OFF   uso 0, this branch's host libraries (StaggerU on, shipped launch)
#   COL   uso 2, the merged host libraries (copied before the E1 rebuild; plain driver re-aim)
#   E1    uso 2, this branch's host libraries (re-aim + shipped start count, edit E1)
#   OFFc  uso 0, the merged host libraries (A/A partner of OFF: uso 0 is untouched by E1)
#   COLs0 uso 2, merged libraries, TENSILE_FIXED_STAGGERU_STRIDE_SHIFT=0 (diagnostic D1, --d1 only)
#
#   args : one short launch per (cell, arm) under TENSILE_DB=0x8040; records internalArg0 and the kernel.
#   ab   : strict ordered blocks, one process per slot, per rep:
#            OFF COL E1 E1 COL OFF nA(OFF) nB(OFFc)        (with --d1: OFF COL COLs0 COLs0 COL OFF nA nB)
#          resumable; -b caps rep-cells per invocation so each gpu-lock hold stays short.
#   gate : uso_r2_gate_harness, column clause, on exactly the timed solution, for OFF/COL/E1
#          (and COLs0 with --d1); records the D digest of each arm.
#
# Cells CSV: name,a_type,b_type,d_type,N_out,tokens,K,solution_index (-1 = heuristic pick).
# MUST be run through orchestration/gpu-lock.sh.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILD="${BUILD:-$HOME/pt-build/uso-col-parity/release}"
BENCH_BIN="${BENCH_BIN:-$BUILD/clients/hipblaslt-bench}"
NEWLIB="${NEWLIB:-$BUILD/library:$BUILD/tensilelite}"
COLLIB="${COLLIB:-$HOME/pt-data/uso-col-parity/colsnap/library}"
GATE_BIN="${GATE_BIN:-$HOME/pt-data/uso-fp8-r2/uso_r2_gate_harness}"
OUTDIR="${OUTDIR:-$HOME/pt-data/uso-col-parity}"
MODE="${1:-}"; shift || true
CELLS="$SCRIPT_DIR/results/uso_col_parity_cells_gfx1201.csv"; REPEATS=4; MAX_CELLS=1000; D1=0
MEASURE_MS="${MEASURE_MS:-150}"; MAX_MEASURE_MS="${MAX_MEASURE_MS:-800}"
while [ $# -gt 0 ]; do
  case "$1" in
    -c) CELLS="$2"; shift 2 ;;
    -o) OUTDIR="$2"; shift 2 ;;
    -r) REPEATS="$2"; shift 2 ;;
    -b) MAX_CELLS="$2"; shift 2 ;;
    --d1) D1=1; shift ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
case "$MODE" in args|ab|gate) ;; *) sed -n 4,4p "$0"; exit 2 ;; esac
if pgrep -x 'hipblaslt-bench|hipblaslt-test|rowcol_equivale|uso_r2_gate_har|uso_timing_harn' >/dev/null; then
  echo "GPU busy (local hipblaslt workload running), refusing to start" >&2; exit 1
fi
[ -x "$BENCH_BIN" ] || { echo "hipblaslt-bench not found at $BENCH_BIN" >&2; exit 1; }
[ -f "$COLLIB/libhipblaslt.so.1" ] && [ -f "$COLLIB/libtensilelite-host.so.1" ] \
  || { echo "merged-library snapshot missing under $COLLIB" >&2; exit 1; }
mkdir -p "$OUTDIR"
SUF=""; [ "$D1" = 1 ] && SUF="_d1"

declare -a LIST=()
while IFS=, read -r n a b d no t k si _; do
  [ "$n" = name ] && continue; [ -z "$n" ] && continue
  LIST+=("$n,$a,$b,$d,$no,$t,$k,$si")
done < "$CELLS"
[ "${#LIST[@]}" -gt 0 ] || { echo "no cells in $CELLS" >&2; exit 1; }

arm_env() {  # arm -> "LIB USO EXTRAENV"
  case "$1" in
    OFF)   echo "$NEWLIB 0 -" ;;
    E1)    echo "$NEWLIB 2 -" ;;
    COL)   echo "$COLLIB 2 -" ;;
    OFFc)  echo "$COLLIB 0 -" ;;
    COLs0) echo "$COLLIB 2 TENSILE_FIXED_STAGGERU_STRIDE_SHIFT=0" ;;
    *) return 1 ;;
  esac
}

bench_cmd() {  # cell arm extra-env...
  local cell="$1" arm="$2"; shift 2
  local name a b d nout tokens k si lib uso xenv
  IFS=, read -r name a b d nout tokens k si <<< "$cell"
  read -r lib uso xenv <<< "$(arm_env "$arm")" || return 1
  local -a envv=(LD_LIBRARY_PATH="$lib"); [ "$xenv" != - ] && envv+=("$xenv")
  local -a sel=(); [ "$si" != "-1" ] && sel=(--algo_method index --solution_index "$si")
  env "${envv[@]}" "$@" "$BENCH_BIN" -m "$nout" -n "$tokens" -k "$k" --transA T --transB N \
      --a_type "$a" --b_type "$b" --c_type "$d" --d_type "$d" --compute_type f32_r \
      --uniform_summation_order "$uso" "${sel[@]}" "${EXTRA[@]}"
}

ARMS_ALL=(OFF COL E1 OFFc); [ "$D1" = 1 ] && ARMS_ALL=(OFF COL COLs0 OFFc)

if [ "$MODE" = args ]; then
  CSV="$OUTDIR/uso_col_parity_args${SUF}.csv"; RAW="${CSV%.csv}.raw.log"
  echo "cell,solution_index,arm,internalArg0,StaggerU,strideShift,StaggerUMapping,kernel" > "$CSV"; : > "$RAW"
  for cell in "${LIST[@]}"; do
    IFS=, read -r name _ _ _ _ _ _ si <<< "$cell"
    for arm in "${ARMS_ALL[@]}"; do
      EXTRA=(--iters 2 --cold_iters 1 --print_kernel_info)
      out=$(bench_cmd "$cell" "$arm" TENSILE_DB=0x8040 2>&1) || true
      { echo "=== $name si=$si $arm ==="; echo "$out"; } >> "$RAW"
      parsed=$(python3 -I -c '
import re, sys
t = sys.stdin.read()
w = sorted(set(int(x) for x in re.findall(r"internalArgs:\s+(?:[0-9a-fA-F]{2}\s+)+\((\d+)\)", t)))
k = re.findall(r"--kernel name:\s*(\S+)", t) or re.findall(r"(Cijk_\S+)", t)
kn = sorted(set(k))
if len(w) == 1 and len(kn) == 1:
    v = w[0]; print(f"0x{v:08x},{(v>>16)&0xFF},{(v>>24)&0x1F},{(v>>29)&0x7},{kn[0]}")
else:
    print("AMBIGUOUS:" + "|".join(f"0x{v:08x}" for v in w) + ",,,," + ("|".join(kn) if kn else "NO_LAUNCH"))
' <<< "$out")
      echo "$name,$si,$arm,$parsed" >> "$CSV"
      echo "  $name $arm -> ${parsed:0:48}"
    done
  done
  echo "Done. CSV: $CSV"; exit 0
fi

if [ "$MODE" = gate ]; then
  [ -x "$GATE_BIN" ] || { echo "gate harness not found at $GATE_BIN" >&2; exit 1; }
  GDIR="$OUTDIR/gate${SUF}"; mkdir -p "$GDIR"
  for cell in "${LIST[@]}"; do
    IFS=, read -r name a b d nout tokens k si <<< "$cell"
    for arm in "${ARMS_ALL[@]}"; do
      [ "$arm" = OFFc ] && continue
      g="$GDIR/gate_col_${name}_${arm}.txt"
      [ -s "$g" ] && grep -q '^SUMMARY' "$g" && continue
      read -r lib uso xenv <<< "$(arm_env "$arm")"
      gsel=(); [ "$si" != "-1" ] && gsel=(--solution "$si")
      gad="${a%_r}"; gbd="${b%_r}"; gdd="${d%_r}"
      echo "# cell=$name arm=$arm lib=$( [ "$lib" = "$COLLIB" ] && echo merged || echo e1 ) uso=$uso si=$si" > "$g"
      local_env=(LD_LIBRARY_PATH="$lib"); [ "$xenv" != - ] && local_env+=("$xenv")
      env "${local_env[@]}" "$GATE_BIN" "$nout" "$k" "$tokens" --mode col --a-type "$gad" --b-type "$gbd" \
        --d-type "$gdd" --layout TN --uso "$uso" "${gsel[@]}" --fill wide --alpha 0.0009765625 --repeat 3 \
        >> "$g" 2> "$g.err"
      echo "$(basename "$g"): $(grep '^SUMMARY' "$g" | sed 's/.*ran=/ran=/')"
    done
  done
  exit 0
fi

# ---- ab ----
CSV="$OUTDIR/uso_col_parity_ab${SUF}.csv"; RAW="${CSV%.csv}.raw.log"; KCSV="${CSV%.csv}.kernels.csv"
if [ "$D1" = 1 ]; then SLOTS=(OFF COL COLs0 COLs0 COL OFF nA nB); ARMS=(OFF COL COLs0 COLs0 COL OFF OFF OFFc)
else SLOTS=(OFF COL E1 E1 COL OFF nA nB); ARMS=(OFF COL E1 E1 COL OFF OFF OFFc); fi
[ -f "$CSV" ] || echo "cell,a_type,b_type,d_type,N_out,tokens,K,solution_index,rep,slot_pos,slot,arm,mean_us,min_us,cv,status" > "$CSV"
[ -f "$KCSV" ] || echo "cell,solution_index,rep,slot_pos,slot,arm,uid,kernel" > "$KCSV"
ATT="${CSV%.csv}.attempts"; touch "$ATT"; MAX_ATTEMPTS="${MAX_ATTEMPTS:-2}"
EXTRA=(--adaptive --adaptive_measure_time "$MEASURE_MS" --adaptive_max_measure_time "$MAX_MEASURE_MS" --print_kernel_info)

time_one() {  # cell arm
  local out hdr data
  out=$(bench_cmd "$1" "$2" 2>>"$RAW") || return 1
  echo "$out" >> "$RAW"
  hdr=$(echo "$out" | grep -m1 '^\[0\]:' || true)
  data=$(echo "$out" | grep -m1 '^    ' || true)
  { [ -z "$hdr" ] || [ -z "$data" ]; } && return 1
  python3 -I -c '
import sys
h=[x.strip() for x in sys.argv[1].split(":",1)[1].split(",")]
d=[x.strip() for x in sys.argv[2].strip().split(",")]
g=lambda n: d[h.index(n)] if n in h and h.index(n) < len(d) else ""
print(*[x or "-" for x in (g("mean_us") or g("us"), g("min_us"), g("cv"), g("status"))])
' "$hdr" "$data" | tr -d '\n'
  local uid kn
  uid=$(grep -m1 -e '--Solution UID:' <<< "$out" | awk '{print $NF}')
  kn=$(grep -m1 -e '--kernel name:' <<< "$out" | awk '{print $NF}')
  echo " ${uid:--} ${kn:--}"
}

nslot=${#SLOTS[@]}; done_cells=0
for cell in "${LIST[@]}"; do
  IFS=, read -r name a b d nout tokens k si <<< "$cell"
  for rep in $(seq 1 "$REPEATS"); do
    good=$(awk -F, -v c="$name" -v r="$rep" '$1==c && $9==r && $13!="" && $13!="-" {n++} END{print n+0}' "$CSV")
    [ "$good" -ge "$nslot" ] && continue
    key="$name,$rep"
    tries=$(grep -cxF "$key" "$ATT" || true)
    if [ "$tries" -ge "$MAX_ATTEMPTS" ]; then
      echo "skip $key: $tries attempts, $good/$nslot slots timed (left partial; the report drops it)" | tee -a "$RAW"
      continue
    fi
    [ "$done_cells" -ge "$MAX_CELLS" ] && { echo "batch cap $MAX_CELLS reached"; exit 0; }
    awk -F, -v c="$name" -v r="$rep" '!($1==c && $9==r)' "$CSV" > "$CSV.tmp" && mv "$CSV.tmp" "$CSV"
    awk -F, -v c="$name" -v r="$rep" '!($1==c && $3==r)' "$KCSV" > "$KCSV.tmp" && mv "$KCSV.tmp" "$KCSV"
    echo "$key" >> "$ATT"
    echo "cell $name rep=$rep" | tee -a "$RAW"
    for i in "${!SLOTS[@]}"; do
      res=$(time_one "$cell" "${ARMS[$i]}" || true)
      # shellcheck disable=SC2086
      set -- $res
      echo "$name,$a,$b,$d,$nout,$tokens,$k,$si,$rep,$i,${SLOTS[$i]},${ARMS[$i]},${1:-},${2:-},${3:-},${4:-}" >> "$CSV"
      echo "$name,$si,$rep,$i,${SLOTS[$i]},${ARMS[$i]},${5:-},${6:-}" >> "$KCSV"
    done
    done_cells=$((done_cells+1))
  done
done
echo "all cells complete. CSV: $CSV"
