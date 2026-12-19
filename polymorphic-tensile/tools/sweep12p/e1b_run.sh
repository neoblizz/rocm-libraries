#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/sweep12p/e1b_run.sh FIRST STOP
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $1 =~ ^[0-9]+$ && $2 =~ ^[0-9]+$ ]] && (( $1 < $2 && $2 <= 272 )) || exit 2
data=$HOME/pt-data/codex-sweep12p
remote=(ssh -o BatchMode=yes -- "${PT_POOL_HOST:?set pool alias}")
dst=pt-data/codex-sweep12p/e1b
seal=graph/codex-sweep12p/e1b-freeze.json
orchestration/bin/ptq check-frozen "$seal"
if [[ $1 == 0 ]]; then
    tools/sweep12p/mask.sh python3 -B -m sweep12p.e1b publish
    mkdir -p "$data/e1b"
    cp "$data/e1b-witness.json" "$data/e1b/e1-witness.json"
    cp "$seal" "$data/e1b/e1-freeze.json"
    rsync -az -e 'ssh -o BatchMode=yes' "$data/e1b/e1-witness.json" "$data/e1b/e1-freeze.json" tools/sweep12p/e1b_run.sh tools/sweep12p/e1_{stage.py,trace.cpp,time.py,pool.py,run.sh} "$PT_POOL_HOST:$dst/"
fi
push=$(python3 -c 'from datetime import datetime;import json,sys; print(int(datetime.fromisoformat(json.load(open(sys.argv[1]))["publication"]["pushed"]).timestamp()))' "$data/e1b-witness.json")
clock=$("${remote[@]}" date +%s)
if (( $(date +%s) < clock )); then clock=$(date +%s); fi
if (( clock < push+62 )); then sleep "$((push+62-clock))"; fi
for ((first=$1;first<$2;first+=8)); do
    stop=$((first+8 < $2 ? first+8 : $2))
    date -Is
    echo "timing $first..$stop"
    "${remote[@]}" bash -se -- "$first" "$stop" <<'REMOTE'
set -euo pipefail
umask 077
cd ~/pt-data/codex-sweep12p/e1b
pool=$HOME/pt-pool/ptpool.sh
test ! -e ~/pt-locks/pool/HOLD
test "$(df -Pk ~ | awk 'END{print $4}')" -ge 4194304
/opt/rocm/bin/rocm-smi --showuse | grep 'GPU\[0\]'
"$pool" gpus | grep -qx 0
mkdir -p timed
[[ $1 == 0 && ! -e timed/time.jsonl || $(wc -l <timed/time.jsonl) == "$1" ]]
"$pool" meta >"timed/before-$1.json"
timeout 275 "$pool" run 0 python3 -B e1_time.py "$1" "$2"
"$pool" meta >"timed/after-$1.json"
test "$(wc -l <timed/time.jsonl)" == "$2"
REMOTE
    rsync -az -e 'ssh -o BatchMode=yes' "$PT_POOL_HOST:$dst/timed/" "$data/e1b-timed/"
done
