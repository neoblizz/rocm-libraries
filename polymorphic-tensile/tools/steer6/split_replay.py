#!/usr/bin/env python3
"""Steering replay of the splitcost held-out headline from the pinned, audited archive.

Usage (from polymorphic-tensile/): python3 tools/steer6/split_replay.py

The archive pin and the SHA-256 of every input are fixed below. Every document is verified
before parsing: the paired archive graph/splitcost/test.json, its raw transcript test-raw.json
(which must equal test.json:attempts_sha256), the frozen test-freeze.json, and the frozen graph
projection. Then the joins are validated explicitly (no asserts):
* every scored key has exactly one forecast and one graph row, with an equal UID and arch;
* scored, timing-refused and pre-freeze-refused keys partition the 151 graph rows;
* every case has 8 blocks x 2 arms x 2 positive finite slot means;
* every forecast has finite stock, ext, ext+cost and zero.

This is not a replay of the raw transcript into test.json; review-7 R13/R14 did that. The binding
of each timing record to its raw attempt rests on the pinned hashes. With every input hash pinned,
each in-memory mutation tested (field removal, UID swap, a dropped case, copied timing, a zeroed
attempts digest, seven blocks, a negative slot, a NaN forecast, an edited raw transcript) is refused. Recomputed
with this file's own code, from the C2/C4 definitions:
* per case: observed % = 100 (median of 8 block ratios mean(split)/mean(clamp) - 1);
  floor = max over arms of the median mirror gap (% of pair mean);
* error = |log((1 + pred/100) / (1 + obs/100))|, median within UID then across UIDs;
* a paired cluster bootstrap over sorted UIDs (NumPy default_rng(6106), 10,000 draws) with a 95%
  percentile interval;
* per stratum: signed medians, resolved signs (a hit needs pred*obs > 0, so zero forecasts miss),
  and a descriptive post hoc comparison of predicted and observed absolute time per arm at the
  frozen reference clocks.

The arm ratios carry an unknown common clock factor; only their quotient is clock-invariant.
"""
import collections
import hashlib
import json
import math
import statistics as st
import subprocess
import sys

import numpy as np

PIN = 'b4ea5453b86f4b03cc5839043786142e71a8e685'
EXPECTED = {
    'graph/splitcost/test.json': '548709bd6d0e6fcf3a250d1693b86fc15e7ced2e5b4fbd369142a2248aa137d6',
    'graph/splitcost/test-raw.json': '10a662215f2044d9091816aca154173d1cc18e445552a9615e2e8c6081fcb0e9',
    'graph/splitcost/test-freeze.json': '46235eeeb8f917a582b78918ec0b6572104c0cc25e252bb0cf2130dcb9c95248',
    'graph/edits/codex-splitcost-test-freeze.json': '8ad664ad3b74faf3a693060fb7ab6361e1390576af8d95a20bfe670a0ec213fc',
}
METHODS = ('stock', 'ext', 'ext+cost', 'zero')
SEED, DRAWS = 6106, 10000
CLOCK = {'gfx942': 2100.0, 'gfx1201': 2970.0}  # graph/origami/constants.json:profiles (reference)


