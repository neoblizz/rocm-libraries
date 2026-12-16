#!/usr/bin/env bash
# Usage: codex_review_replay.sh NEW_OUTPUT_DIR (gfx1201, original release build)
set -euo pipefail
project=$(cd "$(dirname "$0")/.." && pwd)
out=${1:?supply a new output directory}
mkdir "$out"
exec "$project/orchestration/gpu-lock.sh" -w 3 timeout 270 bash -euo pipefail -s "$project" "$out" <<'REPLAY'
source "$1/bench/gfx1201/gpu_busy_check.sh"
out=$2
rocm-smi --showuse || test -e /dev/dxg
gpu_busy_check 2>/dev/null || { echo 'GPU busy; aborting' >&2; exit 3; }
bench=${BENCH_BIN:-$HOME/pt-build/gfx1201/release/clients/hipblaslt-bench}
export OPENBLAS_NUM_THREADS=4 OMP_NUM_THREADS=4
unset TENSILE_FIXED_STAGGERU TENSILE_FIXED_STAGGERU_MAPPING TENSILE_DB
cells=('14336 128 4096 10660' '28672 512 8192 10555' '4096 512 4096 10555')
echo 'M,N,K,index,rep,slot,uid,mean_us,min_us,cv,status' > "$out/timing.csv"
for rep in 0 1 2 3 4; do
    for cell in "${cells[@]}"; do
        read -r rows cols inner idx <<< "$cell"
        slots=(base map0 map0 base nA nB)
        flags=(--adaptive --adaptive_measure_time 150 --adaptive_max_measure_time 400)
        if ((rep == 0)); then
            slots=(base map0)
            flags=(--verify_strict --iters 1 --cold_iters 0)
        fi
        echo "rep=$rep (0=verify) $cell"
        for pos in "${!slots[@]}"; do
            slot=${slots[$pos]}
            overrides=()
            if [[ $slot == map0 ]]; then overrides+=(TENSILE_FIXED_STAGGERU_MAPPING=0); fi
            if ((rep == 0)); then overrides+=(TENSILE_DB=0x8040); fi
            log="$out/${rows}_${cols}_${rep}_${pos}.log"
            env "${overrides[@]}" "$bench" -m "$rows" -n "$cols" -k "$inner" \
                --transA T --transB N --precision f16_r --compute_type f32_r \
                --algo_method index --solution_index "$idx" --print_kernel_info \
                --uniform_summation_order off "${flags[@]}" > "$log" 2>&1
            grep -qF 'hipBLASLt git version: 0fa366b43fb' "$log"
            grep -Eq -- "--Solution index: +${idx}$" "$log"
            if ((rep == 0)); then
                word=572522497
                if [[ $slot == map0 ]]; then word=35651585; fi
                grep -E "internalArgs: .*\\($word\\)" "$log" > /dev/null
            else
                awk -F, -v key="$rows,$cols,$inner,$idx,$rep,$slot" '
                    /^\[0\]:/ {for (col = 1; col <= NF; ++col) fields[$col] = col; next}
                    /^    T,N,/ {mean = $fields["mean_us"]; low = $fields["min_us"];
                                 cv = $fields["cv"]; status = $fields["status"]; count++}
                    /--Solution UID:/ {uid = $0; sub(/.*UID: */, "", uid)}
                    END {if (count != 1 || !fields["mean_us"] || !fields["min_us"] ||
                             !fields["cv"] || !fields["status"] || !uid) exit 1;
                         print key,uid,mean,low,cv,status}
                ' OFS=, "$log" >> "$out/timing.csv"
            fi
            sleep 0.20
        done
    done
done
REPLAY
