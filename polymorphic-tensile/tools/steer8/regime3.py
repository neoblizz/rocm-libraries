#!/usr/bin/env python3
"""Wave-3 visibility layer: one constant for both 16-bit outputs, rotation counted per GSU split (CPU only).

The structural layer is unchanged (tools/steer8/regime.py:structural, frozen for wave 2). Only the visibility layer
changes, after wave 2 showed both tails miscalibrated in opposite directions for f16 and bf16 (notes S2.4):

  p_vis = min(1, c * 2^(p_out - 24) * (T_split / 12)^alpha),  T_split = K / (k_inst * GSU)
  E = (starts - 1) * L_other * p_vis,  P(break) = 1 - exp(-E)

Why per split: StaggerU rotates the K loop inside each GSU split; the split partials are then reduced in a fixed order.
The relative rounding difference of one output element therefore scales with the per-split step count, not with K.
Fitted on waves 1 + 2 together (1,278 at-risk 16-bit rows, all exposed; notes S3), with the decision rule fixed before
the fit: alpha by 5-fold out-of-fold log loss by UID over {0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.5}, then c by maximum
likelihood. Per-type constants were tested and add nothing once GSU is counted (OOF 0.3747 vs 0.3714 at alpha 0.5).
f32 output keeps the wave-2 floor (p_vis >= 0.5); wave 3 does not test it.
"""
import math

from steer8.regime import CUS_GFX942, OUT_BITS, P_HI, P_LO, structural, visibility

PRIMARY = dict(c=4.963, alpha=0.3)      # OOF-selected exponent
THEORY = dict(c=2.904, alpha=0.5)       # random-walk exponent, same GSU correction (secondary comparator)
WAVE2 = {'f16': 1.41, 'bf16': 3.98, 'f32': 1.0}   # the frozen wave-2 model (regime.visibility), comparator


def p_vis(out, K, k_inst, gsu, c, alpha):
    T = max(1.0, K / max(1, k_inst) / max(1, gsu))
    pv = min(1.0, c * 2.0 ** (OUT_BITS[out] - 24) * (T / 12.0) ** alpha)
    return min(1.0, max(pv, 0.5)) if out == 'f32' else pv


def visibility3(st, M, N, K, out, k_inst, model):
    if not st['at_risk']:
        return dict(n_cmp=0, p_vis=0.0, expected=0.0, p_break=0.0)
    pv = p_vis(out, K, k_inst, st['gsu'], **model)
    L = N if st['at_risk'] == ['rows'] else (M if st['at_risk'] == ['cols'] else max(M, N))
    n_cmp = (st['starts'] - 1) * L
    E = n_cmp * pv
    return dict(n_cmp=n_cmp, p_vis=pv, expected=E, p_break=1.0 - math.exp(-E))


def classify(st, p):
    if not st['at_risk']:
        return 'both', ['rows', 'cols']
    if p >= P_HI:
        return 'break', st['preserved']
    if p <= P_LO:
        return 'hold', ['rows', 'cols']
    return 'indeterminate', None


def predict3(p, M, N, K, out, k_inst, batch=1, cus=CUS_GFX942):
    """Structural layer + the three visibility models (primary, theory, wave-2 frozen)."""
    st = structural(p, M, N, K, batch, cus)
    prim = visibility3(st, M, N, K, out, k_inst, PRIMARY)
    theo = visibility3(st, M, N, K, out, k_inst, THEORY)
    w2 = visibility(st, M, N, K, out, k_inst, WAVE2[out])
    cls, exact = classify(st, prim['p_break'])
    return dict(st, n_cmp=prim['n_cmp'], p_vis=prim['p_vis'], expected=prim['expected'], p_break=prim['p_break'],
                p_break_theory=theo['p_break'], p_break_wave2=w2['p_break'], cls=cls, exact=exact)


def _selftest():
    base = dict(su=16, shift=0, mapping=1, du=64, mt0=128, mt1=128, pgr=2, gsu=1, ga=0, wg_threads=256)
    a = predict3(base, 4096, 4096, 4096, 'f16', 16)
    b = predict3(dict(base, gsu=4), 4096, 4096, 4096, 'f16', 16)
    assert a['at_risk'] == ['cols'] and a['p_break'] > 0.99
    assert b['p_vis'] < a['p_vis']                        # rotation counted per split
    assert predict3(dict(base, su=0), 4096, 4096, 4096, 'bf16', 16)['cls'] == 'both'
    print('regime3 selftest ok')


if __name__ == '__main__':
    _selftest()
