#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/tcov11/disk.py tools/tcov11/dispatch.sh ABI TAG GPU [staged]
set -euo pipefail
cd "$(dirname "$0")/../.."
: "${PT_POOL_HOST:?set privately}"
abi=$1 tag=$2 gpu=$3 name=${2}proof base=pt-data/codex-tcov11
[[ $abi =~ ^abi[a-z0-9]+$ && $tag =~ ^x4[a-z]a$ && $gpu =~ ^[0-367]$ && ${4:-new} =~ ^(new|staged)$ ]]
remote=(ssh -o BatchMode=yes -- "$PT_POOL_HOST")
guard="test ! -e pt-locks/pool/HOLD && test ! -e $base/$name"
count=0
for attempt in {1..18}; do
    tools/tcov11/disk.py true
    if idle=$("${remote[@]}" "$guard || exit 75; cd '$base' && ./ptpool.sh gpus"); then
        idle=${idle//$'\n'/ }
        printf '%s free: %s\n' "$(date -Is)" "$idle"
        if [[ " $idle " == *" $gpu "* ]]; then count=$((count+1)); else count=0; fi
    else
        status=$?
        [[ $status == 1 ]] || exit "$status"
        printf '%s no confirmed ownership\n' "$(date -Is)"
        count=0
    fi
    if [[ $count -ge 3 ]]; then break; fi
    sleep 4
done
[[ $count -ge 3 ]] || exit 75
tools/tcov11/disk.py true
if [[ ${4:-new} == staged ]]; then
    stage="$name-stage/polymorphic-tensile"
    pin=$(git -C "$HOME/$base/$stage" rev-parse HEAD)
    git merge-base --is-ancestor "$pin" origin/pt/codex-tcov11
    "${remote[@]}" "$guard && cd '$base/$stage' && test \"\$(git rev-parse HEAD)\" = '$pin' &&
        PYTHONPATH=tools timeout 260s python3 -B -m tcov11.gates run '$tag' '$name' '$abi' '$gpu'"
else
    tools/tcov11/pool.sh run "$abi" "$tag" "$name" "$gpu"
fi
date -Is
tools/tcov11/disk.py true
tools/tcov11/pool.sh fetch "$abi" "$tag" "$name" "$gpu"
"${remote[@]}" "test ! -e pt-locks/pool/HOLD && cd '$base' && ./ptpool.sh gpus" | xargs echo 'free after:'
