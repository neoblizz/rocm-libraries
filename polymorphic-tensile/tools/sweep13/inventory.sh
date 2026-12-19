#!/usr/bin/env bash
# Usage: PT_SLURM_HOST=... tools/sweep13/inventory.sh submit|fetch s13-inv01
set -euo pipefail
umask 077
[[ $2 =~ ^s13-inv[0-9]{2}$ ]]
root=pt-data/codex-sweep13/$2
remote=(ssh -o BatchMode=yes -o ConnectTimeout=15 "${PT_SLURM_HOST:?}")
case $1 in
  submit)
    mkdir "$HOME/$root"
    git show ca78567dc7e:polymorphic-tensile/orchestration/slurm_worker.py > "$HOME/$root/worker.py"
    if [[ $2 == s13-inv02 ]]; then
      tools/cover11/cpu.sh python3 -B -c 'from sweep12s import stratum as s, transport as t; import sys; sys.stdout.buffer.write(s.variant(t.source("orchestration/slurm_worker.py"),s.ALT))' > "$HOME/$root/worker.py"
    fi
    "${remote[@]}" "set -eu; umask 077; mkdir -p pt-data/codex-sweep13; mkdir $root; cd $root; cat >worker.py" < "$HOME/$root/worker.py"
    "${remote[@]}" "cd $root && sbatch --parsable --exclusive --array=0-1%1 --partition=mi300x --nodes=1 --ntasks=1 --no-requeue --time=00:03:00 --mem=0 --output=%a.log --job-name=pt-$2 --cpus-per-task=2 --gres=gpu:mi300:8" <<'BATCH' | tee "$HOME/$root/id"
#!/bin/bash
set -euo pipefail
umask 077
mkdir "$SLURM_ARRAY_TASK_ID"
cd "$SLURM_ARRAY_TASK_ID"
printf '%s\n' "$SLURMD_NODENAME" > node
export PT_CPU_ONLY=0 PT_SLURM_CAMPAIGN=codex-burst12 LC_ALL=C
export ROCM_PATH="$HOME/pt-data/codex-sweep12s/sdk"
export PATH="$ROCM_PATH/bin:$ROCM_PATH/llvm/bin:$PATH"
export LD_LIBRARY_PATH="$ROCM_PATH/lib:$ROCM_PATH/llvm/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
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
