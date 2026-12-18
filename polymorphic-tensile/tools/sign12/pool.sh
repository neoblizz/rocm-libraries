#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/sign12/pool.sh stage | run C|R 0|32|64 | fetch C|R 0|32|64
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
data=pt-data/codex-sign12
remote=(ssh -o BatchMode=yes -- "${PT_POOL_HOST:?set the primary pool alias}")
copy=(rsync -az -e 'ssh -o BatchMode=yes')
if [[ $1 == stage ]]; then
    PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
        unshare -mc --keep-caps sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec "$@"' \
        mask python3 -B -m sign12.f1 stage
    "${remote[@]}" "mkdir -p -m700 '$data' && mkdir -m700 '$data/f1-stage'"
    "${copy[@]}" "$HOME/$data/f1-stage/" "$PT_POOL_HOST:$data/f1-stage/"
    exit
fi
[[ $2 =~ ^[CR]$ && $3 =~ ^(0|32|64)$ ]]
tag=f1-SG-$2-$3
if [[ $1 == fetch ]]; then
    "${remote[@]}" "cd '$data' && test \"\$(cat '$tag.exit')\" = 0"
    "${copy[@]}" "$PT_POOL_HOST:$data/$tag/" "$HOME/$data/$tag/"
    "${copy[@]}" "$PT_POOL_HOST:$data/f1-stage/polymorphic-tensile/orchestration/ledger/ledger.jsonl" "$HOME/$data/f1-ledger.jsonl"
    exit
fi
[[ $1 == run ]]
git fetch -q origin pt/codex-sweep12p
tools/cover11/cpu.sh python3 -B -m sign12.clear "$HOME/$data/f1-stage/published.json"
"${remote[@]}" bash -s -- "$2" "$3" "$tag" <<'REMOTE'
set -euo pipefail
umask 077
cd ~/pt-data/codex-sign12
test ! -e ~/pt-locks/pool/HOLD
[[ ! -e $3 && ! -e $3.exit && ! -e $3.log && $(df -Pk . | awk 'END{print $4}') -ge 5242880 ]]
export PATH=/opt/rocm/bin:$PATH PYTHONPATH=tools
rocm-smi --showuse | grep 'GPU use'
base=$PWD
trap 'echo $? > "$base/$3.exit"' EXIT
cd f1-stage/polymorphic-tensile
[[ ! -e ~/pt-locks/pool/HOLD ]]
timeout -k 5s 120s python3 -B -m sign12.f1 run "$1" "$2" >"$base/$3.log" 2>&1
tail -1 "$base/$3.log"
REMOTE
