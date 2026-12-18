#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_drift.py ATTR_REV [--raw] (T36, CPU only)."""

import json
from pathlib import Path
import sys

import numpy as np

from review10_pool import stamp
from review11_account import canonical
from review11_score import blob, close, git, pool, require, sha, transcripts


EVAL = '4217e6083f9'
PREFIX = 'graph/eval11/l15-'
ROOT = 'graph/attr11/t36/'


def receipt(revision, raw):
    if raw:
        folder = Path.home() / 'pt-data/codex-attr11/t36/runs/L15-D-0000-0256-1/result'
        trace = transcripts(EVAL, 'L15', PREFIX, folder, replay=(revision, ROOT + 'trace.json'))
    else:
        trace = json.loads(blob(revision, ROOT + 'trace.json'))
    start = trace['start']
    pin = start['commit']
    git('merge-base', '--is-ancestor', pin, revision)
    path = 'graph/edits/codex-attr11-t36-forecast.json'
    contract = blob(pin, path)
    registry = json.loads(blob(pin, 'orchestration/ledger/frozen.json'))
    require(pin.startswith('80217ff51bd') and start['publication']['revision'] == pin and
            contract == blob(revision, path) and sha(contract) == start['freeze'] ==
            registry['polymorphic-tensile/' + path]['sha256'], 'changed contract')
    plan = json.loads(contract)
    for name, digest in plan['staged'].items():
        require(sha(blob(pin, name)) == digest, name)
    for table in plan['predicted_delta']['tables'].values():
        name = table['path']
        require(sha(blob('6f68f2f94d0', name)) == table['sha256'] == sha(blob(revision, name)), name)
    local, remote, final = trace['windows']['clock_bracket_s']
    lead = stamp(start['started']) + local - remote - stamp(start['publication']['verified_at'])
    require(local < final and lead > 0 and not start['hold'] and start['prior_s'] == 0 and
            0 < stamp(trace['end']['ended']) - stamp(start['started']) < 300, 'chronology')
    published = map(json.loads, blob(revision, 'orchestration/ledger/ledger.jsonl').splitlines())
    events = canonical(event for event in published if event.get('tranche', '').startswith('attr11t36-'))
    require(len(events) == 47 and events == canonical(trace['ledger']), 'ledger')
    first = min(stamp(batch['started']) for batch in trace['batches'].values())
    batch_lead = first - stamp(start['started']) + lead
    summary = json.loads(blob(revision, ROOT + 'drift.json'))['fresh_window']
    require(abs(batch_lead - summary['min_publication_lead_s']) < 1e-6, 'publication lead')
    print('minimum leads: lock window', lead, 'first batch', batch_lead, 'ledger', len(events))
    return plan, trace


def compare(revision, raw):
    plan, fresh = receipt(revision, raw)
    original = json.loads(blob(EVAL, PREFIX + 'trace.json'))
    jobs = blob(EVAL, PREFIX + 'jobs.json')
    require(sha(jobs) == original['start']['jobs_sha256'] == fresh['start']['jobs_sha256'], 'job binding')
    config = json.loads(jobs)
    prices = json.loads(blob(EVAL, PREFIX + 'release.json'))['rows']
    blind = json.loads(blob(EVAL, PREFIX + 'gate.json'))
    first, second = [pool(config, blind, trace, prices)[0] for trace in (original, fresh)]
    changes = list(map(json.loads, blob(revision, ROOT + 'changes.jsonl').splitlines()))
    report = json.loads(blob(revision, ROOT + 'drift.json'))['first_pass']
    require(len(first) == len(changes) == len(plan['bodies']) == 256, 'coverage')
    for case, body, record in zip(sorted(first), plan['bodies'], changes, strict=True):
        job = config['jobs'][case]
        require(body['case'] == record['case'] == case and body['kind'] == job['kind'] == record['kind'] and
                body['body'] == job['body'] and body['command_sha256'] == sha(job['command'].encode()) and
                body['packets_sha256'] == job['packets_sha256'], case)
        for trace in (original, fresh):
            require(body['gpu'] == record['gpu'] == trace['rows'][case]['gpu'] and
                    body['batch'] == trace['rows'][case]['batch'] and
                    body['repeat_batch'] == trace['replicates'].get(case, {}).get('batch'), case)
        pair = np.log1p([window[case]['observed'] / 100 for window in (first, second)])
        require(close(pair[1] - pair[0], record['change']), case)
        record['change'] = pair[1] - pair[0]
        record['errors'] = np.abs(pair - np.log1p(prices[case]['F0'] / 100))
    for kind, size in [('all', 256), ('parallel', 168), ('tree', 88)]:
        group = [row for row in changes if kind in ('all', row['kind'])]
        require(len(group) == size == report[kind]['n'], kind)
        indices = np.random.default_rng(11114).integers(size, size=(10000, size))
        values = np.array([row['change'] for row in group])
        for key, vector in [('absolute', abs(values)), ('signed', values)]:
            estimate = report[kind][key]
            limits = np.quantile(np.median(vector[indices], axis=1), [.025, .975])
            require(estimate['draws'] == 10000 and close(estimate['median'], np.median(vector)) and
                    np.allclose(limits, estimate['interval95'], atol=1e-12, rtol=0), (kind, key))
            print(kind, key, np.median(vector), limits)
        print(kind, 'F0 median absolute errors, original and repeat',
              np.median([row['errors'] for row in group], axis=0))


if __name__ == '__main__':
    require(len(sys.argv) >= 2 and sys.argv[2:] in ([], ['--raw']), __doc__)
    compare(sys.argv[1], '--raw' in sys.argv)
