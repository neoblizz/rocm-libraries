#!/usr/bin/env bash
# Usage: PT_POOL_HOST=... bash tools/add11/transfer.sh pilot|part01..part10 NEW_RUN GPUS
set -euo pipefail
: "${PT_POOL_HOST:?set the primary pool privately}"
[[ $1 =~ ^(pilot|part0[1-9]|part10)$ && $2 =~ ^[a-zA-Z0-9_-]+$ && $3 =~ ^[0-7](,[0-7])*$ ]]
data="$HOME/pt-data/codex-add11/$2"
remote="pt-data/codex-add11/$2"
export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1
ssh -o BatchMode=yes -- "$PT_POOL_HOST" 'test ! -e ~/pt-locks/pool/HOLD'
python3 -B -m add11.capture stage "$data"
ssh -o BatchMode=yes -- "$PT_POOL_HOST" "mkdir '$remote'"
rsync -az -e 'ssh -o BatchMode=yes' "$data/" "$PT_POOL_HOST:$remote/"
result=0
ssh -o BatchMode=yes -- "$PT_POOL_HOST" "test ! -e ~/pt-locks/pool/HOLD && cd '$remote/polymorphic-tensile' && PATH=/opt/rocm/bin:\$PATH PYTHONPATH=tools python3 -B -m add11.capture '$1' '$3'" || result=$?
rsync -az -e 'ssh -o BatchMode=yes' "$PT_POOL_HOST:$remote/result/" "$data/result/" || result=1
rsync -az -e 'ssh -o BatchMode=yes' "$PT_POOL_HOST:$remote/polymorphic-tensile/orchestration/ledger/ledger.jsonl" "$data/result/" || result=1
exit "$result"
