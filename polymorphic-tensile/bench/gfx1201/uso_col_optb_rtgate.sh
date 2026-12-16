#!/usr/bin/env bash
# Axis gate for the option B runtime-override arm (b8rt: --splitk 8 on the GSU-1 solution), which
# the harness gate (uso_col_optb_gate.sh) cannot launch. Uses hipblaslt-bench --uniform_check
# row|column, with b8 (regenerated GSU-8 solution) as the control. It checks each axis only;
# bitwise b8rt == b8 is NOT tested here (the bench prints no output hash).
# Usage: polymorphic-tensile/orchestration/gpu-lock.sh bench/gfx1201/uso_col_optb_rtgate.sh
set -u
BENCH_BIN="${BENCH_BIN:-$HOME/pt-build/uso-column-mode/release/clients/hipblaslt-bench}"
LIBS="$HOME/pt-build/uso-column-mode/optb"; SI=729
if pgrep -x 'hipblaslt-bench|hipblaslt-test|rowcol_equivale|determinism_har|hipblaslt-seque' >/dev/null; then
  echo "GPU busy, refusing" >&2; exit 1; fi
echo "shape,arm,check,rep,result,kernel"
for c in "llama3-8b-down:4096:128:14336" "qwen2.5-7b-down:3584:128:18944"; do IFS=: read -r name m n k <<< "$c"
  for arm in b8 b8rt; do
    lib=control; sk=(--splitk 8); [ "$arm" = b8 ] && { lib=gsu8; sk=(); }
    for chk in row column; do for rep in 1 2 3; do
      out=$(HIPBLASLT_TENSILE_LIBPATH="$LIBS/$lib/library/gfx1201" "$BENCH_BIN" -m "$m" -n "$n" -k "$k" \
        --transA T --transB N --precision f16_r --compute_type f32_r --uniform_summation_order 1 \
        --algo_method index --solution_index "$SI" --api_method cpp "${sk[@]}" \
        --uniform_check "$chk" --iters 1 --cold_iters 0 --print_kernel_info 2>&1)
      hdr=$(grep -m1 '^\[0\]:' <<< "$out"); data=$(grep -m1 '^    [^-]' <<< "$out")
      res=$(python3 -I -c '
import sys
h=[x.strip() for x in sys.argv[1].split(":",1)[1].split(",")] if ":" in sys.argv[1] else []
d=[x.strip() for x in sys.argv[2].split(",")]
for n in ("row_uniform","col_uniform"):
    if n in h and h.index(n) < len(d): print(d[h.index(n)]); break
else: print("NO_RESULT")' "$hdr" "$data")
      kn=$(grep -m1 -e '--kernel name:' <<< "$out" | awk '{print $NF}')
      echo "$name,$arm,$chk,$rep,$res,${kn:--}"
    done; done
  done
done
