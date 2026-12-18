#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/eval10/transfer.sh launch|fetch E|F|G|L|L2 ATTEMPT_NUMBER
set -euo pipefail
: "${PT_POOL_HOST:?set primary pool alias}"
[[ $# == 3 && $1 =~ ^(launch|fetch)$ && $2 =~ ^(E|F|G|L|L2)$ && $3 =~ ^[1-9][0-9]*$ ]]
cd "$(dirname "$0")/../.."
tag="${2,,}-run$3"
data="pt-data/codex-eval10"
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
unshare -mc --keep-caps sh -c 'mount --bind /dev/null /dev/dxg && exec "$@"' sh \
    python3 -B -m eval10.timed stage "$2" "$work/$tag-stage"
"${remote[@]}" "cd '$data' && test ! -e '$tag' && test ! -e '$tag.exit' && mkdir '$tag-stage'"
"${copy[@]}" "$work/$tag-stage/" "$PT_POOL_HOST:$data/$tag-stage/"
{
    date +%s.%N
    "${remote[@]}" 'date +%s.%N'
    date +%s.%N
} >"$work/$tag.clock"
if [[ $2 == L || $2 == L2 ]]; then
    unshare -rm sh -c 'mount --bind /dev/null /dev/dxg && exec "$@"' sh python3 -B -c \
        'import sys; from eval10.timed import clock_bounds; clock_bounds(list(map(float, sys.stdin)))' <"$work/$tag.clock"
fi
"${remote[@]}" bash -s -- "$2" "$tag" <<'REMOTE'
set -eu
cd "$HOME/pt-data/codex-eval10/$2-stage/polymorphic-tensile"
setsid -f bash -c '
    data="$HOME/pt-data/codex-eval10"
    PYTHONPATH=tools python3 -B -m eval10.timed run "$1" "$data/$2"
    echo "$?" >"$data/$2.exit"
' worker "$1" "$2" >"../../$2.log" 2>&1 </dev/null
REMOTE
echo "detached controller: $tag"
