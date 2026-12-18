#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/eval12/transfer.sh launch|fetch blind SG|ST|LK|K2|FB ATTEMPT
set -euo pipefail
umask 077
: "${PT_POOL_HOST:?set primary pool alias}"
[[ $# == 4 && $1 =~ ^(launch|fetch)$ && $2 == blind && $3 =~ ^(SG|ST|LK|K2|FB)$ && $4 =~ ^[1-9][0-9]*$ ]]
cd "$(dirname "$0")/../.."
tag="${3,,}-$2$4"
data=pt-data/codex-eval12
work="$HOME/$data"
remote=(ssh -o BatchMode=yes -- "$PT_POOL_HOST")
copy=(rsync -az -e 'ssh -o BatchMode=yes')
if [[ $1 == fetch ]]; then
    code=$("${remote[@]}" "cd '$data' && cat '$tag.exit'")
    "${copy[@]}" "$PT_POOL_HOST:$data/$tag.log" "$work/"
    if [[ $code != 0 ]]; then echo "worker exit $code; inspect private log" >&2; exit 1; fi
    "${copy[@]}" "$PT_POOL_HOST:$data/$tag/" "$work/$tag/"
    exit 0
fi
[[ ! -e $work/$tag && ! -e $work/$tag.clock ]]
export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
unshare -mc --keep-caps sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec "$@"' mask \
    python3 -B -m eval12.pool stage "$3" "$work/$tag-stage"
"${remote[@]}" "cd '$data' && test ! -e '$tag' && test ! -e '$tag.exit' && mkdir -m700 '$tag-stage'"
"${copy[@]}" "$work/$tag-stage/" "$PT_POOL_HOST:$data/$tag-stage/"
{
    date +%s.%N
    "${remote[@]}" 'date +%s.%N'
    date +%s.%N
} > "$work/$tag.clock"
awk 'NR==1{a=$1} NR==2{b=$1} NR==3{c=$1} END{exit !(NR==3 && a<=c && a-b>-120 && c-b<120)}' "$work/$tag.clock"
"${remote[@]}" bash -s -- "$3" "$tag" <<'REMOTE'
set -euo pipefail
umask 077
cd "$HOME/pt-data/codex-eval12/$2-stage/polymorphic-tensile"
[[ $(df -Pk . | awk 'END{print $4}') -ge 4194304 && ! -e $HOME/pt-locks/pool/HOLD ]]
setsid -f bash -c '
    export PYTHONPATH=tools
    data="$HOME/pt-data/codex-eval12"
    status=0
    timeout -k 15s 560s python3 -B -m eval12.pool run "$1" "$data/$2" || status=$?
    echo "$status" >"$data/$2.exit"
' worker "$1" "$2" >"../../$2.log" 2>&1 </dev/null
REMOTE
echo "detached controller: $tag"
