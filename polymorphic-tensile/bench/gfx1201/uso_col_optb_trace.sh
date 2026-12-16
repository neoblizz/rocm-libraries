#!/usr/bin/env bash
# Per-kernel split of the option B arms (diagnostic, after uso_col_optb_ab.sh).
# Hypothesis written before running: the g=8/16 cliff is in the main GEMM kernel, not in the
# PostGSU reduction (which moves ~8*g*M*N bytes, ~60-70 us at g=8 on llama3-8b-down).
# Usage: polymorphic-tensile/orchestration/gpu-lock.sh bench/gfx1201/uso_col_optb_trace.sh [OUTDIR]
set -u
BENCH_BIN="${BENCH_BIN:-$HOME/pt-build/uso-column-mode/release/clients/hipblaslt-bench}"
LIBS="$HOME/pt-build/uso-column-mode/optb"; SI=729
OUT="${1:-$HOME/pt-data/uso-column-mode/optb_trace}"; mkdir -p "$OUT"
if pgrep -x 'hipblaslt-bench|hipblaslt-test|rowcol_equivale|determinism_har|hipblaslt-seque' >/dev/null; then
  echo "GPU busy, refusing" >&2; exit 1; fi
CELLS=("llama3-8b-down:4096:128:14336" "qwen2.5-7b-down:3584:128:18944")
for c in "${CELLS[@]}"; do IFS=: read -r name m n k <<< "$c"
  for arm in uso1 b4 b8 b16; do
    lib=control; case "$arm" in b4) lib=gsu4;; b8) lib=gsu8;; b16) lib=gsu16;; esac
    d="$OUT/$name.$arm"; rm -rf "$d"
    HIPBLASLT_TENSILE_LIBPATH="$LIBS/$lib/library/gfx1201" rocprofv3 --kernel-trace --stats -f csv -d "$d" -o run -- \
      "$BENCH_BIN" -m "$m" -n "$n" -k "$k" --transA T --transB N --precision f16_r --compute_type f32_r \
      --uniform_summation_order 1 --algo_method index --solution_index "$SI" --api_method cpp \
      --iters 50 --cold_iters 10 >/dev/null 2>&1 || echo "$name $arm: rocprofv3 failed" >&2
    s=$(find "$d" -name '*kernel_stats.csv' | head -1)
    [ -n "$s" ] && awk -F, -v n="$name" -v a="$arm" 'NR>1{gsub(/"/,"");printf "%s %s %-60.60s calls=%s avg_us=%.2f min_us=%.2f\n",n,a,$1,$2,$4/1000,$5/1000}' "$s"
  done
done
