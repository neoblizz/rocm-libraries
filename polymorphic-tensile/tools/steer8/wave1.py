#!/usr/bin/env python3
"""Join the wave-1 ledger to the serialized incumbent solutions and apply the regime rule (CPU only).

Usage: cd polymorphic-tensile; PYTHONPATH=tools python3 -B -m steer8.wave1 [--libroot DIR] [--out JSON] [--cvis X]
  --libroot  wave-1 device libraries (default ~/pt-data/codex-detaxis/device; byte-identical to the pool copy
             ~/pt-data/codex-detaxis/work/axis/inputs, 30/30 files, checked 2026-12-17 10:16 PST)
Prints per-stratum tables; --out writes per-row joins (kept out of git if large).
"""
import argparse
import collections
import json
import math
import re
from pathlib import Path

from codex_review_library import read
from steer8.regime import structural, visibility, predict

LEDGER = Path(__file__).resolve().parents[2] / 'orchestration/ledger/libsample_mi300x_wave1.jsonl'


def library(root):
    """(kind, global solution index) -> params, from the TensileLiteLibrary .dat.zlib tables."""
    out = {}
    for kind in ('Equality', 'GridBased'):
        d = Path(root) / kind / 'Tensile/library/gfx942'
        prefixes = read(d / 'TensileLiteLibrary_lazy_gfx942_Mapping.dat.zlib')
        for prefix in prefixes.values():
            table = read(d / (prefix + '.dat.zlib'))
            for e in table['solutions']:
                out[(kind, e['index'])] = params(e)
    return out


def params(e):
    s = e['sizeMapping']
    return dict(name=e['name'] if isinstance(e.get('name'), str) else '', kernel=e.get('kernelName', ''),
                uid=e['solutionUid'], su=s['staggerU'], shift=s['staggerStrideShift'], mapping=s['staggerUMapping'],
                du=s['depthU'], mt0=s['macroTile'][0], mt1=s['macroTile'][1], pgr=s['PrefetchGlobalRead'],
                gsu=s['globalSplitU'], ga=s['globalAccumulation'], wgm=s['workGroupMapping'],
                wgmxcc=s['workGroupMappingXCC'], k_inst=s['matrixInstruction'][2] if s.get('matrixInstruction') else 1,
                wg_threads=s['workGroup'][0] * s['workGroup'][1] * s['workGroup'][2],
                sync_per_wg=s.get('synchronizerSizePerWG', 8), tps=s.get('tileProcessingStrategy'),
                wa=s.get('workAssignment'))


def uid_number(uid):
    v = 0
    for ch in uid[2:]:
        v = v * 62 + '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'.index(ch)
    return v


def observed_set(r):
    return [ax for ax in ('rows', 'cols') if r['observed']['su_on_' + ax] == 'pass']


def join(root):
    lib = library(root)
    rows = [json.loads(line) for line in open(LEDGER)]
    out = []
    for r in rows:
        if r['status'] != 'ok':
            continue
        p = lib.get((r['library'], r['solution_index']))
        assert p is not None, ('missing solution', r['id'])
        name_ok = (p['kernel'] or '').startswith(r['kernel'][:60]) or (p['name'] or '').startswith(r['kernel'][:60])
        uid_ok = uid_number(r['uid']) == p['uid']
        st = structural(p, r['M'], r['N'], r['K'])
        out.append(dict(r=r, p=p, st=st, name_ok=name_ok, uid_ok=uid_ok, obs=observed_set(r)))
    return out


def stratum(j):
    r = j['r']
    return f"{r['dtype']}/{r['layout']}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--libroot', default=str(Path.home() / 'pt-data/codex-detaxis/device'))
    ap.add_argument('--out')
    ap.add_argument('--cvis', type=float, default=None)
    a = ap.parse_args()
    J = join(a.libroot)
    print('joined', len(J), 'name_ok', sum(j['name_ok'] for j in J), 'uid_ok', sum(j['uid_ok'] for j in J))
    # structural layer: predicted preserved (deterministic) and exact under "multi-start => driver breaks"
    c = collections.Counter()
    for j in J:
        pres_ok = all(ax in j['obs'] for ax in j['st']['preserved'])
        exact_struct = j['obs'] == j['st']['preserved']
        c[('starts1' if j['st']['starts'] == 1 else 'multi', pres_ok, exact_struct)] += 1
    for k, v in sorted(c.items(), key=str):
        print('  ', k, v)
    if a.out:
        json.dump([dict(id=j['r']['id'], st=j['st'], p={k: v for k, v in j['p'].items() if k not in ('name',)},
                        obs=j['obs'], r={k: j['r'][k] for k in ('file', 'layout', 'dtype', 'size_class', 'M', 'N', 'K',
                                                               'library', 'solution_index', 'uid')})
                   for j in J], open(a.out, 'w'))


if __name__ == '__main__':
    main()
