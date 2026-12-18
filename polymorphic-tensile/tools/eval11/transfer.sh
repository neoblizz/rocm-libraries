#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/eval11/transfer.sh launch|fetch blind|timed A|L3 ATTEMPT_NUMBER
set -euo pipefail
: "${PT_POOL_HOST:?set primary pool alias}"
[[ $# == 4 && $1 =~ ^(launch|fetch)$ && $2 =~ ^(blind|timed)$ && $3 =~ ^(A|L[3-9][0-9]*)$ && $4 =~ ^[1-9][0-9]*$ ]]
cd "$(dirname "$0")/../.."
umask 077
tag="${3,,}-$2$4"
data="pt-data/codex-eval11"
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
unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; exec "$@"' sh \
    python3 -B -m "eval11.$2" stage "$3" "$work/$tag-stage"
"${remote[@]}" "cd '$data' && test ! -e '$tag' && test ! -e '$tag.exit' && mkdir -m700 '$tag-stage'"
"${copy[@]}" "$work/$tag-stage/" "$PT_POOL_HOST:$data/$tag-stage/"
{
    date +%s.%N
    "${remote[@]}" 'date +%s.%N'
    date +%s.%N
} >"$work/$tag.clock"
awk 'NR==1{a=$1} NR==2{b=$1} NR==3{c=$1} END{exit !(NR==3 && a<=c && a-b>-120 && c-b<120)}' "$work/$tag.clock"
"${remote[@]}" bash -s -- "$2" "$3" "$tag" <<'REMOTE'
set -eu
umask 077
cd "$HOME/pt-data/codex-eval11/$3-stage/polymorphic-tensile"
setsid -f bash -c '
    data="$HOME/pt-data/codex-eval11"
    guard=()
    if [[ $1 == blind ]]; then guard=(timeout -k 15s 560s); fi
    PYTHONPATH=tools "${guard[@]}" python3 -B -m "eval11.$1" run "$2" "$data/$3"
    echo "$?" >"$data/$3.exit"
' worker "$1" "$2" "$3" >"../../$3.log" 2>&1 </dev/null
REMOTE
echo "detached controller: $tag"