class Invalid(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Invalid(message)


def read(path):
    return subprocess.check_output(['git', 'show', f'{PIN}:polymorphic-tensile/{path}'])


def load(path):
    raw = read(path)
    require(hashlib.sha256(raw).hexdigest() == EXPECTED[path], f'hash mismatch: {path}')
    return raw


def finite_positive(value):
    return isinstance(value, (int, float)) and math.isfinite(value) and value > 0


def paired(blocks):
    require(isinstance(blocks, list) and len(blocks) == 8, 'need 8 blocks')
    for block in blocks:
        require(isinstance(block, list) and len(block) == 2, 'need two arms per block')
        for pair in block:
            require(isinstance(pair, list) and len(pair) == 2 and all(map(finite_positive, pair)), 'bad slot pair')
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
    require(keys == keys_b, 'UID sets differ between methods')
    draws = np.random.default_rng(SEED).integers(len(keys), size=(DRAWS, len(keys)))
    diff = np.median(ea[draws], axis=1) - np.median(eb[draws], axis=1)
    low, high = np.percentile(diff, [2.5, 97.5])
    return len(keys), float(np.median(ea)), float(np.median(eb)), float(np.median(ea) - np.median(eb)), float(low), float(high)


def rows_from_archive():
    test = json.loads(load('graph/splitcost/test.json'))
    raw = load('graph/splitcost/test-raw.json')
    require(test.get('attempts_sha256') == hashlib.sha256(raw).hexdigest(), 'test.json does not bind the raw transcript')
    freeze = json.loads(load('graph/splitcost/test-freeze.json'))
    graph_rows = json.loads(load('graph/edits/codex-splitcost-test-freeze.json'))['rows']
    ids = [row['id'] for row in graph_rows]
    require(len(ids) == len(set(ids)) == 151, 'graph rows are not 151 unique cases')
    meta = {row['id']: row for row in graph_rows}
    passed, refused = test['passed'], test['refused']
    prior = set(freeze['refused'])
    require(not (set(passed) & set(refused)) and not (set(passed) & prior) and not (set(refused) & prior),
            'scored and refused sets overlap')
    require(set(passed) | set(refused) | prior == set(meta), 'scored and refused do not partition the graph rows')
    require(set(passed) | set(refused) == set(freeze['forecasts']), 'timed cases differ from the frozen priced set')
    rows = []
    for key in sorted(passed):
        forecast, info = freeze['forecasts'][key], meta[key]
        require(forecast['uid'] == info['uid'] and key.split('-')[0] == info['arch'], f'identity mismatch: {key}')
        require(all(isinstance(forecast['delta_pct'].get(m), (int, float)) and math.isfinite(forecast['delta_pct'][m])
                    for m in METHODS), f'incomplete forecast: {key}')
        obs, floor = paired(passed[key]['blocks'])
        blocks = passed[key]['blocks']
        before = st.median(st.mean(b[0]) for b in blocks)
        after = st.median(st.mean(b[1]) for b in blocks)
        clock = CLOCK[info['arch']]
        rows.append(dict(id=key, arch=info['arch'], uid=info['uid'], stratum=info['stratum'], exact=info['exact'],
                         obs=obs, floor=floor, pred={m: forecast['delta_pct'][m] for m in METHODS},
                         abs_before=forecast['before']['cycles']['ext'] / clock / before,
                         abs_after=forecast['after']['cycles']['ext+cost'] / clock / after))
    return rows, len(refused), len(prior)


def quantiles(values):
    low, mid, high = np.percentile(values, [10, 50, 90])
    return f'{mid:.3f} (p10-p90 {low:.3f}-{high:.3f})'


def main():
    rows, timing_refused, prior_refused = rows_from_archive()
    print(f'archive {PIN}: {len(rows)} scored, {timing_refused} timing refusals, {prior_refused} pre-freeze refusals; inputs verified')
    for arch, label in (('gfx942', 'PRIMARY gfx942 transfer'), ('gfx1201', 'gfx1201 transfer (descriptive)')):
        subset = [row for row in rows if row['arch'] == arch and not row['exact']]
        print(f'{label}: {len(subset)} cases')
        for a, b in (('ext+cost', 'zero'), ('ext+cost', 'ext'), ('ext', 'zero')):
            n, ma, mb, d, lo, hi = contrast(subset, a, b)
            print(f'  {a} - {b}: UIDs {n}  {ma:.4f} vs {mb:.4f}  diff {d:+.4f} [{lo:+.4f}, {hi:+.4f}]')
    print('stratum: n, observed median %, ext+cost median %, resolved (>1 floor), sign hits (pred*obs > 0)')
    print('  descriptive post hoc, reference clocks: pred/obs absolute time ext before | ext+cost after,')
    print('  median |relative error| of the after arm, and the clock-invariant quotient before/after')
    for arch in ('gfx942', 'gfx1201'):
        for stratum in ('long4', 'near2', 'bridge2'):
            subset = [row for row in rows if row['arch'] == arch and row['stratum'] == stratum]
            resolved = [row for row in subset if abs(row['obs']) > row['floor']]
            hits = sum(row['pred']['ext+cost'] * row['obs'] > 0 for row in resolved)
            after_err = st.median(abs(row['abs_after'] - 1) for row in subset)
            quotient = st.median(row['abs_before'] / row['abs_after'] for row in subset)
            print(f'  {arch} {stratum}: {len(subset)}, {st.median(r["obs"] for r in subset):+.2f}, '
                  f'{st.median(r["pred"]["ext+cost"] for r in subset):+.2f}, {len(resolved)}, {hits}; '
                  f'before {quantiles([r["abs_before"] for r in subset])} | after {quantiles([r["abs_after"] for r in subset])}; '
                  f'after |rel err| {100 * after_err:.2f}%; before/after {quotient:.3f}')


if __name__ == '__main__':
    try:
        main()
    except Invalid as problem:
        sys.exit(f'REFUSED: {problem}')
