#!/usr/bin/env python3
"""Score wave 2 against the frozen predictions (CPU only).

Usage: cd polymorphic-tensile; PYTHONPATH=tools python3 -B -m steer8.wave2_score SAMPLE_JSON RESULTS_JSONL... [--out JSON]
Endpoints (frozen in orchestration/libsample/wave2/freeze.json before any wave-2 decode):
  E1 preserved axes: every predicted preserved axis passes with USO off (deterministic structural rule).
  E2 exact set, structural: observed set == (both if starts == 1 else the non-driver axis only).
  E3 exact set, visibility-refined: on determinate classes (both, break, hold) observed == predicted exact set;
     on 'indeterminate' rows log loss and Brier of p_break against the driver-axis outcome.
  E4 USO1: rows and cols both pass.
A 'skip' on a single-line axis (M==1 rows, N==1 cols) counts as a pass (vacuous). Rows whose discovered incumbent
differs from the frozen one are reported separately and not scored.
"""
import argparse
import collections
import json
import math


def observed(rec, tag):
    vac = {'rows': rec['M'] == 1, 'cols': rec['N'] == 1}
    out = []
    for ax in ('rows', 'cols'):
        v = rec['observed'][f'{tag}_{ax}']
        if v == 'pass' or (v == 'skip' and vac[ax]):
            out.append(ax)
    return out


def score(sample, recs):
    frozen = {s['id']: s for s in sample}
    status = collections.Counter(r['status'] for r in recs)
    agg = collections.defaultdict(lambda: collections.Counter())
    rel = collections.defaultdict(lambda: [0, 0, 0.0])
    ll = collections.defaultdict(lambda: [0.0, 0.0, 0])
    fails = []
    for r in recs:
        if r['status'] != 'ok':
            continue
        s = frozen[r['id']]
        assert s['prediction'] == r['prediction'], 'prediction drift ' + r['id']
        pr = s['prediction']
        obs = observed(r, 'su_on')
        uso = observed(r, 'uso1')
        structural = ['rows', 'cols'] if pr['starts'] == 1 else pr['preserved']
        keys = ['ALL', s['cell'], s['cell'] + ':' + s['cls'], 'class:' + s['cls'], 'out:' + s['out'],
                'dtype:' + s['dtype'] + '/' + ('f32' if s['out'] == 'f32' else 'half'), 'layout:' + s['layout']]
        e1 = all(ax in obs for ax in pr['preserved'])
        e2 = obs == structural
        e4 = uso == ['rows', 'cols']
        for k in keys:
            c = agg[k]
            c['n'] += 1
            c['E1'] += e1
            c['E2'] += e2
            c['E4'] += e4
            if pr['starts'] == 1:
                c['n_single'] += 1
                c['E2_single'] += e2
            else:
                c['n_multi'] += 1
                c['E2_multi'] += e2
            if pr['exact'] is not None:
                c['n_det'] += 1
                c['E3_det'] += obs == pr['exact']
            else:
                c['n_indet'] += 1
        if not e1 or not e4:
            fails.append(dict(id=r['id'], cell=s['cell'], cls=s['cls'], obs=obs, uso1=uso, pred=pr, kernel=r.get('kernel')))
        if pr['at_risk']:
            brk = pr['at_risk'][0] not in obs
            p = pr['p_break']
            b = min(5, int(p * 5)) if p < 0.95 else 5
            b = 'p>=0.95' if p >= 0.95 else ('p<=0.05' if p <= 0.05 else f'{p:.2f}'[:3] + 'x')
            for k in ('ALL', 'out:' + s['out']):
                rel[(k, b)][0] += 1
                rel[(k, b)][1] += brk
                rel[(k, b)][2] += p
            if pr['exact'] is None:
                q = min(max(p, 1e-6), 1 - 1e-6)
                for k in ('ALL', s['cell'], 'out:' + s['out']):
                    ll[k][0] += -(math.log(q) if brk else math.log(1 - q))
                    ll[k][1] += (p - brk) ** 2
                    ll[k][2] += 1
    return dict(status=dict(status), strata={k: dict(v) for k, v in sorted(agg.items())},
                reliability={f'{k}|{b}': dict(n=v[0], breaks=v[1], mean_p=round(v[2] / v[0], 4))
                             for (k, b), v in sorted(rel.items())},
                indeterminate={k: dict(n=v[2], logloss=round(v[0] / v[2], 4), brier=round(v[1] / v[2], 4))
                               for k, v in sorted(ll.items()) if v[2]},
                failures=fails)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('sample')
    ap.add_argument('results', nargs='+')
    ap.add_argument('--out')
    a = ap.parse_args()
    sample = json.load(open(a.sample))['sample']
    recs = [json.loads(line) for f in a.results for line in open(f) if line.strip()]
    res = score(sample, recs)
    print('status', res['status'])
    for k in ('ALL', 'out:half' if False else 'out:f16', 'out:bf16', 'out:f32', 'class:both', 'class:hold',
              'class:indeterminate', 'class:break'):
        if k in res['strata']:
            c = res['strata'][k]
            print(f"{k:22s} n={c['n']:5d} E1 {c['E1']}/{c['n']} E2 {c['E2']}/{c['n']} "
                  f"(single {c.get('E2_single', 0)}/{c.get('n_single', 0)}, multi {c.get('E2_multi', 0)}/{c.get('n_multi', 0)}) "
                  f"E3det {c.get('E3_det', 0)}/{c.get('n_det', 0)} E4 {c['E4']}/{c['n']}")
    for k, v in res['indeterminate'].items():
        if k.startswith('ALL') or k.startswith('out:'):
            print('indeterminate', k, v)
    print('E1/E4 failures', len(res['failures']))
    if a.out:
        json.dump(res, open(a.out, 'w'), indent=1, sort_keys=True)


if __name__ == '__main__':
    main()
