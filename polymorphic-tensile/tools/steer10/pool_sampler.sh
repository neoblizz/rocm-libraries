#!/usr/bin/env bash
# Usage: PT_POOL_HOST=<ssh alias> tools/steer10/pool_sampler.sh OUT.jsonl END_EPOCH [PERIOD_S]
# Read-only sampler of the MI300X pool: per-GPU use (%) and KFD-busy GPUs, one JSON line per sample,
# so steering can report a time-weighted GPU idle fraction. Never writes on the pool. No host name is recorded.
set -uo pipefail
out=$1; end=$2; period=${3:-60}
: "${PT_POOL_HOST:?set PT_POOL_HOST}"
while (( $(date +%s) < end )); do
  t0=$(date +%s.%N)
  raw=$(timeout 45 ssh -o BatchMode=yes -o ConnectTimeout=10 -- "$PT_POOL_HOST" \
        'export PATH=$PATH:/opt/rocm/bin; rocm-smi --showuse 2>/dev/null; rocm-smi --showpidgpus 2>/dev/null' 2>/dev/null)
  t1=$(date +%s.%N)
  python3 - "$t0" "$t1" "$out" <<PY
import json, re, sys
raw = '''$raw'''
t0, t1, out = float(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
use = {int(g): int(u) for g, u in re.findall(r'GPU\[(\d+)\]\s*:\s*GPU use \(%\):\s*(\d+)', raw)}
busy = set()
for count, idx in re.findall(r'PID \d+ is using (\d+) DRM device\(s\):\s*([0-9 \t]+)', raw):
    busy.update(int(i) for i in idx.split())
rec = dict(t=round((t0 + t1) / 2, 1), ok=len(use) == 8, use=[use.get(g) for g in range(8)],
           kfd=sorted(busy), nokfd='No KFD PIDs currently running' in raw)
open(out, 'a').write(json.dumps(rec) + '\n')
PY
  sleep "$period"
done
