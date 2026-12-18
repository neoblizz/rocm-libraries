#!/usr/bin/env bash
# Usage: PT_SLURM_HOST=<private> bash tools/gfx950_11/gate.sh submit|status|fetch
set -euo pipefail
umask 077
remote=pt-data/codex-gfx950-11/gate
folder=$HOME/$remote
login=(ssh -o BatchMode=yes -o ConnectTimeout=15 -- "${PT_SLURM_HOST:?private login required}")
case ${1:-} in
    submit)
        pin=$(git rev-parse HEAD)
        test "$pin" = "$(git rev-parse origin/pt/codex-gfx950-11)"
        git diff --exit-code --quiet HEAD -- tools graph/gfx950-11 orchestration
        orchestration/bin/ptq check-frozen graph/gfx950-11/prices.json
        mkdir "$folder"
        printf '%s\n' "$pin" >"$folder/pin"
        PYTHONPATH=tools:tools/demand HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES='' \
            python3 -B -m gfx950_11.gate command >"$folder/control"
        git show c4352337187:polymorphic-tensile/orchestration/slurm_worker.py >"$folder/slurm_worker.py"
        cp tools/gfx950_11/{gate,inventory}.py orchestration/gpu-lock.sh graph/gfx950-11/{inventory,build,prices}.json "$folder/"
        (cd "$folder" && sha256sum *.py *.sh *.json control pin >manifest)
        tar -C "$folder" -cf - . | "${login[@]}" "set -eu; umask 077; mkdir $remote; cd $remote; tar -xf -"
        "${login[@]}" "cd $remote && bash -s" <<'SUBMIT' >"$folder/id"
set -euo pipefail
umask 077
test -z "$(squeue --me --states=PENDING -h -o '%T')"
test -z "$(squeue --me --states=RUNNING,COMPLETING -h -o '%j' | grep '^pt-p5-' || :)"
node=$(cat ../inventory/node)
[[ $node =~ ^[A-Za-z0-9.-]+$ ]]
sbatch --parsable --no-requeue --nodelist="$node" --nodes=1 --ntasks=1 --gres=gpu:mi355x:1 --cpus-per-task=2 \
    --mem=6G --time=00:03:00 --output=job.log --job-name=pt-p5-gate <<'JOB' | cut -d';' -f1 | tee id
#!/bin/bash
set -euo pipefail
umask 077
ulimit -c 0
echo "$SLURM_JOB_ID" >started
trap 'echo $? >result.tmp; mv result.tmp result' EXIT
sha256sum --status -c manifest
test "$SLURM_JOB_NAME:$SLURM_NNODES:$SLURM_NTASKS" = 'pt-p5-gate:1:1'
export PT_CPU_ONLY=0 ROCM_PATH=/opt/rocm LC_ALL=C PYTHONNOUSERSITE=1
export PATH=$ROCM_PATH/bin:$ROCM_PATH/llvm/bin:/usr/local/bin:/usr/bin:/bin
build=$HOME/pt-data/codex-gfx950-11/build
export LD_LIBRARY_PATH=$build/library:$build/tensilelite:$ROCM_PATH/lib:$ROCM_PATH/llvm/lib
unset PYTHONPATH VIRTUAL_ENV PT_PERFWAVE_FROZEN
if [[ -z ${ROCR_VISIBLE_DEVICES:-}${HIP_VISIBLE_DEVICES:-} ]]; then export ROCR_VISIBLE_DEVICES=$SLURM_JOB_GPUS; fi
timeout -k 5 160 bash gpu-lock.sh -w 2 python3 -B gate.py compute
JOB
SUBMIT
        [[ $(cat "$folder/id") =~ ^[0-9]+$ ]]
        echo 'one untimed p5-3 gate submitted' ;;
    status|fetch)
        job=$(cat "$folder/id")
        [[ $job =~ ^[0-9]+$ ]]
        status=$("${login[@]}" "cd $remote && test \"\$(cat id)\" = $job &&
            if test -f result && test \"\$(cat started)\" = $job; then echo exit \$(cat result);
            else squeue --me -j $job --name=pt-p5-gate -h -o '%T'; fi")
        echo "$status"
        if [[ $1 = fetch ]]; then
            [[ $status =~ ^exit\ [0-9]+$ ]]
            df -B1G --output=avail /
            (( $(df -B1 --output=avail / | tail -1) >= 50 * 1024**3 ))
            (( $(du -sb "${folder%/*}" | cut -f1) < 850000000 ))
            rsync -a --max-size=4m -e 'ssh -o BatchMode=yes' -- "$PT_SLURM_HOST:$remote/" "$folder/out/"
            cmp "$folder/id" "$folder/out/started"
            cmp "$folder/manifest" "$folder/out/manifest"
            (cd "$folder/out" && sha256sum --status -c manifest)
        fi ;;
    *) exit 2 ;;
esac
