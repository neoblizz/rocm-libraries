#!/usr/bin/env bash
# Usage: PT_SLURM_HOST=<private> bash tools/gfx950_11/job.sh submit|status|fetch build-01|ga4-01
set -euo pipefail
umask 077
prefix=pt-data/codex-gfx950-11
name=${2:?need build-NN}
[[ $name =~ ^(build|ga4)-[0-9]{2}$ ]]
remote=$prefix/jobs/$name
folder=$HOME/$remote
login=(ssh -o BatchMode=yes -o ConnectTimeout=15 -- "${PT_SLURM_HOST:?private login required}")
case $1 in
    submit)
        pin=$(git rev-parse HEAD)
        test "$pin" = "$(git rev-parse origin/pt/codex-gfx950-11)"
        test "$pin" = "$(cat "$HOME/$prefix/bundle/tools.commit")"
        git diff --exit-code --quiet HEAD -- tools/gfx950_11
        mkdir -p "${folder%/*}"
        mkdir "$folder"
        "${login[@]}" "bash -s -- $name $pin" <<'SUBMIT' >"$folder/id"
set -euo pipefail
umask 077
cd pt-data/codex-gfx950-11
test "$(cat bundle/tools.commit)" = "$2"
test -z "$(squeue --me --states=PENDING -h -o '%T')"
test -z "$(squeue --me --states=RUNNING,COMPLETING -h -o '%j' | grep '^pt-p5-' || :)"
mkdir -p jobs
mkdir "jobs/$1"
cd "jobs/$1"
sbatch --parsable --no-requeue --nodes=1 --ntasks=1 --gres=gpu:mi355x:1 --cpus-per-task=16 --mem=56G --time=00:10:00 \
    --output=job.log --job-name="pt-p5-$1" <<'JOB' | cut -d';' -f1 | tee id
#!/bin/bash
set -euo pipefail
umask 077
echo "$SLURM_JOB_ID" >started
trap 'echo $? >result.tmp; mv result.tmp result' EXIT
test "$SLURM_JOB_NAME" = "pt-p5-${PWD##*/}"
export PT_CPU_ONLY=1 HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES='' LC_ALL=C
timeout -k 10s 570s bash ../../bundle/build.sh
JOB
SUBMIT
        [[ $(cat "$folder/id") =~ ^[0-9]+$ ]]
        echo "$name submitted" ;;
    status|fetch)
        job=$(cat "$folder/id")
        [[ $job =~ ^[0-9]+$ ]]
        status=$("${login[@]}" "cd $remote && test \"\$(cat id)\" = $job &&
            if test -f result && test \"\$(cat started)\" = $job; then echo exit \$(cat result);
            else squeue --me -j $job --name=pt-p5-$name -h -o '%T'; fi")
        echo "$name $status"
        if [[ $1 = fetch ]]; then
            [[ $status =~ ^exit\ [0-9]+$ ]]
            df -B1G --output=avail /
            (( $(df -B1 --output=avail / | tail -1) >= 50 * 1024**3 ))
            (( $(du -sb "$HOME/$prefix" | cut -f1) < 850000000 ))
            rsync -a --max-size=48m -e 'ssh -o BatchMode=yes' -- "$PT_SLURM_HOST:$remote/" "$folder/out/"
            cmp "$folder/id" "$folder/out/started"
            cmp "$folder/id" "$folder/out/id"
            if [[ $status == 'exit 0' ]]; then (cd "$folder/out" && sha256sum --status -c files.sha256); fi
        fi ;;
    *) exit 2 ;;
esac
