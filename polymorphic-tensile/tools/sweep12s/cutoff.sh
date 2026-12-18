#!/usr/bin/env bash
# Usage: PT_SLURM_HOST=... tools/sweep12s/cutoff.sh [--cancel-pending] (inventory 03 only).
set -euo pipefail
umask 077
root=pt-data/codex-sweep12s/s12-inv03
job=$(cat "$HOME/$root/id")
[[ $job == 68907936 ]]
remote=(ssh -o BatchMode=yes -o ConnectTimeout=15 "${PT_SLURM_HOST:?}")
if [[ ${1:-} == --cancel-pending ]]; then
    (( $(date +%s) >= $(date -d 2026-12-18T08:23:18-08:00 +%s) ))
    "${remote[@]}" 'bash -se' <<'REMOTE'
cd pt-data/codex-sweep12s/s12-inv03
set -euo pipefail
test ! -e 0/started && test ! -e 1/started || exit 2
state=$(squeue --me -r -h -j 68907936 -o '%i %j %t' | sort)
[[ $state == $'68907936_0 pt-s12-inv03 PD\n68907936_1 pt-s12-inv03 PD' ]] || exit 3
scancel --state=PENDING --name=pt-s12-inv03 --user="$(id -un)" 68907936
REMOTE
elif [[ $# != 0 ]]; then
    exit 2
fi
"${remote[@]}" 'squeue --me -h -r -j 68907936 -o "%i %j %t %M"; sacct -D -X -nP -j 68907936 -o JobID,JobName,State,ExitCode,Elapsed,Start,End' | tee "$HOME/$root/accounting"
