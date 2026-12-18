#!/usr/bin/env bash
# Usage: PT_POOL_HOST=<primary> tools/ga2r12/pool.sh stage|run
set -euo pipefail
cd "$(dirname "$0")/../.."
: "${PT_POOL_HOST:?set the primary pool privately}"
pin=$(git rev-parse HEAD)
[[ $(git ls-remote --heads origin pt/codex-ga2r12 | cut -f1) == "$pin" ]]
remote="pt-data/codex-ga2r12/probe-$pin"
local_dir="$HOME/$remote"
pool() { ssh -o BatchMode=yes -- "$PT_POOL_HOST" "$@"; }
check='test ! -e "$HOME/pt-locks/pool/HOLD" && test "$(df -B1 --output=avail "$HOME" | tail -1)" -ge 4362076160'
case "$*" in
    stage)
        tools/cover11/cpu.sh python3 -B -m ga2r12.control stage "$local_dir"
        tar -C "$local_dir" -czf - . | pool "$check && umask 077 && mkdir -p pt-data/codex-ga2r12 && mkdir '$remote' && cd '$remote' && bash ~/pt-pool/ptpool.sh nogpu timeout 60 tar -xzf -" ;;
    run)
        status=0
        pool "$check && cd '$remote/polymorphic-tensile' && test \"\$(git rev-parse HEAD)\" = '$pin' && PATH=/opt/rocm/bin:\$PATH PYTHONPATH=tools timeout -k 5 265 python3 -B -m ga2r12.control run" || status=$?
        rsync -az -e 'ssh -o BatchMode=yes' "$PT_POOL_HOST:$remote/polymorphic-tensile/orchestration/ledger/ledger.jsonl" "$local_dir/ledger.jsonl"
        rsync -az -e 'ssh -o BatchMode=yes' "$PT_POOL_HOST:$remote/result/" "$local_dir/result/"
        exit "$status" ;;
    *) echo 'expected stage or run' >&2; exit 2 ;;
esac
