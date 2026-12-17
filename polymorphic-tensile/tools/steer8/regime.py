#!/usr/bin/env python3
"""Determinism-edge regime rule for USO-off (StaggerU on) incumbents on gfx942 (claude-steer-8).

Usage: from steer8.regime import structural, visibility, predict   (CPU only; no GPU, no I/O)
       python3 -B tools/steer8/regime.py --selftest

The rule has two layers, both derived from code, frozen before wave 2:

1. STRUCTURAL (deterministic). The K-loop start of a tile is
   StaggerUIter = ((SU_eff - 1) & driver) << shift, where driver is the remapped WorkGroup0 (mapping 0),
   WorkGroup1 (mapping 1), WorkGroup2 (mapping 2), wgSerial (mapping 3) or all-ones (mapping 4)
   (projects/hipblaslt/tensilelite/tensilelite/KernelWriterAssembly.py:declareStaggerParms, 8487-8562; the WG remap
   graWorkGroup runs first, KernelWriter.py:3192 before 3564). SU_eff is the device clamp of the packed StaggerU
   against the per-split loop count OrigLoopCounter (8499-8521, PGR>=3 zeroing at 8504-8507). GSU -1 is resolved
   with ContractionSolution::calculateAutoGSU (projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1815-1890).
   starts = number of distinct start values along the driver axis = min(SU_eff, tiles along that axis).
   starts == 1  -> both rows and cols are summed in one order: both axes preserved.
   starts >= 2  -> the non-driver axis is preserved; the driver axis is AT RISK (mapping 0: rows, 1: cols).
   Mapping 2 with batch 1 and mapping 4 give one start. Mapping 3 is enumerated (both axes at risk unless one start).

2. VISIBILITY (probabilistic; only for the at-risk axis). Two start groups sum the same K terms in rotated
   order. The fp32 accumulators differ by a few fp32 ulps; the difference survives the output conversion with
   probability ~ |delta| / ulp_out. Per compared output element
       p_vis = c_vis * 2**(p_out - 24) * sqrt(T / 12),   T = K / k_inst accumulator updates
   (p_out = 10 for f16 out, 7 for bf16 out, 23 -> p_vis ~ 1 for f32 out), and the at-risk check compares
   n_cmp = (starts - 1) * L_other independent elements (L_other = N for a row check, M for a column check).
   Expected visible differences E = n_cmp * p_vis; P(break) = 1 - exp(-E).
   Classes: 'both' (starts == 1), 'break' (P >= P_HI), 'hold' (P <= P_LO, at risk but expected to pass),
   'indeterminate' otherwise. c_vis is the only fitted constant (from wave 1, exposed data).
"""
import math

CUS_GFX942 = 304
AXES = ('rows', 'cols')
P_HI, P_LO = 0.95, 0.05
OUT_BITS = {'f16': 10, 'bf16': 7, 'f32': 23}


