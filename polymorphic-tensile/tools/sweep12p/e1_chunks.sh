#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... tools/sweep12p/e1_chunks.sh gate 0 272
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ $1 == gate && $2 =~ ^[0-9]+$ && $3 =~ ^[0-9]+$ ]] && (( $2 < $3 && $3 <= 272 )) || exit 2
data=$HOME/pt-data/codex-sweep12p
remote=(ssh -o BatchMode=yes -- "${PT_POOL_HOST:?set pool alias}")
for ((first=$2;first<$3;first+=16)); do
    stop=$((first+16 < $3 ? first+16 : $3))
    date -Is
    echo "$1 $first..$stop"
    "${remote[@]}" bash -se -- "$1" "$first" "$stop" <<'REMOTE'
set -euo pipefail
umask 077
cd ~/pt-data/codex-sweep12p/e1
pool=$HOME/pt-pool/ptpool.sh
test ! -e ~/pt-locks/pool/HOLD
test "$(df -Pk ~ | awk 'END{print $4}')" -ge 4194304
/opt/rocm/bin/rocm-smi --showuse | grep 'GPU\[0\]'
"$pool" gpus | grep -qx 0
mkdir -p "$1"
[[ $2 == 0 && ! -e $1/audit.jsonl || $(wc -l <"$1/audit.jsonl") == $((2*$2)) ]]
"$pool" meta >"$1/before-$2.json"
timeout 275 "$pool" run 0 python3 -B e1_pool.py chunk "$2" "$3" "$1" >"$1/chunk-$2.log"
"$pool" meta >"$1/after-$2.json"
test "$(wc -l <"$1/audit.jsonl")" == $((2*$3))
echo "refusals so far: $(grep -c refusal "$1/audit.jsonl" || :)"
REMOTE
    rsync -az -e 'ssh -o BatchMode=yes' "$PT_POOL_HOST:pt-data/codex-sweep12p/e1/$1/" "$data/e1-$1/"
done
