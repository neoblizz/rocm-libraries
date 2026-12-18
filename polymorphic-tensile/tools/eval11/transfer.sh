#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/eval11/transfer.sh launch|fetch blind|timed A|L3|A+L3 ATTEMPT_NUMBER
set -euo pipefail
: "${PT_POOL_HOST:?set primary pool alias}"
[[ $# == 4 && $1 =~ ^(launch|fetch|stage)$ && $2 =~ ^(blind|timed)$ && $4 =~ ^[1-9][0-9]*$ ]]
[[ $3 == L15 || $3 =~ ^(A|L([3-9]|1[134]))(\+L([3-9]|1[134]))*$ ]]
cd "$(dirname "$0")/../.."
umask 077
tag="${3,,}-$2$4"
data="pt-data/codex-eval11"
work="$HOME/$data"
remote=(ssh -o BatchMode=yes -- "$PT_POOL_HOST")
copy=(rsync -az -e 'ssh -o BatchMode=yes')
if [[ $1 == launch && $2 == timed ]]; then
    IFS=+ read -ra panels <<<"$3"
    for panel in "${panels[@]}"; do tools/eval11/transfer.sh stage timed "$panel" "$4"; done
    first="${panels[0],,}-timed$4"
    "${remote[@]}" "cd '$data/$first-stage/polymorphic-tensile' && setsid -f tools/eval11/suite.sh '$3' '$4' >'../../$first.suite' 2>&1 </dev/null"
    echo "detached exclusive controller: $tag"
    exit 0
fi
[[ $3 != *+* ]]
if [[ $1 == fetch ]]; then
    code=$("${remote[@]}" "cd '$data' && cat '$tag.exit'")
    "${copy[@]}" "$PT_POOL_HOST:$data/$tag.log" "$work/"
    if [[ $code != 0 ]]; then echo "worker exit $code; inspect private log" >&2; exit 1; fi
    "${copy[@]}" "$PT_POOL_HOST:$data/$tag/" "$work/$tag/"
    exit 0
fi
[[ ! -e $work/$tag && ! -e $work/$tag.clock ]]
export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mask=(-rm)
if [[ $2 == timed ]]; then mask=(-mc --keep-caps); fi
unshare "${mask[@]}" sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec "$@"' sh \
    python3 -B -m "eval11.$2" stage "$3" "$work/$tag-stage"
"${remote[@]}" "cd '$data' && test ! -e '$tag' && test ! -e '$tag.exit' && mkdir -m700 '$tag-stage'"
"${copy[@]}" "$work/$tag-stage/" "$PT_POOL_HOST:$data/$tag-stage/"
{
    date +%s.%N
    "${remote[@]}" 'date +%s.%N'
    date +%s.%N
} >"$work/$tag.clock"
awk 'NR==1{a=$1} NR==2{b=$1} NR==3{c=$1} END{exit !(NR==3 && a<=c && a-b>-120 && c-b<120)}' "$work/$tag.clock"
if [[ $1 == stage ]]; then exit 0; fi
[[ $2 == blind ]]
"${remote[@]}" bash -s -- "$2" "$3" "$tag" <<'REMOTE'
set -eu
umask 077
cd "$HOME/pt-data/codex-eval11/$3-stage/polymorphic-tensile"
setsid -f bash -c '
    data="$HOME/pt-data/codex-eval11"
    export PYTHONPATH=tools
    status=0
    if [[ $2 == L8 ]]; then
        mkdir "$data/$3" || exit 1
        for part in 0 1; do
            if [[ $part == 1 ]]; then
                sleep 3
                until [[ ! -e $HOME/pt-locks/pool/HOLD && $(orchestration/ptpool.sh gpus | grep -Ecx "4|5") == 2 ]]; do
                    (( SECONDS < 900 )) || { status=75; break; }
                    sleep 5
                done
            fi
            timeout -k 15s 560s python3 -B -m eval11.blind run "$2" "$data/$3/part$part" --part "$part" || { status=$?; break; }
        done
    else
        timeout -k 15s 560s python3 -B -m eval11.blind run "$2" "$data/$3" || status=$?
    fi
    echo "$status" >"$data/$3.exit"
' worker "$1" "$2" "$3" >"../../$3.log" 2>&1 </dev/null
REMOTE
echo "detached controller: $tag"
