#!/usr/bin/env bash
# Usage: PT_SLURM_HOST=<private> bash tools/gfx950_11/inventory.sh submit|status|fetch
set -euo pipefail
umask 077
remote=pt-data/codex-gfx950-11/inventory
local_dir=$HOME/$remote
ssh_cmd=(ssh -o BatchMode=yes -o ConnectTimeout=15 -- "${PT_SLURM_HOST:?private login required}")
case ${1:-} in
    submit)
        mkdir "$local_dir"
        git show c4352337187:polymorphic-tensile/orchestration/slurm_worker.py >"$local_dir/slurm_worker.py"
        cp tools/gfx950_11/inventory.py orchestration/gpu-lock.sh "$local_dir/"
        tar -C "$local_dir" -cf - slurm_worker.py inventory.py gpu-lock.sh | "${ssh_cmd[@]}" \
            "set -eu; umask 077; mkdir -p ${remote%/*}; mkdir $remote; cd $remote; tar -xf -"
        "${ssh_cmd[@]}" "cd $remote && bash -s" <<'SUBMIT' >"$local_dir/id"
set -eu
umask 077
test -z "$(squeue --me --states=PENDING -h -o '%T')"
sbatch --parsable --no-requeue --nodes=1 --ntasks=1 --gres=gpu:mi355x:1 --cpus-per-task=2 --mem=6G \
    --time=00:03:00 --output=job.log --job-name=pt-p5-inventory <<'JOB' | cut -d';' -f1 | tee id
#!/bin/bash
set -eu
umask 077
echo "$SLURM_JOB_ID" >started
trap 'echo $? >result.tmp; mv result.tmp result' EXIT
test "$SLURM_JOB_NAME" = pt-p5-inventory
echo "$SLURMD_NODENAME" >node
export PT_CPU_ONLY=0 LC_ALL=C ROCM_PATH=/opt/rocm
export PATH=$ROCM_PATH/bin:$ROCM_PATH/llvm/bin:$PATH
export LD_LIBRARY_PATH=$ROCM_PATH/lib:$ROCM_PATH/llvm/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
if [[ -z ${ROCR_VISIBLE_DEVICES:-}${HIP_VISIBLE_DEVICES:-} ]]; then export ROCR_VISIBLE_DEVICES=$SLURM_JOB_GPUS; fi
timeout -k 5 160 bash gpu-lock.sh -w 2 python3 -B inventory.py
JOB
SUBMIT
        [[ $(cat "$local_dir/id") =~ ^[0-9]+$ ]]
        echo submitted ;;
    status|fetch)
        job=$(cat "$local_dir/id")
        [[ $job =~ ^[0-9]+$ ]]
        status=$("${ssh_cmd[@]}" "cd $remote && test \"\$(cat id)\" = $job &&
            if test -f result && test \"\$(cat started)\" = $job; then echo exit \$(cat result);
            else squeue --me -j $job --name=pt-p5-inventory -h -o '%T'; fi")
        echo "$status"
        if [[ $1 = fetch ]]; then
            [[ $status =~ ^exit\ [0-9]+$ ]]
            df -B1G --output=avail /
            (( $(df -B1 --output=avail / | tail -1) >= 50 * 1024**3 ))
            rsync --max-size=4m -a -e 'ssh -o BatchMode=yes' -- "$PT_SLURM_HOST:$remote/" "$local_dir/out/"
            cmp "$local_dir/id" "$local_dir/out/started"
            cmp "$local_dir/inventory.py" "$local_dir/out/inventory.py"
        fi ;;
    *) exit 2 ;;
esac