def ceil_div(a, b):
    return -(-int(a) // int(b))


def auto_gsu(p, M, N, K, batch=1, cus=CUS_GFX942):
    """ContractionSolution.cpp:1815-1890 calculateAutoGSU (non-grouped, packBatchDims 0, no transposeC01)."""
    g = p['gsu']
    if g != -1:
        return max(1, g)
    mt0, mt1, du = p['mt0'], p['mt1'], p['du']
    t0, t1 = ceil_div(M, mt0), ceil_div(N, mt1)
    nwg = t0 * t1 * batch
    if nwg == 0:
        return 1
    lim1 = max(1, cus // nwg)
    lim2 = max(1, int(math.floor(K / du / 3.0)))
    v = min(lim2, max(1, lim1))
    if v > 1:
        v = min(v, int(16777216 / math.ceil(M / mt0) / math.ceil(N / mt1) / batch))
    if v > 1:
        v = min(v, int(math.ceil(K / du)))
    if v > 1 and p.get('ga') == 3:
        usage = p.get('sync_per_wg', 8) * t0 * t1 * batch
        # MBSK non-grouped capacity GsuSynchronizerElements * SynchronizerGroupedSlots = 409600 * 16
        # (projects/hipblaslt/tensilelite/include/Tensile/ContractionSolution.hpp:106,113)
        v = v if usage <= 409600 * 16 else 1
    wgs = p.get('wg_threads', 256)
    v = min(v, (2**32 - 1) // wgs // max(1, t0 * t1 * batch))
    return max(v, 1)


def su_eff(su, shift, loops, pgr):
    """KernelWriterAssembly.py:8499-8521 device clamp; returns the clamped SU (0 or a power of 2)."""
    if not su:
        return 0
    cur = int(su) & 0xFF
    if pgr >= 3 and loops <= pgr - 1:
        cur = 0
    while cur >= 1 and loops < (cur << shift):
        cur >>= 1
    return cur


def structural(p, M, N, K, batch=1, cus=CUS_GFX942):
    """p: dict(su, shift, mapping, du, mt0, mt1, pgr, gsu, ga, wg_threads). Returns the deterministic layer."""
    gsu = auto_gsu(p, M, N, K, batch, cus)
    loops = (K // p['du']) if p['du'] else 0
    q, r = divmod(loops, gsu)
    split_loops = sorted({q + 1, q} if r else {q})
    effs = [su_eff(p['su'], p['shift'], L, p['pgr']) for L in split_loops]
    eff = max(effs) if effs else 0
    mask = eff - 1 if eff >= 2 else 0
    t0, t1 = ceil_div(M, p['mt0']), ceil_div(N, p['mt1'])
    mp = int(p['mapping'] or 0) if p['su'] else 0
    if mask == 0:
        starts, at_risk = 1, []
    elif mp == 0:
        starts, at_risk = min(t0, mask + 1), (['rows'] if min(t0, mask + 1) > 1 else [])
    elif mp == 1:
        starts, at_risk = min(t1, mask + 1), (['cols'] if min(t1, mask + 1) > 1 else [])
    elif mp == 2:
        starts, at_risk = min(batch, mask + 1), []          # batch 1 here: one start; batch>1 never mixes rows/cols
    elif mp == 3:
        # wgSerial = wg0 + t0*wg1 (+ t0*t1*wg2): rows at risk if wg0 varies the masked value within a fixed wg1,
        # cols at risk if wg1 varies it within a fixed wg0 (same enumeration as tools/graph_core.py:correctness)
        n0, n1 = min(t0, 2 * mask + 2), min(t1, 2 * mask + 2)
        row_risk = any(len({(a + t0 * b) & mask for a in range(n0)}) > 1 for b in range(n1))
        col_risk = any(len({(a + t0 * b) & mask for b in range(n1)}) > 1 for a in range(n0))
        at_risk = [ax for ax, f in zip(AXES, (row_risk, col_risk)) if f]
        starts = len({(a + t0 * b) & mask for a in range(n0) for b in range(n1)})
        if not at_risk:
            starts = 1
    else:                                                   # 4: all-ones input -> one start for every tile
        starts, at_risk = 1, []
    preserved = [ax for ax in AXES if ax not in at_risk]
    return dict(gsu=gsu, loops=loops, split_loops=split_loops, su_eff=eff, mask=mask, tiles0=t0, tiles1=t1,
                mapping=mp, starts=starts, at_risk=at_risk, preserved=preserved)


def visibility(st, M, N, K, out, k_inst, c_vis):
    """Expected visible differences on the at-risk axis and P(break). out: 'f16'|'bf16'|'f32'."""
    if not st['at_risk']:
        return dict(n_cmp=0, p_vis=0.0, expected=0.0, p_break=0.0)
    T = max(1.0, K / max(1, k_inst))
    p_vis = min(1.0, c_vis * 2.0 ** (OUT_BITS[out] - 24) * math.sqrt(T / 12.0))
    if out == 'f32':
        p_vis = min(1.0, max(p_vis, 0.5))                     # fp32 out: any accumulator difference is visible
    L = N if st['at_risk'] == ['rows'] else (M if st['at_risk'] == ['cols'] else max(M, N))
    n_cmp = (st['starts'] - 1) * L
    E = n_cmp * p_vis
    return dict(n_cmp=n_cmp, p_vis=p_vis, expected=E, p_break=1.0 - math.exp(-E))


def predict(p, M, N, K, out, k_inst, c_vis, batch=1, cus=CUS_GFX942):
    st = structural(p, M, N, K, batch, cus)
    vis = visibility(st, M, N, K, out, k_inst, c_vis)
    if not st['at_risk']:
        cls, exact = 'both', ['rows', 'cols']
    elif vis['p_break'] >= P_HI:
        cls, exact = 'break', st['preserved']
    elif vis['p_break'] <= P_LO:
        cls, exact = 'hold', ['rows', 'cols']
    else:
        cls, exact = 'indeterminate', None
    return dict(st, **vis, cls=cls, exact=exact)


def _selftest():
    base = dict(su=16, shift=0, mapping=1, du=64, mt0=128, mt1=128, pgr=2, gsu=1, ga=0, wg_threads=256)
    s = structural(base, 4096, 4096, 4096)
    assert s['su_eff'] == 16 and s['starts'] == 16 and s['at_risk'] == ['cols'] and s['preserved'] == ['rows'], s
    s = structural(dict(base, mt1=4096), 4096, 4096, 4096)      # one tile along N -> one start
    assert s['starts'] == 1 and s['preserved'] == ['rows', 'cols'], s
    s = structural(base, 4096, 4096, 256)                        # 4 loops -> SU_eff 4
    assert s['su_eff'] == 4 and s['starts'] == 4, s
    s = structural(base, 4096, 4096, 64)                         # 1 loop -> SU_eff 1 -> one start
    assert s['su_eff'] == 1 and s['starts'] == 1, s
    s = structural(dict(base, mapping=4), 4096, 4096, 4096)
    assert s['starts'] == 1 and s['preserved'] == ['rows', 'cols'], s
    s = structural(dict(base, mapping=0, shift=2), 4096, 4096, 512)  # 8 loops, 16<<2 > 8 -> 2<<2 =8 ok -> 2
    assert s['su_eff'] == 2 and s['at_risk'] == ['rows'], s
    s = structural(dict(base, pgr=3), 4096, 4096, 128)           # 2 loops <= PGR-1 -> 0
    assert s['su_eff'] == 0 and s['starts'] == 1, s
    g = auto_gsu(dict(base, gsu=-1), 256, 256, 8192)             # 4 tiles, 304//4=76, K/64/3=42 -> 42
    assert g == 42, g
    v = predict(base, 4096, 4096, 4096, 'f32', 8, 1.0)
    assert v['cls'] == 'break', v
    print('regime selftest ok')


if __name__ == '__main__':
    import sys
    if '--selftest' in sys.argv:
        _selftest()
    else:
        print(__doc__)
