#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/sweep12p/e1b_continue.sh start  (D32; one continuation only)
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
data=$HOME/pt-data/codex-sweep12p/e1b-d32
runner=tools/sweep12p/e1b_run.sh
remote=(ssh -o BatchMode=yes -o ConnectTimeout=10 -- "${PT_POOL_HOST:?set pool alias}")
if [[ $1 == start ]]; then
    mkdir "$data"
    setsid -f nohup tools/sweep12p/e1b_continue.sh worker >"$data/log" 2>&1 </dev/null
    exit
fi
[[ $1 == worker ]]
set -C
echo "$$" >"$data/pid"
finish() {
    code=$?
    set +e
    {
        echo "exit=$code local=$(date -Is)"
        grep '^timing ' "$data/log" | tail -1
        "${remote[@]}" 'echo "pool=$(date -Is)"; if test -e ~/pt-locks/pool/HOLD; then echo HOLD; else echo no-HOLD; fi; wc -l < ~/pt-data/codex-sweep12p/e1b/timed/time.jsonl' || echo pool-unreachable
    } >"$data/exit.tmp"
    mv "$data/exit.tmp" "$data/exit"
}
trap finish EXIT
trap 'exit 130' INT TERM
sha=$(python3 -c 'import json; print(json.load(open("graph/codex-sweep12p/e1b-freeze.json"))["sources"]["e1b_run.sh"])')
echo "$sha  $runner" | sha256sum -c -
sed -e 's/first+=8/first+=4/' -e 's/first+8/first+4/g' "$runner" >"$data/runner.sh"
bash -c "$(cat "$data/runner.sh")" "$runner" 16 272
