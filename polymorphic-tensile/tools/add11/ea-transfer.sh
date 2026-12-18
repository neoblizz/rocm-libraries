#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... bash tools/add11/ea-transfer.sh ea00..ea10 NEW_RUN 0,1,2,3 [fetch]
set -euo pipefail
: "${PT_POOL_HOST:?set the primary pool privately}"
[[ $1 =~ ^ea(0[0-9]|10)$ && $2 =~ ^ea[0-9][0-9]-[0-9]+$ && $1 == "${2%-*}" && $3 == 0,1,2,3 ]]
data="$HOME/pt-data/codex-add11/$2"
remote="pt-data/codex-add11/$2"
pool() { ssh -o BatchMode=yes -- "$PT_POOL_HOST" "$@"; }
if [[ ${4:-} != fetch ]]; then
    pool 'test ! -e ~/pt-locks/pool/HOLD'
    export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
    unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec "$@"' \
        sh python3 -B -m add11.ea_run stage "$data"
    pool "mkdir '$remote'"
    rsync -az -e 'ssh -o BatchMode=yes' "$data/" "$PT_POOL_HOST:$remote/"
    pool "cd '$remote' && test ! -e ~/pt-locks/pool/HOLD && bash -s -- '$1' '$3'" <<'REMOTE'
set -eu
setsid -f bash -c '
    cd polymorphic-tensile || exit 2
    export PATH=/opt/rocm/bin:$PATH PYTHONPATH=tools
    test ! -e ~/pt-locks/pool/HOLD && python3 -B -m add11.ea_run "$@"
    result=$?
    echo "$result" > ../status.tmp
    mv ../status.tmp ../status
    exit "$result"
' controller "$@" </dev/null >worker.log 2>&1
REMOTE
fi
for attempt in {1..120}; do
    state=$(pool "cd '$remote' && if test -e status; then cat status; else echo running; fi")
    [[ $state == running ]] || break
    sleep 5
done
[[ $state =~ ^[0-9]+$ ]] || exit 75
rsync -az -e 'ssh -o BatchMode=yes' "$PT_POOL_HOST:$remote/worker.log" "$data/"
rsync -az -e 'ssh -o BatchMode=yes' "$PT_POOL_HOST:$remote/result/" "$data/result/"
rsync -az -e 'ssh -o BatchMode=yes' "$PT_POOL_HOST:$remote/polymorphic-tensile/orchestration/ledger/ledger.jsonl" "$data/result/"
exit "$state"
