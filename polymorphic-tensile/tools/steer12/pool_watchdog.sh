#!/usr/bin/env bash
# Usage: tools/steer12/pool_watchdog.sh POOL_USE.jsonl WATCH_LOG END_EPOCH
# Steering's idle watchdog (owner directive 2026-12-18 07:05 PST): appends "ALERT: POOL_IDLE" to WATCH_LOG when every
# pool sample of the last 10 minutes is idle (no KFD process, or mean GPU use < 20%), and "ALERT: SLURM_IDLE" when no
# coverage-sweep job is running on the allowed MI300X Slurm clusters for 10 minutes after the first one was seen.
# Pool data come from the read-only sampler (tools/steer10/pool_sampler.sh); nothing is written on any machine.
# Slurm hosts are read at run time from PT_SLURM_HOSTS (space-separated ssh aliases from the untracked
# ~/pt-local/compute.md); job names are matched with PT_SLURM_JOBS (regex, default ^pt-s12). Alerts repeat at most every
# 10 minutes while a condition lasts. Read-only squeue every 5 minutes.
set -uo pipefail
use=$1; log=$2; end=$3
win=600; last_pool=0; last_slurm=0; seen_job=0; zero_since=0; next_q=0
while (( $(date +%s) < end )); do
  now=$(date +%s)
  msg=$(python3 - "$use" "$now" "$win" <<'PY'
import json, sys, time
path, now, win = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
recs = []
for line in open(path):
    try:
        r = json.loads(line)
    except ValueError:
        continue
    if r.get('ok') and r['t'] >= now - win - 90:
        recs.append(r)
recs = [r for r in recs if r['t'] >= now - win - 90]
if len(recs) < 8 or recs[-1]['t'] - recs[0]['t'] < win - 60 or now - recs[-1]['t'] > 180:
    sys.exit(0)
def idle(r):
    u = [x or 0 for x in r['use']]
    return (not r['kfd']) or sum(u) / 8.0 < 20.0
if all(idle(r) for r in recs):
    f = lambda t: time.strftime('%H:%M:%S', time.localtime(t))
    mean = sum(sum(x or 0 for x in r['use']) / 8.0 for r in recs) / len(recs)
    kfd = sum(1 for r in recs if r['kfd'])
    print(f"ALERT: POOL_IDLE {f(recs[0]['t'])}-{f(recs[-1]['t'])}: {len(recs)} samples all idle "
          f"(mean GPU use {mean:.1f}%, samples with any KFD process {kfd})")
PY
)
  if [ -n "$msg" ] && (( now - last_pool >= win )); then echo "$(date +%H:%M:%S) $msg" >> "$log"; last_pool=$now; fi
  if [ -n "${PT_SLURM_HOSTS:-}" ] && (( now >= next_q )); then
    next_q=$(( now + 300 )); running=0; okq=0
    for h in $PT_SLURM_HOSTS; do
      out=$(timeout 40 ssh -o BatchMode=yes -o ConnectTimeout=10 -- "$h" 'squeue -h -t R -u "$(whoami)" -o "%j"' 2>/dev/null) && okq=1
      n=$(printf '%s\n' "$out" | grep -cE "${PT_SLURM_JOBS:-^pt-s12}")
      running=$(( running + n ))
    done
    if (( okq )); then
      if (( running > 0 )); then seen_job=1; zero_since=0
      elif (( seen_job )); then
        (( zero_since == 0 )) && zero_since=$now
        if (( now - zero_since >= win && now - last_slurm >= win )); then
          echo "$(date +%H:%M:%S) ALERT: SLURM_IDLE no running coverage-sweep job on the MI300X Slurm clusters since $(date -d @$zero_since +%H:%M:%S)" >> "$log"
          last_slurm=$now
        fi
      fi
    fi
  fi
  sleep 60
done
