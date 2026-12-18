#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... bash tools/ga3_10/transfer.sh pilot|validate|events|profile RUN_ID GPUS
set -euo pipefail
: "${PT_POOL_HOST:?set the primary pool alias}"
[[ $1 =~ ^(pilot|validate|events|profile)$ && $2 =~ ^[A-Za-z0-9_-]+$ && $3 =~ ^[0-5](,[0-5])*$ ]]
data="$HOME/pt-data/codex-ga3-10"
target="pt-data/codex-ga3-10/$2"
export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1
python3 -B -m ga3_10.capture stage "$data/$2"
ssh -o BatchMode=yes -- "$PT_POOL_HOST" "mkdir '$target'"
rsync -az -e 'ssh -o BatchMode=yes' "$data/$2/" "$PT_POOL_HOST:$target/"
result=0
ssh -o BatchMode=yes -- "$PT_POOL_HOST" "cd '$target/polymorphic-tensile' && PYTHONPATH=tools python3 -B -m ga3_10.capture '$1' '$3'" || result=$?
rsync -az -e 'ssh -o BatchMode=yes' "$PT_POOL_HOST:$target/result/" "$data/$2/result/" || result=1
rsync -az -e 'ssh -o BatchMode=yes' "$PT_POOL_HOST:$target/polymorphic-tensile/orchestration/ledger/ledger.jsonl" "$data/$2/" || result=1
exit "$result"
