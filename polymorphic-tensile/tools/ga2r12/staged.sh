#!/usr/bin/env bash
# Usage: tools/ga2r12/staged.sh check | PT_POOL_HOST=<primary> tools/ga2r12/staged.sh run
set -euo pipefail
cd "$(dirname "$0")/../.."
pin=47dd051f3e7f4bf2c99a8a426f7fad2da9bff2f7
seal=graph/edits/codex-ga2r12-probe.json
tip=$(git ls-remote --heads origin pt/codex-ga2r12 | cut -f1)
[[ $(git rev-parse HEAD) == "$tip" && $(git log -1 --format=%H -- "$seal") == "$pin" ]]
git merge-base --is-ancestor "$pin" "$tip"
orchestration/bin/ptq check-frozen "$seal"
tools/cover11/cpu.sh python3 -B -m ga2r12.probe
[[ $* != check ]] || exit 0
[[ $* == run && ${PT_POOL_HOST:-} =~ ^[a-zA-Z0-9.-]+$ ]] || exit 2
remote="pt-data/codex-ga2r12/probe-$pin"
local_dir="$HOME/$remote"
[[ -d $local_dir && ! -e $local_dir/ledger.jsonl && ! -e $local_dir/result ]]
check='test ! -e "$HOME/pt-locks/pool/HOLD" && test "$(df -B1 --output=avail "$HOME" | tail -1)" -ge 4362076160'
status=0
ssh -o BatchMode=yes -- "$PT_POOL_HOST" "$check && cd '$remote/polymorphic-tensile' && test \"\$(git rev-parse HEAD)\" = '$pin' && PATH=/opt/rocm/bin:\$PATH PYTHONPATH=tools timeout -k 5 265 python3 -B -m ga2r12.control run" || status=$?
rsync -az -e 'ssh -o BatchMode=yes' "$PT_POOL_HOST:$remote/polymorphic-tensile/orchestration/ledger/ledger.jsonl" "$local_dir/ledger.jsonl"
rsync -az -e 'ssh -o BatchMode=yes' "$PT_POOL_HOST:$remote/result/" "$local_dir/result/"
exit "$status"
