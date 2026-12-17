#!/usr/bin/env python3
"""Steering replay of the splitcost held-out headline from the pinned raw archive and freeze.

Usage (from polymorphic-tensile/): python3 tools/steer6/split_replay.py [ARCHIVE_PIN]

Reads graph/splitcost/test.json (paired blocks), graph/splitcost/test-freeze.json (frozen
forecasts) and graph/edits/codex-splitcost-test-freeze.json (strata, UIDs) at ARCHIVE_PIN via
git, and recomputes with its own code, from the C2/C4 definitions:
* per case: observed % = 100 (median of 8 block ratios mean(split)/mean(clamp) - 1), floor = max
  over arms of the median mirror gap (% of pair mean);
* error = |log((1 + pred/100) / (1 + obs/100))|; median within UID, then across UIDs;
* paired cluster bootstrap over sorted UIDs (NumPy default_rng(6106), 10,000 draws), 95%
  percentile interval;
* per-stratum signed medians, resolved signs, and a descriptive post hoc ratio of predicted to
  observed absolute time per arm at the frozen reference clocks.
"""
import collections
import json
import math
import statistics as st
import subprocess
import sys

import numpy as np

SEED, DRAWS = 6106, 10000
CLOCK = {'gfx942': 2100.0, 'gfx1201': 2970.0}  # graph/origami/constants.json:profiles (reference)


def show(pin, path):
    return json.loads(subprocess.check_output(['git', 'show', f'{pin}:polymorphic-tensile/{path}']))


def paired(blocks):
    assert len(blocks) == 8 and all(len(b) == 2 and all(len(p) == 2 for p in b) for b in blocks)
    ratios = [st.mean(split) / st.mean(clamp) for clamp, split in blocks]
    mirror = [100 * st.median(abs(b[arm][0] - b[arm][1]) / st.mean(b[arm]) for b in blocks) for arm in (0, 1)]
    return 100 * (st.median(ratios) - 1), max(mirror)


def error(pred, obs):
    return abs(math.log((1 + pred / 100) / (1 + obs / 100)))


def per_uid(rows, method):
    groups = collections.defaultdict(list)
    for row in rows:
        groups[row['uid']].append(error(row['pred'][method], row['obs']))
    keys = sorted(groups)
    return keys, np.array([st.median(groups[key]) for key in keys])


def contrast(rows, a, b):
    keys, ea = per_uid(rows, a)
    keys_b, eb = per_uid(rows, b)
    assert keys == keys_b
    draws = np.random.default_rng(SEED).integers(len(keys), size=(DRAWS, len(keys)))
    diff = np.median(ea[draws], axis=1) - np.median(eb[draws], axis=1)
    low, high = np.percentile(diff, [2.5, 97.5])
    return len(keys), float(np.median(ea)), float(np.median(eb)), float(np.median(ea) - np.median(eb)), float(low), float(high)


def main(pin):
    test = show(pin, 'graph/splitcost/test.json')
    freeze = show(pin, 'graph/splitcost/test-freeze.json')
    meta = {row['id']: row for row in show(pin, 'graph/edits/codex-splitcost-test-freeze.json')['rows']}
    rows = []
    for key, record in sorted(test['passed'].items()):
        forecast, info = freeze['forecasts'][key], meta[key]
        obs, floor = paired(record['blocks'])
        before = st.median(st.mean(b[0]) for b in record['blocks'])
        after = st.median(st.mean(b[1]) for b in record['blocks'])
        clock = CLOCK[info['arch']]
        rows.append(dict(id=key, arch=info['arch'], uid=info['uid'], stratum=info['stratum'], exact=info['exact'],
                         obs=obs, floor=floor, pred=dict(forecast['delta_pct']),
                         abs_before=forecast['before']['cycles']['ext'] / clock / before,
                         abs_after=forecast['after']['cycles']['ext+cost'] / clock / after))
    print(f'archive {pin}: {len(rows)} scored cases, {len(test["refused"])} timing refusals')
    for arch, label in (('gfx942', 'PRIMARY gfx942 transfer'), ('gfx1201', 'gfx1201 transfer (descriptive)')):
        subset = [row for row in rows if row['arch'] == arch and not row['exact']]
        print(f'{label}: {len(subset)} cases')
        for a, b in (('ext+cost', 'zero'), ('ext+cost', 'ext'), ('ext', 'zero')):
            n, ma, mb, d, lo, hi = contrast(subset, a, b)
            print(f'  {a} - {b}: UIDs {n}  {ma:.4f} vs {mb:.4f}  diff {d:+.4f} [{lo:+.4f}, {hi:+.4f}]')
    print('stratum: n, observed median %, ext+cost median %, resolved(>1 floor), signs right, '
          'pred/obs absolute time ext before | ext+cost after (descriptive, post hoc)')
    for arch in ('gfx942', 'gfx1201'):
        for stratum in ('long4', 'near2', 'bridge2'):
            subset = [row for row in rows if row['arch'] == arch and row['stratum'] == stratum]
            resolved = [row for row in subset if abs(row['obs']) > row['floor']]
            right = sum((row['pred']['ext+cost'] > 0) == (row['obs'] > 0) for row in resolved)
            print(f'  {arch} {stratum}: {len(subset)}, {st.median(r["obs"] for r in subset):+.2f}, '
                  f'{st.median(r["pred"]["ext+cost"] for r in subset):+.2f}, {len(resolved)}, {right}, '
                  f'{st.median(r["abs_before"] for r in subset):.3f} | {st.median(r["abs_after"] for r in subset):.3f}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'b4ea5453b86f4b03cc5839043786142e71a8e685')
