#!/usr/bin/env python3
"""Wave-2 sampler: kernel-disjoint, stratified MI300X GridBased incumbents with frozen regime predictions (CPU only).

Usage: cd polymorphic-tensile; PYTHONPATH=tools python3 -B -m steer8.wave2_sample OUT_DIR [--seed 1218]
Reads the serialized device libraries (the GridBased matching table IS the Logic ExactLogic table, and each key's
solution is the incumbent): HHS from the wave-1 GridBased build (~/pt-data/codex-detaxis/device/GridBased), BBS/HSS/BSS
from tools/steer8/build_libs.sh (~/pt-data/claude-steer-8/device2). Writes OUT_DIR/sample.json (rows + predictions),
OUT_DIR/solutions-<lib>.json (index -> params, for the worker), and prints per-stratum counts.
Exclusions: every UID in the wave-1 ledger (valid or skipped), every UID of the detaxis D3/D5 panels and aliases.
"""
import argparse
import collections
import hashlib
import json
import random
import zlib
from pathlib import Path

from codex_review_library import read
from steer8.regime import predict, ceil_div
from steer8.wave1 import params, uid_number

ROOT = Path(__file__).resolve().parents[2]
LIBS = {'GridBased-HHS': Path.home() / 'pt-data/codex-detaxis/device/GridBased/Tensile/library/gfx942',
        'GridBased2': Path.home() / 'pt-data/claude-steer-8/device2/Tensile/library/gfx942'}
TYPES = {('Half', 'Half'): ('f16', 'f16', 'HHS'), ('Half', 'Float'): ('f16', 'f32', 'HSS'),
         ('BFloat16', 'BFloat16'): ('bf16', 'bf16', 'BBS'), ('BFloat16', 'Float'): ('bf16', 'f32', 'BSS')}
# Frozen visibility constants (fitted on wave 1, exposed; tools/steer8/wave1.py), per 16-bit output type.
C_VIS = {'f16': 1.41, 'bf16': 3.98, 'f32': 1.0}
QUOTA_HALF = {'both': 30, 'hold': 30, 'indeterminate': 45, 'break': 45}
QUOTA_F32 = {'both': 45, 'hold': 5, 'indeterminate': 10, 'break': 70}


def exposed_uids():
    uids = set()
    for line in open(ROOT / 'orchestration/ledger/libsample_mi300x_wave1.jsonl'):
        r = json.loads(line)
        if r.get('uid'):
            uids.add(uid_number(r['uid']))
    w1 = len(uids)
    for name in ('axis', 'column'):
        d = json.load(open(ROOT / f'graph/detaxis/{name}.json'))
        for row in d['rows']:
            uids.add(uid_number(row['uid']))
        kernels = d.get('kernels') or {}
        for k in (kernels.values() if isinstance(kernels, dict) else kernels):
            for a in (k.get('aliases', []) if isinstance(k, dict) else []):
                if isinstance(a, dict) and a.get('uid'):
                    uids.add(uid_number(a['uid']))
    return uids, w1


def size_class(M, N, K):
    mx = max(M, N)
    sc = 'small' if mx <= 512 else ('medium' if mx <= 4096 else 'large')
    kc = 'shortK' if K <= 512 else ('midK' if K <= 4096 else 'longK')
    return sc + '/' + kc


