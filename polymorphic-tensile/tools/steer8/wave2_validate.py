#!/usr/bin/env python3
"""Validate wave-2 records against the frozen sample before trusting the score (CPU only).

Added after the raw publish (7f5a3304f92) at codex-review-9's request; it does not change any frozen arithmetic.
Checks: result-id bijection with the frozen sample (refusals included), frozen UID/index/M/N/K/lib/layout/types
and prediction per row, identity_ok re-derived from found_index/found_uid, status consistency, and vacuous
skips kept apart from empirical passes (a 'skip' is only legal on a single-line axis: M==1 rows, N==1 cols).

Usage: cd polymorphic-tensile; PYTHONPATH=tools python3 -B -m steer8.wave2_validate SAMPLE_JSON RESULTS_JSONL [--out JSON]
"""
import argparse
import collections
import json

from steer8.wave2_worker import uid_number

FROZEN = ('uid', 'index', 'M', 'N', 'K', 'lib', 'layout', 'dtype', 'out', 'tok', 'cell', 'cls', 'size_class',
          'prediction')


def validate(sample, recs):
    frozen = {s['id']: s for s in sample}
    ids = [r['id'] for r in recs]
    dup = sorted(k for k, v in collections.Counter(ids).items() if v > 1)
    missing = sorted(set(frozen) - set(ids))
    extra = sorted(set(ids) - set(frozen))
    field_drift, identity_drift, status_bad, illegal_skip = [], [], [], []
    vac = collections.Counter()
    e1 = collections.Counter()
    for r in recs:
        s = frozen.get(r['id'])
        if s is None:
            continue
        for f in FROZEN:
            if r.get(f) != s.get(f):
                field_drift.append((r['id'], f))
        fi, fu = r.get('found_index'), r.get('found_uid')
        ident = fi == s['index'] and fu is not None and uid_number(fu) == s['uid']
        if ident != r.get('identity_ok'):
            identity_drift.append(r['id'])
        if r['status'] == 'ok' and not ident:
            status_bad.append((r['id'], 'ok without identity'))
        if r['status'] == 'incumbent_mismatch' and ident:
            status_bad.append((r['id'], 'mismatch with identity'))
        unit = {'rows': s['M'] == 1, 'cols': s['N'] == 1}
        obs = r.get('observed') or {}
        for key, v in obs.items():
            ax = key.rsplit('_', 1)[1]
            if v == 'skip':
                if unit[ax]:
                    vac['vacuous_skips'] += 1
                else:
                    illegal_skip.append((r['id'], key))
        if r['status'] != 'ok':
            continue
        if unit['rows'] or unit['cols']:
            vac['rows_with_unit_axis'] += 1
        for ax in s['prediction']['preserved']:
            v = obs[f'su_on_{ax}']
            kind = 'vacuous' if (v == 'skip' and unit[ax]) else 'empirical'
            e1[f'{kind}_n'] += 1
            e1[f'{kind}_pass'] += v == 'pass' or kind == 'vacuous'
    ok = not (dup or missing or extra or field_drift or identity_drift or status_bad or illegal_skip)
    return dict(ok=ok, n_sample=len(frozen), n_records=len(recs), duplicates=dup, missing=missing, extra=extra,
                field_drift=field_drift, identity_drift=identity_drift, status_inconsistent=status_bad,
                illegal_skips=illegal_skip, status=dict(collections.Counter(r['status'] for r in recs)),
                vacuous=dict(vac), preserved_axes=dict(e1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('sample')
    ap.add_argument('results')
    ap.add_argument('--out')
    a = ap.parse_args()
    res = validate(json.load(open(a.sample))['sample'], [json.loads(x) for x in open(a.results) if x.strip()])
    print(json.dumps(res, indent=1, sort_keys=True))
    if a.out:
        json.dump(res, open(a.out, 'w'), indent=1, sort_keys=True)
    raise SystemExit(0 if res['ok'] else 1)


if __name__ == '__main__':
    main()
