#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/eval12/transfer.sh launch|fetch blind|timed SG|ST|LK|K2|FB|DR ATTEMPT
set -euo pipefail
umask 077
: "${PT_POOL_HOST:?set primary pool alias}"
[[ $# == 4 && $1 =~ ^(launch|fetch)$ && $2 =~ ^(blind|timed)$ && $3 =~ ^(SG|SG2|ST|LK|K2|FB|DR|P[0-9]{2,3})$ && $4 =~ ^[1-9][0-9]*$ ]]
[[ $3 != DR || $2 == timed ]]
cd "$(dirname "$0")/../.."
tag="${3,,}-$2$4"
data=pt-data/codex-eval12
if [[ $3 == P* || $3 == SG2 ]]; then data=pt-data/codex-sweep12p; fi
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
module=pool
if [[ $2 == timed ]]; then module=timed; fi
export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
unshare -mc --keep-caps sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec "$@"' mask \
    python3 -B -m "eval12.$module" stage "$3" "$work/$tag-stage"
"${remote[@]}" "cd '$data' && test ! -e '$tag' && test ! -e '$tag.exit' && mkdir -m700 '$tag-stage'"
"${copy[@]}" "$work/$tag-stage/" "$PT_POOL_HOST:$data/$tag-stage/"
{
    date +%s.%N
    "${remote[@]}" 'date +%s.%N'
    date +%s.%N
} > "$work/$tag.clock"
awk 'NR==1{a=$1} NR==2{b=$1} NR==3{c=$1} END{exit !(NR==3 && a<=c && a-b>-120 && c-b<120)}' "$work/$tag.clock"
"${remote[@]}" bash -s -- "$3" "$tag" "$module" "$data" <<'REMOTE'
set -euo pipefail
umask 077
cd "$HOME/$4/$2-stage/polymorphic-tensile"
[[ $(df -Pk . | awk 'END{print $4}') -ge 4194304 && ! -e $HOME/pt-locks/pool/HOLD ]]
setsid -f bash -c '
    set -euo pipefail
    export PYTHONPATH=tools PATH="/opt/rocm/bin:$PATH"
    data="$HOME/$4"
    hold="$HOME/pt-locks/pool/HOLD"
    owner="${data##*/} $1 $(date -Is)"
    limit=560
    if [[ $1 == P* || $1 == SG2 ]]; then limit=280; fi
    finish() {
        local status=$?
        if [[ $3 == timed && -f $hold && $(<"$hold") == "$owner" ]]; then rm -- "$hold"; fi
        echo "$status" >"$data/$2.exit"
    }
    trap "finish \"\$@\"" EXIT
    trap "exit 130" INT TERM HUP
    if [[ $3 == timed ]]; then
        (set -C; echo "$owner" >"$hold")
        deadline=$((SECONDS+620))
        until [[ $(orchestration/ptpool.sh gpus | sort -n | paste -sd, -) == 0,1,2,3,4,5,6,7 ]]; do
            (( SECONDS < deadline )) || exit 75
            sleep 3
        done
    fi
    [[ $(df -Pk . | tail -1 | tr -s " " | cut -d" " -f4) -ge 4194304 ]]
    timeout -k 15s "${limit}s" python3 -B -m "eval12.$3" run "$1" "$data/$2"
' worker "$1" "$2" "$3" "$4" >"../../$2.log" 2>&1 </dev/null
REMOTE
echo "detached controller: $tag"
