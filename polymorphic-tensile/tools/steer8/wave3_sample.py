#!/usr/bin/env python3
"""Wave-3 sampler and freeze: a calibration test of the GSU-corrected visibility layer (CPU only).

Usage: cd polymorphic-tensile; PYTHONPATH=tools python3 -B -m steer8.wave3_sample OUT_DIR --split8 CANDIDATES_JSON [--seed 1219]
Population: the wave-2 universe (tools/steer8/wave2_sample.py:universe; same two libraries), 16-bit output only, kernels
whose sampled keys include an at-risk (starts >= 2) problem. Excluded: every wave-1 and detaxis UID, every wave-2 UID,
every pt-codex-split8 candidate UID, and Stream-K tile-strategy kernels.
Strata: output type (f16, bf16) x 7 bins of the PRIMARY model's P(break):
  [0, 0.05], (0.05, 0.2], (0.2, 0.4], (0.4, 0.6], (0.6, 0.8], (0.8, 0.95), [0.95, 1]
40 kernels per stratum, one row per UID, layouts taken round-robin inside a stratum. Every row carries the three frozen
visibility predictions (primary, theory exponent, wave-2 model).
Writes OUT_DIR/sample.json, OUT_DIR/shard0..7.json (round-robin) and prints counts.
"""
import argparse
import collections
import json
import random
from pathlib import Path

from steer8.regime3 import predict3
from steer8.wave1 import uid_number
from steer8.wave2_sample import exposed_uids, size_class, universe

ROOT = Path(__file__).resolve().parents[2]
BINS = ((0.0, 0.05), (0.05, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 0.95), (0.95, 1.0))
QUOTA = 40


def bin_of(p):
    if p <= 0.05:
        return 0
    if p >= 0.95:
        return 6
    for i, (lo, hi) in enumerate(BINS[1:6], start=1):
        if lo < p <= hi or (i == 5 and lo < p < hi):
            return i
    raise ValueError(p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--split8', required=True)
    ap.add_argument('--seed', type=int, default=1219)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    excluded, _ = exposed_uids()
    n_w1d = len(excluded)
    w2 = {r['uid'] for r in json.load(open(ROOT / 'orchestration/libsample/wave2/sample.json'))['sample']}
    s8 = {uid_number(r['uid']) for r in json.load(open(a.split8))}
    excluded |= w2 | s8
    keys, tables, n_rows = universe()
    static = lambda lib, lst: tables[lib][lst[0][3]]['wa'] == 'StaticGrid' and tables[lib][lst[0][3]]['tps'] in (None, 'None')
    rng = random.Random(a.seed)
    pools = collections.defaultdict(lambda: collections.defaultdict(list))  # (out, bin) -> layout -> [(uid, row)]
    n_kern = 0
    for (lib, uid) in sorted(keys):
        lst = keys[(lib, uid)]
        if uid in excluded or not static(lib, lst) or lst[0][5] == 'f32':
            continue
        n_kern += 1
        if len(lst) > 400:
            lst = rng.sample(lst, 400)
        by_bin = collections.defaultdict(list)
        for (M, N, K, index, dtype, out_t, tok, layout) in lst:
            p = tables[lib][index]
            pr = predict3(p, M, N, K, out_t, p['k_inst'])
            if not pr['at_risk']:
                continue
            by_bin[bin_of(pr['p_break'])].append((dict(lib=lib, dtype=dtype, out=out_t, tok=tok, layout=layout,
                                                       M=M, N=N, K=K, index=index), pr))
        for b, items in by_bin.items():
            r, pr = items[rng.randrange(len(items))]
            pools[(r['out'], b)][r['layout']].append((uid, r, pr))
    sample, used, avail = [], set(), {}
    for (o, b) in sorted(pools):
        lay = pools[(o, b)]
        for L in sorted(lay):
            rng.shuffle(lay[L])
        avail[f'{o}:{b}'] = sum(len(v) for v in lay.values())
        take = []
        while len(take) < QUOTA and any(lay.values()):
            for L in sorted(lay):
                while lay[L] and lay[L][-1][0] in used:
                    lay[L].pop()
                if lay[L] and len(take) < QUOTA:
                    item = lay[L].pop()
                    used.add(item[0])
                    take.append(item)
        for uid, r, pr in take:
            p = tables[r['lib']][r['index']]
            sample.append(dict(r, uid=uid, kernel=p['kernel'], size_class=size_class(r['M'], r['N'], r['K']),
                               mt=f"{p['mt0']}x{p['mt1']}x{p['du']}", k_inst=p['k_inst'],
                               cell=f"{r['dtype']}/half/{r['layout']}", cls=pr['cls'], bin=b,
                               prediction=dict(preserved=pr['preserved'], at_risk=pr['at_risk'], exact=pr['exact'],
                                               starts=pr['starts'], su_eff=pr['su_eff'], gsu=pr['gsu'],
                                               mapping=pr['mapping'], n_cmp=pr['n_cmp'],
                                               p_vis=round(pr['p_vis'], 8), expected=round(pr['expected'], 6),
                                               p_break=round(pr['p_break'], 6),
                                               p_break_theory=round(pr['p_break_theory'], 6),
                                               p_break_wave2=round(pr['p_break_wave2'], 6), uso1=['rows', 'cols'])))
    for i, s in enumerate(sample):
        s['id'] = f'w3-{i:05d}'
    meta = dict(seed=a.seed, quota=QUOTA, bins=BINS, n_universe_rows=n_rows, n_half_kernels_after_exclusion=n_kern,
                n_excluded_wave1_detaxis=n_w1d, n_excluded_wave2=len(w2), n_excluded_split8=len(s8),
                n_excluded_total=len(excluded), available=avail)
    (out / 'sample.json').write_text(json.dumps(dict(meta=meta, sample=sample), indent=0, sort_keys=True))
    for g in range(8):
        (out / f'shard{g}.json').write_text(json.dumps(sample[g::8], indent=0, sort_keys=True))
    c = collections.Counter((s['out'], s['bin']) for s in sample)
    print('half kernels after exclusion', n_kern, 'sample', len(sample), 'excluded', len(excluded))
    for k in sorted(c):
        print(' ', k, c[k], 'of', avail[f'{k[0]}:{k[1]}'])
    print(' layouts', collections.Counter(s['cell'] for s in sample))


if __name__ == '__main__':
    main()
