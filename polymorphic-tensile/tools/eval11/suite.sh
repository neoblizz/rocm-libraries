#!/usr/bin/env bash
# Usage: tools/eval11/suite.sh A[+L3] ATTEMPT_NUMBER  # pool side, run by transfer.sh only
set -euo pipefail
umask 077
export PATH="/opt/rocm/bin:$PATH" PYTHONPATH=tools
[[ $# == 2 && ( $1 == L15 || $1 =~ ^(A|L([3-9]|1[134]))(\+L([3-9]|1[134]))*$ ) && $2 =~ ^[1-9][0-9]*$ ]]
data="$HOME/pt-data/codex-eval11"
hold="$HOME/pt-locks/pool/HOLD"
owner="codex-eval11 $1 $(date -Is)"
IFS=+ read -ra panels <<<"$1"
release_hold() {
    if [[ -f $hold && $(<"$hold") == "$owner" ]]; then rm -- "$hold"; fi
}
(set -C; echo "$owner" >"$hold")
trap release_hold EXIT
trap 'exit 130' INT TERM HUP
deadline=$((SECONDS+620))
until [[ $(orchestration/ptpool.sh gpus | sort -n | paste -sd, -) == 0,1,2,3,4,5,6,7 ]]; do
    (( SECONDS < deadline )) || exit 75
    sleep 3
done
for panel in "${panels[@]}"; do
    tag="${panel,,}-timed$2"
    cd "$data/$tag-stage/polymorphic-tensile"
    status=0
    timeout -k 15s 560s python3 -B -m eval11.timed run "$panel" "$data/$tag" >"$data/$tag.log" 2>&1 || status=$?
    echo "$status" >"$data/$tag.exit"
    (( status == 0 )) || exit "$status"
done
