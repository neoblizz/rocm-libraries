#!/usr/bin/env bash
# Usage: tools/steer11/local_lock_sampler.sh OUT.jsonl END_EPOCH [PERIOD_S]
# Read-only sampler for the local gfx1201 track: every PERIOD_S seconds (default 60) record whether the workstation
# GPU lock (orchestration/gpu-lock.sh -> flock on ~/pt-locks/gpu-local.lock) is held, and by how many processes.
# It never takes the lock (fuser only lists holders), never touches the device and never reads other files.
# The held fraction is a proxy for local GPU use: work run outside gpu-lock is invisible to it.
out=$1; end=$2; period=${3:-60}
lock="$HOME/pt-locks/gpu-local.lock"
while [ "$(date +%s)" -lt "$end" ]; do
  n=0
  if [ -e "$lock" ]; then
    n=$(fuser "$lock" 2>/dev/null | wc -w)
  fi
  printf '{"t": %s, "held": %s, "holders": %s}\n' "$(date +%s)" "$([ "$n" -gt 0 ] && echo true || echo false)" "$n" >> "$out"
  sleep "$period"
done
