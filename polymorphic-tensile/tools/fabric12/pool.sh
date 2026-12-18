#!/usr/bin/env bash
# Usage: PT_POOL_HOST=<primary> tools/fabric12/pool.sh stage|run 24|run 22
set -euo pipefail
cd "$(dirname "$0")/../.."
: "${PT_POOL_HOST:?set the primary MI300X pool privately}"
pin=$(git rev-parse HEAD)
[[ $(git ls-remote --heads origin pt/codex-fabric12 | cut -f1) == "$pin" ]]
(( $(df -B1 --output=avail / | tail -1) >= 50 * 1024**3 ))
remote="pt-data/codex-fabric12/probe-$pin"
local_dir="$HOME/$remote"
pool() { ssh -o BatchMode=yes -- "$PT_POOL_HOST" "$@"; }
check='test ! -e "$HOME/pt-locks/pool/HOLD" && test "$(df -B1 --output=avail "$HOME" | tail -1)" -ge 4294967296'
case "$*" in
    stage)
        HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES='' PYTHONPATH=tools python3 -B -m fabric12.control stage "$local_dir"
        tar -C "$local_dir" -czf - . | pool "$check && umask 077 && mkdir -p pt-data/codex-fabric12 && mkdir '$remote' && cd '$remote' && bash ~/pt-pool/ptpool.sh nogpu timeout 90 tar -xzf -" ;;
    'run 24'|'run 22')
        status=0
        pool "$check && cd '$remote/polymorphic-tensile' && test \"\$(git rev-parse HEAD)\" = '$pin' && PATH=/opt/rocm/bin:\$PATH PYTHONPATH=tools timeout -k 5 540 python3 -B -m fabric12.control run '$2'" || status=$?
        rsync -az -e 'ssh -o BatchMode=yes' "$PT_POOL_HOST:$remote/result/" "$local_dir/result/"
        rsync -az -e 'ssh -o BatchMode=yes' "$PT_POOL_HOST:$remote/polymorphic-tensile/orchestration/ledger/ledger.jsonl" "$local_dir/ledger.jsonl"
        exit "$status" ;;
    *) echo 'expected stage | run 24 | run 22' >&2; exit 2 ;;
esac
