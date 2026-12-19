#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/sweep12p/f1.sh stage | launch P01 R 0 | fetch P01 R 0
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
data=pt-data/codex-sweep12p
remote=(ssh -o BatchMode=yes -- "${PT_POOL_HOST:?set pool alias}")
copy=(rsync -az -e 'ssh -o BatchMode=yes')
if [[ $1 == stage ]]; then
    tools/sweep12p/mask.sh python3 -B -m sweep12p.filler stage "$HOME/$data/f1-stage"
    "${remote[@]}" "mkdir -m700 '$data/f1-stage'"
    "${copy[@]}" "$HOME/$data/f1-stage/" "$PT_POOL_HOST:$data/f1-stage/"
    exit
fi
[[ $2 =~ ^P0[1-4]$ && $3 =~ ^[RWC]$ && $4 =~ ^[0-9]+$ ]]
tag=f1-$2-$3-$4
if [[ $1 == fetch ]]; then
    "${remote[@]}" "cd '$data' && test \"\$(cat '$tag.exit')\" = 0"
    "${copy[@]}" "$PT_POOL_HOST:$data/$tag/" "$HOME/$data/$tag/"
    exit
fi
[[ $1 == launch ]]
stamp=$(python3 -c 'import datetime,json,sys; print(int(datetime.datetime.fromisoformat(json.load(open(sys.argv[1]))["pushed"]).timestamp()))' "$HOME/$data/f1-stage/published.json")
(( $(date +%s) >= stamp + 62 ))
"${remote[@]}" bash -s -- "$2" "$3" "$4" "$tag" <<'REMOTE'
set -euo pipefail
umask 077
cd ~/pt-data/codex-sweep12p
[[ ! -e ~/pt-locks/pool/HOLD && ! -e $4 && ! -e $4.exit && $(df -Pk . | awk 'END{print $4}') -ge 5242880 ]]
export PATH=/opt/rocm/bin:$PATH PYTHONPATH=tools
rocm-smi --showuse | grep 'GPU use'
setsid -f bash -c '
    set -eu
    base=$PWD
    trap '\''echo $? > "$base/$4.exit"'\'' EXIT
    cd f1-stage/polymorphic-tensile
    [[ ! -e ~/pt-locks/pool/HOLD ]]
    timeout -k 3s 56s python3 -B -m sweep12p.filler run "$1" "$2" "$3" "$base/$4"
' worker "$@" >"$4.log" 2>&1 </dev/null
REMOTE
