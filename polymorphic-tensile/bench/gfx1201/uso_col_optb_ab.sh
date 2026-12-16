#!/usr/bin/env bash
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
#
# Usage: uso_col_optb_ab.sh [-o CSV] [-r REPEATS] [-i SCOPED_INDEX]
#
# Option B timing (notes/uso-column-mode.md section 5): the llama3-8b-down / qwen2.5-7b-down
# 128-token incumbent (full-library index 10613 = scoped index 729 in the single-file libraries
# built by uso_col_optb_build.sh), one host binary, arms differ only in library dir / USO / GSU:
#   base   control lib, uso 0                     (shipped: StaggerU on, GSU 1)
#   uso1   control lib, uso 1                     (shipped two-sided mode: stagger off, GSU 1)
#   b4/b8/b16  gsuG lib (solution regenerated at GSU=G), uso 1   (option B, both axes)
#   b4c        gsu4c lib (GSU 4 and GlobalSplitUCoalesced 1), uso 1  (section 5.6)
# -a "ARMS" times base + the listed arms mirrored (default: uso1 b4 b8 b16 b8rt), plus the null pair.
#   b8rt   control lib, uso 1, --splitk 8         (runtime GSU on the GSU-1 solution; must equal b8)
# Every arm uses --api_method cpp, because hipblaslt-bench accepts --splitk only on that path.
# ABBA order with a same-arm noise pair. TENSILE_AUTO_GSU_ALGO is not used; the resolved GSU per
# arm is recorded with TENSILE_DB=0x8040 in a separate args pass (-A).
#
# MUST be run through orchestration/gpu-lock.sh.
set -uo pipefail
BENCH_BIN="${BENCH_BIN:-$HOME/pt-build/uso-column-mode/release/clients/hipblaslt-bench}"
LIBS="$HOME/pt-build/uso-column-mode/optb"
CSV="$HOME/pt-data/uso-column-mode/uso_col_optb_ab.csv"
REPEATS=4; SI=729; ARGS_ONLY=0; ARMLIST="uso1 b4 b8 b16 b8rt"
MEASURE_MS="${MEASURE_MS:-150}"; MAX_MEASURE_MS="${MAX_MEASURE_MS:-800}"
while [ $# -gt 0 ]; do
  case "$1" in
    -o) CSV="$2"; shift 2 ;; -r) REPEATS="$2"; shift 2 ;; -i) SI="$2"; shift 2 ;;
    -A) ARGS_ONLY=1; shift ;; -a) ARMLIST="$2"; shift 2 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done
if pgrep -x 'hipblaslt-bench|hipblaslt-test|rowcol_equivale|determinism_har|hipblaslt-seque' >/dev/null; then
  echo "GPU busy (local hipblaslt workload running), refusing to start" >&2; exit 1
fi
RAW="${CSV%.csv}.raw.log"
CELLS=("llama3-8b-down:4096:128:14336" "qwen2.5-7b-down:3584:128:18944")

bench() {  # arm m n k [extra...]
  local arm="$1" m="$2" n="$3" k="$4"; shift 4
  local lib=control uso=1; local -a sk=()
  case "$arm" in
    base) uso=0 ;; uso1) ;; b4) lib=gsu4 ;; b8) lib=gsu8 ;; b16) lib=gsu16 ;; b4c) lib=gsu4c ;;
    b8rt) sk=(--splitk 8) ;; *) echo "bad arm" >&2; return 1 ;;
  esac
  HIPBLASLT_TENSILE_LIBPATH="$LIBS/$lib/library/gfx1201" "$@" "$BENCH_BIN" -m "$m" -n "$n" -k "$k" \
    --transA T --transB N --precision f16_r --compute_type f32_r --uniform_summation_order "$uso" \
    --algo_method index --solution_index "$SI" --api_method cpp "${sk[@]}" "${EXTRA[@]}"
}

if [ "$ARGS_ONLY" = 1 ]; then
  EXTRA=(--iters 2 --cold_iters 1)
  for c in "${CELLS[@]}"; do IFS=: read -r name m n k <<< "$c"
    for arm in base $ARMLIST; do
      out=$(bench "$arm" "$m" "$n" "$k" env TENSILE_DB=0x8040 2>&1 || true)
      ia=$(grep -oE 'internalArgs:\s+([0-9a-fA-F]{2}\s+)+\(([0-9]+)\)' <<< "$out" | head -1 | grep -oE '\([0-9]+\)' | tr -d '()')
      gsu=$(grep -oE '\bgsu[A-Za-z]*:\s+([0-9a-fA-F]{2}\s+)+\(([0-9]+)\)' <<< "$out" | head -3 | tr '\n' ';')
      kn=$(grep -oE 'Cijk_[A-Za-z0-9_]+' <<< "$out" | sort -u | tr '\n' ' ' | cut -c1-400)
      printf '%s t=%s %s internalArg0=%s gsu-args=[%s] kernels=%s\n' "$name" "$n" "$arm" \
        "$( [ -n "$ia" ] && printf '0x%08x' "$ia")" "$gsu" "$kn"
      { echo "=== $name $arm ==="; echo "$out"; } >> "${CSV%.csv}.args.log"
    done
  done
  exit 0
fi

EXTRA=(--adaptive --adaptive_measure_time "$MEASURE_MS" --adaptive_max_measure_time "$MAX_MEASURE_MS")
read -r -a _A <<< "base $ARMLIST"; _R=(); for ((i=${#_A[@]}-1; i>=0; i--)); do _R+=("${_A[$i]}"); done
SLOTS=("${_A[@]}" "${_R[@]}" nA nB)
ARMS=( "${_A[@]}" "${_R[@]}" base base)
[ -f "$CSV" ] || echo "shape,K,N_out,tokens,solution_index,dtype,rep,slot,arm,mean_us,min_us,cv,status" > "$CSV"
for c in "${CELLS[@]}"; do IFS=: read -r name m n k <<< "$c"
  for rep in $(seq 1 "$REPEATS"); do
    have=$(awk -F, -v s="$name" -v r="$rep" '$1==s && $7==r {x++} END{print x+0}' "$CSV")
    [ "$have" -ge "${#SLOTS[@]}" ] && continue
    awk -F, -v s="$name" -v r="$rep" '!($1==s && $7==r)' "$CSV" > "$CSV.tmp" && mv "$CSV.tmp" "$CSV"
    echo "cell $name rep=$rep" | tee -a "$RAW"
    for i in "${!SLOTS[@]}"; do
      out=$(bench "${ARMS[$i]}" "$m" "$n" "$k" env 2>>"$RAW" || true); echo "$out" >> "$RAW"
      hdr=$(echo "$out" | grep -m1 '^\[0\]:' || true); data=$(echo "$out" | grep -m1 '^    ' || true)
      res=""
      [ -n "$hdr" ] && [ -n "$data" ] && res=$(python3 -I -c '
import sys
h=[x.strip() for x in sys.argv[1].split(":",1)[1].split(",")]
d=[x.strip() for x in sys.argv[2].strip().split(",")]
g=lambda n: d[h.index(n)] if n in h and h.index(n) < len(d) else ""
print(",".join([g("mean_us") or g("us"), g("min_us"), g("cv"), g("status")]))' "$hdr" "$data")
      echo "$name,$k,$m,$n,$SI,f16_r,$rep,${SLOTS[$i]},${ARMS[$i]},${res:-,,,}" >> "$CSV"
    done
  done
done
echo "all cells complete. CSV: $CSV"
