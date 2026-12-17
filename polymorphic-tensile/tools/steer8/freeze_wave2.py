#!/usr/bin/env python3
"""Write the wave-2 freeze record (CPU only). Run BEFORE any wave-2 gate is decoded; commit the outputs.

Usage: cd polymorphic-tensile; PYTHONPATH=tools python3 -B -m steer8.freeze_wave2 WORK_DIR HOST_SHA_JSON
  WORK_DIR       output of steer8.wave2_sample (sample.json, solutions-*.json)
  HOST_SHA_JSON  sha256 of the pool's hipblaslt-bench and libhipblaslt.so (measured on the pool, no host names)
Writes orchestration/libsample/wave2/{sample.json,freeze.json,shard0..7.json}.
"""
import hashlib
import json
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

from steer8 import regime
from steer8.wave2_sample import LIBS, C_VIS, QUOTA_HALF, QUOTA_F32

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'orchestration/libsample/wave2'
TOOLS = ['tools/steer8/regime.py', 'tools/steer8/wave2_sample.py', 'tools/steer8/wave2_worker.py',
         'tools/steer8/wave2_score.py', 'tools/steer8/wave1.py', 'tools/steer8/freeze_wave2.py']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def manifest(d):
    files = sorted(p for p in Path(d).iterdir() if p.is_file())
    lines = ''.join(f'{sha(p)}  {p.name}\n' for p in files)
    return dict(files=len(files), manifest_sha256=hashlib.sha256(lines.encode()).hexdigest())


def main():
    work, host = Path(sys.argv[1]), json.load(open(sys.argv[2]))
    OUT.mkdir(parents=True, exist_ok=True)
    raw = (work / 'sample.json').read_bytes()
    (OUT / 'sample.json').write_bytes(raw)
    data = json.loads(raw)
    sample = data['sample']
    shards = [[] for _ in range(8)]
    for i, row in enumerate(sorted(sample, key=lambda r: (r['lib'], r['id']))):
        shards[i % 8].append(row)
    for g, rows in enumerate(shards):
        (OUT / f'shard{g}.json').write_text(json.dumps(rows, sort_keys=True))
    gfx1201 = subprocess.run(['git', 'show', '6c9f4bd0b13:polymorphic-tensile/orchestration/libsample/gfx1201/predictions.jsonl'],
                             cwd=ROOT, capture_output=True, check=True).stdout
    g_rows = [json.loads(line) for line in gfx1201.decode().splitlines() if line.strip()]
    g_f32_multi = [r['id'] for r in g_rows if r.get('dest') == 'f32' and r.get('starts', 1) >= 2]
    freeze = dict(
        frozen_at=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
        base_commit=subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True).stdout.strip(),
        purpose='claude-steer-8 wave 2: kernel-disjoint MI300X test of the determinism-edge regime condition',
        incumbent='the solution hipBLASLt selects (heuristic top-1) for a GridBased ExactLogic key; frozen expected '
                  'index+UID = the matching-table entry; a different discovered incumbent is reported, not scored',
        rule=dict(code='tools/steer8/regime.py', structural='starts = min(SU_eff, tiles along the driver axis) with '
                  'SU_eff the device clamp of StaggerU against per-split loops (GSU -1 via calculateAutoGSU, 304 CUs); '
                  'starts==1 -> rows+cols preserved; starts>=2 -> non-driver axis preserved, driver axis at risk; '
                  'mapping 4 and mapping 2 at batch 1 -> one start',
                  visibility='P(break of the at-risk axis) = 1-exp(-c_vis*2^(p_out-24)*sqrt(T/12)*(starts-1)*L_other), '
                  'T=K/k_inst, p_out 10 (f16), 7 (bf16); f32 out: p_vis>=0.5 per element',
                  c_vis=C_VIS, p_hi=regime.P_HI, p_lo=regime.P_LO, cus=regime.CUS_GFX942,
                  classes='both (starts==1), break (P>=0.95), hold (P<=0.05, predicts both pass), indeterminate'),
        data=dict(init='norm_dist (fresh seed per process, as wave 1)', uso='off and on', checks='row, column'),
        endpoints=dict(
            E1='every predicted preserved axis passes (USO off); criterion: 100% in every stratum',
            E2='observed set == structural set; criterion: 100% on starts==1; reported on starts>=2',
            E3='determinate classes: observed == predicted exact set; criterion >= 95% per out-type; '
               'indeterminate: log loss < 0.693 (coin) and calibration table',
            E4='USO1 both axes pass; criterion 100%',
            f32='f32-out starts>=2 rows break the driver axis in >= 95%'),
        cross_arch=dict(target='codex-gfx1201-axis predictions at 6c9f4bd0b13', prediction='f32-destination rows with '
                        'starts>=2 break the driver axis in >= 95% of gated rows', n_rows=len(g_f32_multi),
                        predictions_sha256=hashlib.sha256(gfx1201).hexdigest()),
        sample=dict(path='orchestration/libsample/wave2/sample.json', sha256=sha(OUT / 'sample.json'), rows=len(sample),
                    seed=data['meta']['seed'], quota_half=QUOTA_HALF, quota_f32=QUOTA_F32,
                    per_cell=dict(Counter(r['cell'] for r in sample)), per_class=dict(Counter(r['cls'] for r in sample)),
                    excluded_uids=data['meta']['n_excluded_uids'], wave1_uids=data['meta']['n_wave1_uids'],
                    kernels_after_exclusion=data['meta']['n_kernels_after_exclusion'],
                    shards={f'shard{g}.json': sha(OUT / f'shard{g}.json') for g in range(8)}),
        solutions={p.name: sha(p) for p in sorted(work.glob('solutions-*.json'))},
        libraries={name: manifest(d) for name, d in LIBS.items()},
        host=host,
        tools={t: sha(ROOT / t) for t in TOOLS},
    )
    (OUT / 'freeze.json').write_text(json.dumps(freeze, indent=1, sort_keys=True) + '\n')
    print(json.dumps(dict(rows=len(sample), sample_sha256=freeze['sample']['sha256'],
                          gfx1201_f32_multi=len(g_f32_multi)), indent=0))


if __name__ == '__main__':
    main()
