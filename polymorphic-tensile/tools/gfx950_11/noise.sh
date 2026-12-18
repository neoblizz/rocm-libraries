#!/usr/bin/env bash
# Usage: PT_SLURM_HOST=<private> bash tools/gfx950_11/noise.sh submit|status|fetch
set -euo pipefail
umask 077
remote=pt-data/codex-gfx950-11/jobs/noise-01
folder=$HOME/$remote
deadline=$(date -d '2026-12-18 03:30:00 -0800' +%s)
space() {
    df -B1G --output=avail /
    (( $(df -B1 --output=avail / | tail -1) >= 50 * 1024**3 ))
    (( $(du -sb "$HOME/pt-data/codex-gfx950-11" | cut -f1) < 850000000 ))
}
if [[ ${1:-} == allocated ]]; then
    test "$SLURM_JOB_NAME:$SLURM_NNODES:$SLURM_NTASKS" = 'pt-p5-noise:1:1'
    test "$PWD" = "$folder"
    (( $(date +%s) < deadline ))
    ulimit -c 0
    export ROCM_PATH=/opt/rocm LC_ALL=C PYTHONNOUSERSITE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
    export PATH=$ROCM_PATH/bin:$ROCM_PATH/llvm/bin:/usr/local/bin:/usr/bin:/bin
    root=$HOME/pt-data/codex-gfx950-11
    build=$root/build
    export LD_LIBRARY_PATH=$build/library:$build/tensilelite:$ROCM_PATH/lib:$ROCM_PATH/llvm/lib
    unset PYTHONPATH VIRTUAL_ENV PT_PERFWAVE_FROZEN
    df -B1G --output=avail /
    for disk in / "$root"; do (( $(df -B1 --output=avail "$disk" | tail -1) >= 4 * 1024**3 )); done
    compiler=$(python3 -B -c 'import json; print(json.load(open("ga4-build.json"))["objects"]["amdclang++"])')
    test "$(sha256sum "$ROCM_PATH/bin/amdclang++" | cut -c1-64)" = "$compiler"
    PT_CPU_ONLY=1 HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES='' hipcc --offload-arch=gfx950 -O3 -std=c++17 \
        -Wl,--export-dynamic -DROCM_USE_FLOAT16 -I"$root/src/projects/hipblaslt/library/include" -I"$build/library/include" \
        -I"$ROCM_PATH/include" probe.cpp -L"$build/library" -lhipblaslt -ldl -lcrypto -o sk-probe
    for disk in / "$root"; do (( $(df -B1 --output=avail "$disk" | tail -1) >= 1024**3 )); done
    export PT_CPU_ONLY=0
    if [[ -z ${ROCR_VISIBLE_DEVICES:-}${HIP_VISIBLE_DEVICES:-} ]]; then export ROCR_VISIBLE_DEVICES=$SLURM_JOB_GPUS; fi
    exec bash gpu-lock.sh -w 2 python3 -B noise_compute.py admit
fi
login=(ssh -o BatchMode=yes -o ConnectTimeout=15 -- "${PT_SLURM_HOST:?private login required}")
case ${1:-} in
    submit)
        space
        (( $(date +%s) < deadline ))
        git diff --exit-code --quiet HEAD -- tools graph/gfx950-11 orchestration
        for key in prices noise-plan; do orchestration/bin/ptq check-frozen graph/gfx950-11/"$key".json; done
        HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES='' PYTHONPATH=tools:tools/demand python3 -B -m gfx950_11.noise stage
        tar -C "$folder" -cf - . | "${login[@]}" "set -eu; umask 077; mkdir $remote; cd $remote; tar -xf -"
        "${login[@]}" "cd $remote && bash -s" <<'SUBMIT' >"$folder/id"
set -euo pipefail
umask 077
test -z "$(squeue --me --states=PENDING -h -o '%T')"
test -z "$(squeue --me --states=RUNNING,COMPLETING -h -o '%j' | grep '^pt-p5-' || :)"
node=$(cat ../../inventory/node)
[[ $node =~ ^[A-Za-z0-9.-]+$ ]]
sbatch --parsable --no-requeue --nodelist="$node" --nodes=1 --ntasks=1 --gres=gpu:mi355x:1 --cpus-per-task=4 \
    --mem=12G --time=00:10:00 --output=job.log --job-name=pt-p5-noise <<'JOB' | cut -d';' -f1 | tee id
#!/bin/bash
set -euo pipefail
umask 077
echo "$SLURM_JOB_ID" >started
trap 'echo $? >result.tmp; mv result.tmp result' EXIT
sha256sum --status -c manifest
timeout -k 10 570 bash noise.sh allocated
JOB
SUBMIT
        [[ $(cat "$folder/id") =~ ^[0-9]+$ ]]
        echo 'submitted one exposed calibration' ;;
    status|fetch)
        job=$(cat "$folder/id")
        [[ $job =~ ^[0-9]+$ ]]
        status=$("${login[@]}" "cd $remote && test \"\$(cat id)\" = $job &&
            if test -f result && test \"\$(cat started)\" = $job; then echo exit \$(cat result);
            else squeue --me -j $job --name=pt-p5-noise -h -o '%T'; fi")
        echo "$status"
        if [[ $status == PENDING ]] && (( $(date +%s) >= deadline )); then
            "${login[@]}" "test \"\$(squeue --me -j $job --name=pt-p5-noise -h -o '%T')\" = PENDING && scancel --state=PENDING $job"
            echo 'expired, no allocation'
        elif [[ $1 = fetch ]]; then
            [[ $status =~ ^exit\ [0-9]+$ ]]
            space
            rsync -a --max-size=8m -e 'ssh -o BatchMode=yes' -- "$PT_SLURM_HOST:$remote/" "$folder/out/"
            cmp "$folder/id" "$folder/out/started"
            cmp "$folder/manifest" "$folder/out/manifest"
            (cd "$folder/out" && sha256sum --status -c manifest)
        fi ;;
    *) exit 2 ;;
esac
