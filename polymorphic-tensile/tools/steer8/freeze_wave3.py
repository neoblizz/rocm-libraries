#!/usr/bin/env python3
"""Write the wave-3 freeze (CPU only): copies sample and shards into orchestration/libsample/wave3/ with hashes.

Usage: cd polymorphic-tensile; PYTHONPATH=tools python3 -B -m steer8.freeze_wave3 WORK_DIR SPLIT8_CANDIDATES_JSON
"""
import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from steer8.regime3 import PRIMARY, THEORY, WAVE2
from steer8.wave3_score import pb_dist, quantile

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / 'orchestration/libsample/wave3'
TOOLS = ['tools/steer8/regime.py', 'tools/steer8/regime3.py', 'tools/steer8/wave1.py', 'tools/steer8/wave2_sample.py',
         'tools/steer8/wave2_worker.py', 'tools/steer8/wave2_score.py', 'tools/steer8/wave3_sample.py',
         'tools/steer8/wave3_score.py', 'tools/steer8/freeze_wave3.py']


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    work, split8 = Path(sys.argv[1]), Path(sys.argv[2])
    DEST.mkdir(parents=True, exist_ok=True)
    shutil.copy(work / 'sample.json', DEST / 'sample.json')
    for g in range(8):
        shutil.copy(work / f'shard{g}.json', DEST / f'shard{g}.json')
    s = json.load(open(DEST / 'sample.json'))
    rows = s['sample']
    pred = {}
    for o in ('f16', 'bf16'):
        rs = [r for r in rows if r['out'] == o]
        d = pb_dist([r['prediction']['p_break'] for r in rs])
        pred[o] = dict(rows=len(rs), expected_breaks=round(sum(r['prediction']['p_break'] for r in rs), 2),
                       interval95=[quantile(d, 0.025), quantile(d, 0.975)],
                       expected_breaks_theory=round(sum(r['prediction']['p_break_theory'] for r in rs), 2),
                       expected_breaks_wave2=round(sum(r['prediction']['p_break_wave2'] for r in rs), 2),
                       per_class={c: sum(r['cls'] == c for r in rs) for c in ('hold', 'indeterminate', 'break')})
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    freeze = dict(
        purpose='claude-steer-8 wave 3: calibration test of the GSU-corrected, single-constant visibility layer',
        frozen_at=time.strftime('%Y-%m-%dT%H:%M:%S%z'), base_commit=head,
        rule=dict(code='tools/steer8/regime3.py', structural='unchanged: tools/steer8/regime.py:structural (wave-2 freeze)',
                  visibility='p_vis = min(1, c*2^(p_out-24)*(T_split/12)^alpha), T_split = K/(k_inst*GSU); '
                             'E = (starts-1)*L_other*p_vis; P(break) = 1-exp(-E)',
                  primary=PRIMARY, theory=THEORY, wave2=WAVE2,
                  fit='waves 1+2 at-risk 16-bit rows (1,278; exposed). Decision rule fixed before the fit: alpha by '
                      '5-fold out-of-fold log loss by UID over {0.1,0.2,0.25,0.3,0.35,0.4,0.5}, then c by maximum likelihood; '
                      'OOF 0.3750/0.3643/0.3613/0.3599/0.3602/0.3622/0.3714; per-type constants at alpha 0.5 OOF 0.3747 '
                      '(no gain). Fit on wave 1 only and scored on wave 2: log loss 0.3220 (primary form) vs 0.4078 '
                      '(wave-2 frozen form).'),
        sample=dict(path='orchestration/libsample/wave3/sample.json', sha256=sha(DEST / 'sample.json'), rows=len(rows),
                    seed=s['meta']['seed'], strata='output type x 7 bins of primary P(break), 40 per stratum, one row per UID',
                    meta=s['meta'], shards={f'shard{g}.json': sha(DEST / f'shard{g}.json') for g in range(8)},
                    exclusions=dict(wave1_detaxis=s['meta']['n_excluded_wave1_detaxis'],
                                    wave2=dict(n=s['meta']['n_excluded_wave2'],
                                               sample_sha256=sha(ROOT / 'orchestration/libsample/wave2/sample.json')),
                                    split8=dict(n=s['meta']['n_excluded_split8'], candidates_sha256=sha(split8),
                                                source='pt/codex-split8 graph/split8/CANDIDATES-gfx942.json'),
                                    streamk='Stream-K tile-strategy kernels', f32_output='not sampled')),
        predicted=pred,
        endpoints=dict(
            G1='predicted preserved axis passes (USO off): 100%',
            G2='USO1 both axes pass: 100%',
            P1='per output type, driver-axis breaks inside the central 95% Poisson-binomial interval of the primary p',
            P2='per output type and pooled: hold-class breaks and break-class holds <= 97.5% Poisson-binomial bound',
            P3='mean log loss primary < wave-2 model; paired bootstrap (10,000, seed 1219) 95% interval below 0',
            S1='secondary: primary vs theory exponent, same bootstrap, no criterion',
            size='if the primary model is exactly right, P1 fails with probability up to ~10% (two 95% tests) and P2 up '
                 'to ~15% (six 97.5% bounds); a P1 or P2 failure is reported as such, not explained away',
            consequence='G, P1, P2 and P3 all pass: the GSU-corrected single constant replaces the wave-2 per-type '
                        'constants in graph/edits/claude-steer-8-determinism-regime.json. Otherwise the record keeps the '
                        'wave-2 constants and states the failure.'),
        host='same pool build, libraries and worker as wave 2 (orchestration/libsample/wave2/freeze.json:host,libraries)',
        tools={t: sha(ROOT / t) for t in TOOLS})
    (DEST / 'freeze.json').write_text(json.dumps(freeze, indent=1, sort_keys=True))
    print(json.dumps(dict(sample_sha256=freeze['sample']['sha256'], predicted=pred), indent=1))


if __name__ == '__main__':
    main()
