#!/usr/bin/env python3
"""Usage: python3 -B tools/steer10/pool_idle.py POOL_USE.jsonl [START_EPOCH [END_EPOCH]]

Time-weighted pool idle fraction from tools/steer10/pool_sampler.sh samples. Each sample stands for the interval to the
next sample (capped at 3x the median period). A GPU counts as busy in a sample if its use is above 0% or a KFD process
owns it. Prints the per-GPU busy fraction, the pool idle fraction (GPU-time) and the fraction of time with all 8 busy.
"""
import json
import sys


def main():
    path = sys.argv[1]
    lo = float(sys.argv[2]) if len(sys.argv) > 2 else 0
    hi = float(sys.argv[3]) if len(sys.argv) > 3 else 1e20
    recs = [json.loads(line) for line in open(path) if line.strip()]
    recs = [r for r in recs if r.get('ok') and lo <= r['t'] <= hi]
    if len(recs) < 2:
        sys.exit('need at least two valid samples')
    gaps = sorted(b['t'] - a['t'] for a, b in zip(recs, recs[1:]))
    cap = 3 * gaps[len(gaps) // 2]
    busy = [0.0] * 8
    allbusy = total = 0.0
    for a, b in zip(recs, recs[1:]):
        w = min(cap, b['t'] - a['t'])
        flags = [((a['use'][g] or 0) > 0) or (g in a['kfd']) for g in range(8)]
        for g in range(8):
            busy[g] += w * flags[g]
        allbusy += w * all(flags)
        total += w
    print(json.dumps(dict(samples=len(recs), window_s=round(total, 1),
                          busy_fraction=[round(x / total, 3) for x in busy],
                          pool_idle_fraction=round(1 - sum(busy) / (8 * total), 3),
                          all_eight_busy_fraction=round(allbusy / total, 3))))


if __name__ == '__main__':
    main()
