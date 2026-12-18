"""Usage: tools/cover11/cpu.sh python3 -B -m sign12.seal [--write]; ptq freeze the resulting graph edit."""

import argparse
from collections import Counter

from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from model12 import replay
from sign12 import identity, join, pricing, proof, rates, score


SOURCES = ('tools/sign12/cpu.sh', 'tools/sign12/pricing.py', 'tools/sign12/join.py', 'tools/sign12/rates.py',
           'tools/sign12/score.py', 'tools/model12/pricing.py', 'tools/model12/work.py', 'tools/model12/ga4.py',
           'tools/busyrate9/reduction.cpp', 'tools/busyrate9/reduction.py', 'tools/cover11/wire.py',
           'tools/cover11/price.py', 'tools/eval12/score.py', 'tools/eval10/score.py', 'graph/pricing/mi300x.json')


def record():
    proof_raw = proof.OUTPUT.read_bytes()
    exclusion = parse(proof_raw)
    predicate_raw = verified(identity.OUT / 'd27.json', pricing.BASE)
    predicate = parse(predicate_raw)
    require(predicate['n'] == exclusion['n'] == 1000 and predicate['flags'] == {'11111': 2000}
            and predicate['ordered_ids'] == exclusion['ordered_ids'] == identity.ORDER
            and predicate['reserve'] == exclusion['reserve'] and len(predicate['files']) == 36, 'SG2 identity drift')
    for check in ('design_check', 'full_check'):
        summary = exclusion[check]
        require(summary['components'] == 1000 and not any(summary['hits'].values()) and not summary['text_cross_hits'],
                'SG2 overlap')
    pricing.Premium()
    calibration = parse(verified(rates.RATES, pricing.BASE))
    require(sha(verified(rates.LEDGER, pricing.BASE)) == calibration['evidence']['ledger_sha256'], 'ledger drift')
    sources = {name: sha((ROOT / name).read_bytes()) for name in SOURCES}
    for name in ('tools/model12/pricing.py', 'graph/pricing/mi300x.json'):
        require(sources[name] == sha(verified(name, replay.FREEZE)), 'P1 control drift')
    return dict(
        schema='sign12/whole-join-edit/1', method=pricing.EDGE, control=pricing.CONTROL, P1_pin=replay.FREEZE,
        deployment=False, selection=False, structural_changes=[], sources=sources,
        edit_ops=['same kernel: packed GlobalSplitU g -> 1 with strict USO',
                  'rewire performance edge only: native inline tree increment -> whole join premium'],
        nodes=['GlobalSplitU', 'GlobalAccumulation', 'LocalSplitU', 'DepthU', 'SERIALIZED_GRID', 'MT0', 'MT1',
               'WORKSPACE', 'INLINE_REDUCTION', 'JOIN_PREMIUM', 'Fp8', 'TIME'],
        edges=['fixed: packet -> split, grid, width, incumbent, K', 'fixed: split -> workspace, reduction role',
               'perf: split, grid, width, output bytes, padded tile -> JOIN_PREMIUM',
               'perf: JOIN_PREMIUM replaces only incremental INLINE_REDUCTION -> Origami Fp8 endpoint time'],
        regime=dict(arch='gfx942', cus=304, power_cap_w=750, sku='M3000100', abi='abi1', wire='x1',
                    scalar_FNUZ=True, static=True, global_accumulation=3, mbsk=0, g=[2, 4, 8], target=1,
                    firing='LSU4; wave64 x4; one round g*n<=304; integer u=MT0*MT1/256 in [1,16]; D=2 or 4 B; '
                           'K%(g*DepthU)==0; include partial M/N tiles at full scheduled size',
                    abstain='Valid out-of-support pairs keep both P1 bills and unrounded delta. Binding error stops.'),
        calibration=dict(plan=pricing.PLAN, pin=calibration['evidence']['freeze'], rates=pricing.CALIBRATION,
                         ledger=calibration['evidence']['ledger_sha256'], units='us per dispatch',
                         gates=calibration['gates'], interpolation='at fixed g,D linear in u then n; no extrapolation',
                         source=str(rates.RATES.relative_to(ROOT)), physical_scope='synthetic complete J minus W'),
        predicted_delta=dict(units='100*(T/S-1), negative faster', S='P1_S - R + 2100*H', T='P1_T',
                             path=['serialized packet -> bound incumbent pair -> P1 Fp8 with original clocks',
                                   'S tree minus no-tree R, including occupancy and store exposure, removed once',
                                   'one measured whole-join premium H per dispatch; no further scaling',
                                   'same-kernel endpoints -> T minus S reference cycles and ratio'],
                             direction='T/S increases iff 2100*H<R on a firing edge. Missed gains may persist.',
                             vector='Independent evaluator computes the vector on every bound row before any timing.'),
        holdout=dict(cohort='SG2', n=1000, ordered_ids=identity.ORDER, reserve=predicate['reserve'],
                     kernels=predicate['kernels'], D27=sha(predicate_raw), disjoint=sha(proof_raw),
                     plans=len(exclusion['plans']), by_peer=Counter(name.split('/')[0] for name in exclusion['plans']),
                     design_n=sum(item['n'] for item in exclusion['design'].values()),
                     design_hits=exclusion['design_check']['hits'], full_hits=exclusion['full_check']['hits']),
        decision=dict(seed=score.SEED, draws=10000, paired='body in reserve order; first pass; percentile 95%',
                      primary='all-row mean of +1 resolved win/-1 resolved loss on negative calls, 0 otherwise; '
                              'lower 2.5% >0 AND all-call precision >.51 AND recall >.16; undefined fails',
                      compare_exact=['73/144', '73/448'], required='raw integer P1+S net minus P1 net and paired interval',
                      secondary='median absolute natural-log ratio error P1+S minus P1', strata=['g', 'file']),
        measured_delta=None, outcome='graph/codex-sign12/outcome.json',
        evidence=['notes/codex-sign12.md:G−1,G0,G1a,G1b,G2a', 'graph/codex-sign12/diagnosis.json',
                  'graph/codex-sign12/sweeps.json', 'graph/codex-sign12/integrity.json (both rejected)',
                  str(join.PROOF.relative_to(ROOT)), 'graph/codex-sign12/d27.json', 'graph/codex-sign12/disjoint.json'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    publish(pricing.POLICY, encode(record()), args.write)
