#!/usr/bin/env bash
# Usage: PT_SLURM_HOST=... tools/sweep12s/inventory.sh submit|fetch s12-inv01
set -euo pipefail
umask 077
[[ $2 =~ ^s12-inv[0-9]{2}$ ]]
root=pt-data/codex-sweep12s/$2
remote=(ssh -o BatchMode=yes -o ConnectTimeout=15 "${PT_SLURM_HOST:?}")
case $1 in
  submit)
    mkdir "$HOME/$root"
    git show ca78567dc7e:polymorphic-tensile/orchestration/slurm_worker.py > "$HOME/$root/worker.py"
    if [[ $2 == s12-inv0[5-9] ]]; then
      tools/cover11/cpu.sh python3 -B -c 'from sweep12s import stratum as s, transport as t; import sys; raw=t.source("orchestration/slurm_worker.py"); s.alternate(raw); sys.stdout.buffer.write(s.variant(raw,s.ALT,True,s.SECOND))' > "$HOME/$root/worker.py"
    fi
    "${remote[@]}" "set -eu; umask 077; mkdir -p pt-data/codex-sweep12s; mkdir $root; cd $root; cat >worker.py" < "$HOME/$root/worker.py"
    flags='--array=0-1'
    if [[ -n ${PT_SLURM_EXCLUDE:-} ]]; then
      [[ $PT_SLURM_EXCLUDE =~ ^[a-zA-Z0-9_.-]+(,[a-zA-Z0-9_.-]+)*$ && -z ${PT_SLURM_NODE:-} ]]
      flags+=" --exclude=$PT_SLURM_EXCLUDE"
    fi
    if [[ -n ${PT_SLURM_NODE:-} ]]; then
      [[ $PT_SLURM_NODE =~ ^[a-zA-Z0-9_.-]+$ ]]
      flags="--array=0 --nodelist=$PT_SLURM_NODE"
    fi
    resource=gfx942-mi300x
    if [[ ${PT_SLURM_ALTERNATE:-0} == 1 ]]; then
      [[ -n ${PT_SLURM_NODE:-} && $2 == s12-inv0[4-9] ]]
      resource=mi300
      flags="--array=0-1 --nodelist=$PT_SLURM_NODE --partition=mi300x"
    fi
    "${remote[@]}" "cd $root && sbatch --parsable --exclusive $flags --nodes=1 --ntasks=1 --no-requeue --time=00:03:00 --mem=0 --output=%a.log --job-name=pt-$2 --cpus-per-task=2 --gres=gpu:$resource:8" <<'BATCH' | tee "$HOME/$root/id"
#!/bin/bash
set -euo pipefail
umask 077
mkdir "$SLURM_ARRAY_TASK_ID"
cd "$SLURM_ARRAY_TASK_ID"
printf '%s\n' "$SLURM_JOB_ID" > started
trap 'printf "%s\n" "$?" > result.tmp; mv result.tmp result' EXIT
printf '%s\n' "$SLURMD_NODENAME" > node
export PT_CPU_ONLY=0 PT_SLURM_CAMPAIGN=codex-burst12 LC_ALL=C
export ROCM_PATH="$HOME/pt-data/codex-burst11/sdk/opt/rocm-7.1.0"
if [[ $SLURM_JOB_NAME == pt-s12-inv0[4-9] ]]; then export ROCM_PATH="$HOME/pt-data/codex-sweep12s/sdk"; fi
if [[ $SLURM_JOB_NAME == pt-s12-inv04 ]]; then export ROCM_PATH=/opt/rocm; fi
export PATH="$ROCM_PATH/bin:$ROCM_PATH/llvm/bin:$PATH"
export LD_LIBRARY_PATH="$ROCM_PATH/lib:$ROCM_PATH/llvm/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
if [[ ${SLURM_JOB_NAME} != pt-s12-inv01 ]]; then
    export LD_LIBRARY_PATH="$HOME/pt-data/codex-burst12/aql/opt/rocm-7.1.0/lib:$LD_LIBRARY_PATH"
fi
timeout -k 10s 150s python3 -B ../worker.py mi300x "${SLURM_JOB_NAME#pt-}"
BATCH
    ;;
  fetch)
    id=$(cat "$HOME/$root/id")
    [[ $id =~ ^[0-9]+$ ]]
    "${remote[@]}" "squeue --me -h -r -j $id -o '%i %j %t %M'; sacct -D -X -nP -j $id -o JobID,JobName,State,ExitCode,Elapsed,Start,End" | tee "$HOME/$root/accounting"
    rsync -a -e 'ssh -o BatchMode=yes' "$PT_SLURM_HOST:$root/" "$HOME/$root/out/"
    cmp "$HOME/$root/worker.py" "$HOME/$root/out/worker.py"
    ;;
  *) exit 2 ;;
esac