def universe():
    """Compact universe: per (lib, uid) the list of (M, N, K, index, dtype, out, tok, layout) exact keys (batch 1)."""
    keys, tables, n = collections.defaultdict(list), {}, 0
    for lib, d in LIBS.items():
        if not (d / 'TensileLiteLibrary_lazy_gfx942_Mapping.dat.zlib').exists():
            print('WARNING: library missing, skipped:', lib)
            continue
        prefixes = read(d / 'TensileLiteLibrary_lazy_gfx942_Mapping.dat.zlib')
        table_out = {}
        for prefix in prefixes.values():
            t = read(d / (prefix + '.dat.zlib'))
            sols = {e['index']: e for e in t['solutions']}
            pt = next(iter(sols.values()))['problemType']
            key = (pt['aType'], pt['dType'])
            if key not in TYPES:
                continue
            dtype, out, tok = TYPES[key]
            layout = ('T' if pt['transA'] else 'N') + ('T' if pt['transB'] else 'N')
            matcher, = t['library']['rows']
            assert matcher['predicate']['type'] == 'GridBasedMatching', matcher['predicate']
            for idx, e in sols.items():
                table_out[idx] = dict(params(e), dtype=dtype, out=out, tok=tok, layout=layout, lib=lib)
            for item in matcher['library']['table']:
                M, N, B, K = item['key']
                n += 1
                if B != 1:
                    continue
                keys[(lib, table_out[item['index']]['uid'])].append((M, N, K, item['index'], dtype, out, tok, layout))
        tables[lib] = table_out
    return keys, tables, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--seed', type=int, default=1218)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    excluded, n_w1 = exposed_uids()
    keys, tables, n_rows = universe()
    # static-grid, single-tile-strategy kernels only: the rule does not model Stream-K tile processing
    static = lambda lib, lst: tables[lib][lst[0][3]]['wa'] == 'StaticGrid' and tables[lib][lst[0][3]]['tps'] in (None, 'None')
    n_sk = sum(1 for k, v in keys.items() if k[1] not in excluded and not static(k[0], v))
    by_uid = {k: v for k, v in keys.items() if k[1] not in excluded and static(k[0], v)}
    rng = random.Random(a.seed)
    cells = collections.defaultdict(lambda: collections.defaultdict(list))   # cell -> class -> [(uid, row, pred)]
    for (lib, uid) in sorted(by_uid):
        lst = by_uid[(lib, uid)]
        if len(lst) > 400:
            lst = rng.sample(lst, 400)
        by_cls = collections.defaultdict(list)
        for (M, N, K, index, dtype, out_t, tok, layout) in lst:
            p = tables[lib][index]
            pr = predict(p, M, N, K, out_t, p['k_inst'], C_VIS[out_t])
            r = dict(lib=lib, dtype=dtype, out=out_t, tok=tok, layout=layout, M=M, N=N, K=K, index=index)
            by_cls[pr['cls']].append((r, pr))
        first = lst[0]
        cell = (first[4], 'f32' if first[5] == 'f32' else 'half', first[7])
        for cls in sorted(by_cls):
            items = by_cls[cls]
            r, pr = items[rng.randrange(len(items))]
            cells[cell][cls].append((uid, r, pr))
    sample, used, counts = [], set(), collections.Counter()
    avail = collections.Counter()
    for cell in sorted(cells):
        quota = QUOTA_F32 if cell[1] == 'f32' else QUOTA_HALF
        for cls in ('both', 'hold', 'indeterminate', 'break'):
            pool = cells[cell][cls]
            rng.shuffle(pool)
            avail[cell + (cls,)] = len(pool)
            by_sc = collections.defaultdict(list)
            for item in pool:
                by_sc[size_class(item[1]['M'], item[1]['N'], item[1]['K'])].append(item)
            take = []
            while len(take) < quota[cls] and any(by_sc.values()):
                for sc in sorted(by_sc):
                    while by_sc[sc] and by_sc[sc][-1][0] in used:
                        by_sc[sc].pop()
                    if by_sc[sc] and len(take) < quota[cls]:
                        item = by_sc[sc].pop()
                        used.add(item[0])
                        take.append(item)
            for uid, r, pr in take:
                p = tables[r['lib']][r['index']]
                sample.append(dict(lib=r['lib'], dtype=r['dtype'], out=r['out'], tok=r['tok'], layout=r['layout'],
                                   M=r['M'], N=r['N'], K=r['K'], size_class=size_class(r['M'], r['N'], r['K']),
                                   index=r['index'], uid=uid, kernel=p['kernel'],
                                   mt=f"{p['mt0']}x{p['mt1']}x{p['du']}", cell='/'.join(cell), cls=cls,
                                   prediction=dict(preserved=pr['preserved'], at_risk=pr['at_risk'],
                                                   exact=pr['exact'], p_break=round(pr['p_break'], 6),
                                                   starts=pr['starts'], su_eff=pr['su_eff'], gsu=pr['gsu'],
                                                   mapping=pr['mapping'], n_cmp=pr['n_cmp'],
                                                   expected=round(pr['expected'], 6), uso1=['rows', 'cols'])))
                counts['/'.join(cell) + ':' + cls] += 1
    for i, s in enumerate(sample):
        s['id'] = f'w2-{i:05d}'
    meta = dict(seed=a.seed, c_vis=C_VIS, quota_half=QUOTA_HALF, quota_f32=QUOTA_F32, n_universe_rows=n_rows,
                n_kernels_after_exclusion=len(by_uid), n_streamk_excluded=n_sk, n_excluded_uids=len(excluded), n_wave1_uids=n_w1,
                available=dict((('/'.join(k[:3]) + ':' + k[3]), v) for k, v in sorted(avail.items())))
    (out / 'sample.json').write_text(json.dumps(dict(meta=meta, sample=sample), indent=0, sort_keys=True))
    for lib, t in tables.items():
        (out / f'solutions-{lib}.json').write_text(json.dumps({str(k): v for k, v in sorted(t.items())}, sort_keys=True))
    print('universe rows', n_rows, 'kernels after exclusion', len(by_uid), 'excluded uids', len(excluded),
          'wave-1 uids', n_w1, 'sample', len(sample))
    for k in sorted(counts):
        print(' ', k, counts[k], 'of', avail[tuple(k.split(':')[0].split('/')) + (k.split(':')[1],)])


if __name__ == '__main__':
    main()
