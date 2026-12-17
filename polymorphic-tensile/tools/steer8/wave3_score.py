#!/usr/bin/env python3
"""Score wave 3 against the frozen visibility predictions (CPU only).

Usage: cd polymorphic-tensile; PYTHONPATH=tools python3 -B -m steer8.wave3_score SAMPLE_JSON RESULTS_JSONL [--out JSON]
Endpoints (frozen in orchestration/libsample/wave3/freeze.json before launch). Scored rows: status ok (the discovered
incumbent is the frozen one, every gate valid); every result ID must map one-to-one onto the frozen sample.
  G1 the predicted preserved axis passes with USO off: 100%.
  G2 USO1 passes both axes: 100%.
  P1 per output type, the number of driver-axis breaks lies in the central 95% Poisson-binomial interval of the PRIMARY
     model's per-row probabilities.
  P2 tails, per output type and pooled: breaks in the primary 'hold' class (p <= 0.05) and holds in its 'break' class
     (p >= 0.95) do not exceed the 97.5% Poisson-binomial upper bound.
  P3 mean log loss: primary < wave-2 frozen model, paired bootstrap over rows (10,000 draws, seed 1219), the 95%
     interval of (primary - wave2) entirely below 0.
  S1 (secondary, no criterion): primary vs the theory-exponent model, same bootstrap.
"""
import argparse
import collections
import json
import math
import random

from steer8.wave2_score import observed

MODELS = ('p_break', 'p_break_theory', 'p_break_wave2')


def pb_dist(ps):
    dist = [1.0]
    for p in ps:
        new = [0.0] * (len(dist) + 1)
        for i, v in enumerate(dist):
            new[i] += v * (1 - p)
            new[i + 1] += v * p
        dist = new
    return dist


def quantile(dist, q):
    acc = 0.0
    for i, v in enumerate(dist):
        acc += v
        if acc >= q - 1e-12:
            return i
    return len(dist) - 1


def ll(p, b):
    q = min(max(p, 1e-6), 1 - 1e-6)
    return -(math.log(q) if b else math.log(1 - q))


def boot(diffs, seed=1219, n=10000):
    rng = random.Random(seed)
    m = len(diffs)
    means = sorted(sum(diffs[rng.randrange(m)] for _ in range(m)) / m for _ in range(n))
    return [round(sum(diffs) / m, 5), round(means[int(0.025 * n)], 5), round(means[int(0.975 * n) - 1], 5)]


