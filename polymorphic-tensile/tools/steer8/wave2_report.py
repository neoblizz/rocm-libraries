#!/usr/bin/env python3
"""Build the committed wave-2 score summary (CPU only, post-decode).

Runs the validator and the frozen scorer on all rows and on the amendment-A1 sensitivity set (the 25 rows that
overlap the split8 frame removed), adds the exact-set accuracy of three point rules on the same rows, and the run
throughput from the records' own timestamps.
  wave1-rule : the wave-1 freeze rule (solution StaggerU 0 -> both axes, else the mapping's non-driver axis only).
  structural : E2 (one start -> both axes, else the non-driver axis only).
  argmax     : structural plus the frozen visibility probability read as a point rule (p_break < 0.5 -> both axes).
               Secondary and NOT a frozen endpoint: the 0.5 threshold was not written in freeze.json.

Usage: cd polymorphic-tensile; PYTHONPATH=tools python3 -B -m steer8.wave2_report SAMPLE_JSON RESULTS_JSONL A1_JSON --out JSON
       [--solutions DIR]
"""
import argparse
import collections
import json
from pathlib import Path

from steer8.wave2_score import observed, score
from steer8.wave2_validate import validate


def point_rules(sample, recs, solutions):
    frozen = {s['id']: s for s in sample}
    agg = collections.defaultdict(collections.Counter)
    for r in recs:
        if r['status'] != 'ok':
            continue
        s = frozen[r['id']]
        pr = s['prediction']
        obs = observed(r, 'su_on')
        sol = solutions[s['lib']][str(s['index'])]
        assert sol['uid'] == s['uid'], 'solution table drift ' + s['id']
        wave1 = ['rows', 'cols'] if sol['su'] == 0 else (['cols'] if sol['mapping'] == 0 else ['rows'])
        structural = ['rows', 'cols'] if pr['starts'] == 1 else pr['preserved']
        argmax = ['rows', 'cols'] if (not pr['at_risk'] or pr['p_break'] < 0.5) else pr['preserved']
        for k in ('ALL', 'out:' + s['out'], s['cell']):
            c = agg[k]
            c['n'] += 1
            c['wave1_rule'] += obs == wave1
            c['structural'] += obs == structural
            c['argmax'] += obs == argmax
    return {k: dict(v) for k, v in sorted(agg.items())}


def throughput(recs):
    t0 = min(r['t0'] for r in recs)
    t1 = max(r['t0'] + r['dt'] for r in recs)
    gpus = sorted({r['gpu'] for r in recs})
    return dict(rows=len(recs), gpus=len(gpus), wall_s=round(t1 - t0, 1),
                rows_per_hour=round(len(recs) / (t1 - t0) * 3600),
                note='t0/dt are per-chunk timestamps from the pool clock; GPU idle fraction was not sampled')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('sample')
    ap.add_argument('results')
    ap.add_argument('a1')
    ap.add_argument('--out', required=True)
    ap.add_argument('--solutions', default=str(Path.home() / 'pt-data/claude-steer-8/w2work'),
                    help='directory with solutions-<lib>.json written by wave2_sample.py (raw SU and mapping)')
    a = ap.parse_args()
    solutions = {f.stem[len('solutions-'):]: json.load(open(f)) for f in Path(a.solutions).glob('solutions-*.json')}
    sample = json.load(open(a.sample))['sample']
    recs = [json.loads(x) for x in open(a.results) if x.strip()]
    a1 = set(json.load(open(a.a1))['ids'])
    v = validate(sample, recs)
    assert v['ok'], 'validation failed'
    rest = [r for r in recs if r['id'] not in a1]
    out = dict(validation=v, throughput=throughput(recs),
               all=score(sample, recs), a1_excluded=score(sample, rest),
               point_rules=dict(all=point_rules(sample, recs, solutions),
                                a1_excluded=point_rules(sample, rest, solutions)),
               mismatches=[dict(id=r['id'], cls=r['cls'], cell=r['cell'], frozen_index=r['index'],
                                found_index=r['found_index'], observed=r['observed'])
                           for r in recs if r['status'] == 'incumbent_mismatch'])
    json.dump(out, open(a.out, 'w'), indent=1, sort_keys=True)
    for name in ('all', 'a1_excluded'):
        c = out[name]['strata']['ALL']
        ind = out[name]['indeterminate']['ALL']
        p = out['point_rules'][name]['ALL']
        print(f"{name:12s} n={c['n']} E1 {c['E1']} E2 {c['E2']} (single {c['E2_single']}/{c['n_single']} multi "
              f"{c['E2_multi']}/{c['n_multi']}) E3det {c['E3_det']}/{c['n_det']} indet n={ind['n']} "
              f"logloss {ind['logloss']} brier {ind['brier']} E4 {c['E4']} | wave1-rule {p['wave1_rule']} "
              f"structural {p['structural']} argmax {p['argmax']}")
    print('throughput', out['throughput'])


if __name__ == '__main__':
    main()