def score(sample, recs):
    frozen = {s['id']: s for s in sample}
    ids = [r['id'] for r in recs]
    assert len(ids) == len(set(ids)) and set(ids) == set(frozen), 'result ids are not a bijection with the sample'
    status = collections.Counter(r['status'] for r in recs)
    rows = []
    for r in recs:
        s = frozen[r['id']]
        for f in ('uid', 'index', 'M', 'N', 'K', 'lib', 'layout', 'prediction'):
            assert r[f] == s[f], f'frozen field drift {r["id"]} {f}'
        if r['status'] != 'ok':
            continue
        pr = s['prediction']
        obs = observed(r, 'su_on')
        rows.append(dict(id=r['id'], out=s['out'], bin=s['bin'], cls=s['cls'], pr=pr,
                         g1=all(ax in obs for ax in pr['preserved']), g2=observed(r, 'uso1') == ['rows', 'cols'],
                         brk=pr['at_risk'][0] not in obs))
    res = dict(status=dict(status), n=len(rows), G1=[sum(x['g1'] for x in rows), len(rows)],
               G2=[sum(x['g2'] for x in rows), len(rows)])
    p1, p2 = {}, {}
    for o in ('f16', 'bf16', 'all'):
        rs = [x for x in rows if o == 'all' or x['out'] == o]
        if not rs:
            continue
        d = pb_dist([x['pr']['p_break'] for x in rs])
        obs_b = sum(x['brk'] for x in rs)
        lo, hi = quantile(d, 0.025), quantile(d, 0.975)
        p1[o] = dict(n=len(rs), breaks=obs_b, expected=round(sum(x['pr']['p_break'] for x in rs), 2), interval=[lo, hi],
                     passed=lo <= obs_b <= hi,
                     expected_theory=round(sum(x['pr']['p_break_theory'] for x in rs), 2),
                     expected_wave2=round(sum(x['pr']['p_break_wave2'] for x in rs), 2))
        hold = [x for x in rs if x['cls'] == 'hold']
        brk = [x for x in rs if x['cls'] == 'break']
        t = {}
        if hold:
            dh = pb_dist([x['pr']['p_break'] for x in hold])
            t['hold'] = dict(n=len(hold), broke=sum(x['brk'] for x in hold), bound=quantile(dh, 0.975),
                             expected=round(sum(x['pr']['p_break'] for x in hold), 2))
            t['hold']['passed'] = t['hold']['broke'] <= t['hold']['bound']
        if brk:
            db = pb_dist([1 - x['pr']['p_break'] for x in brk])
            t['break'] = dict(n=len(brk), held=sum(not x['brk'] for x in brk), bound=quantile(db, 0.975),
                              expected=round(sum(1 - x['pr']['p_break'] for x in brk), 2))
            t['break']['passed'] = t['break']['held'] <= t['break']['bound']
        p2[o] = t
    res['P1'], res['P2'] = p1, p2
    lls = {m: [ll(x['pr'][m], x['brk']) for x in rows] for m in MODELS}
    res['logloss'] = {m: round(sum(v) / len(v), 4) for m, v in lls.items()}
    res['logloss_by_out'] = {o: {m: round(sum(ll(x['pr'][m], x['brk']) for x in rows if x['out'] == o) /
                                     max(1, sum(x['out'] == o for x in rows)), 4) for m in MODELS} for o in ('f16', 'bf16')}
    d3 = boot([a - b for a, b in zip(lls['p_break'], lls['p_break_wave2'])])
    res['P3'] = dict(diff_primary_minus_wave2=d3, passed=d3[2] < 0)
    res['S1'] = dict(diff_primary_minus_theory=boot([a - b for a, b in zip(lls['p_break'], lls['p_break_theory'])]))
    rel = collections.defaultdict(lambda: [0, 0, 0.0, 0.0, 0.0])
    for x in rows:
        for k in (f"{x['out']}|bin{x['bin']}", f"all|bin{x['bin']}"):
            v = rel[k]
            v[0] += 1
            v[1] += x['brk']
            v[2] += x['pr']['p_break']
            v[3] += x['pr']['p_break_theory']
            v[4] += x['pr']['p_break_wave2']
    res['reliability'] = {k: dict(n=v[0], breaks=v[1], primary=round(v[2], 2), theory=round(v[3], 2),
                                  wave2=round(v[4], 2)) for k, v in sorted(rel.items())}
    res['verdict'] = dict(G=res['G1'][0] == res['G1'][1] and res['G2'][0] == res['G2'][1],
                          P1=all(v['passed'] for k, v in p1.items() if k != 'all'),
                          P2=all(t['passed'] for o in p2.values() for t in o.values()),
                          P3=res['P3']['passed'])
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('sample')
    ap.add_argument('results')
    ap.add_argument('--out')
    a = ap.parse_args()
    res = score(json.load(open(a.sample))['sample'], [json.loads(x) for x in open(a.results) if x.strip()])
    print(json.dumps({k: res[k] for k in ('status', 'n', 'G1', 'G2', 'P1', 'P2', 'P3', 'S1', 'logloss',
                                          'logloss_by_out', 'verdict')}, indent=1))
    if a.out:
        json.dump(res, open(a.out, 'w'), indent=1, sort_keys=True)


if __name__ == '__main__':
    main()
