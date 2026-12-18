#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.drift36 [--write]. Two-window drift, no rescoring."""

import argparse
from collections import Counter
from math import isclose
import runpy

from attr11 import plan36, run36
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, verified
from perfwave9 import trace, worker
from perfwave9.panel import compact
from perfwave9.trace import stamp


PIN = '80217ff51bd317dd0577d37a1cea76031e779cdd'
TRACE = run36.OUT / 'trace.json'
OBSERVED = ROOT / 'graph/edits/codex-attr11-t36-observed.json'


def reconcile(evidence):
    entries = evidence['ledger']
    actual = [compact(event) for line in worker.LEDGER.read_bytes().splitlines()
              if (event := parse(line)).get('tranche', '').startswith(run36.TAG + '-')]
    require(len(actual) == len(set(actual)) and sorted(actual) == sorted(map(compact, entries)),
            'T36 missing, duplicate or unrelated ledger event')
    return dict(events=len(entries), kinds=Counter(record['kind'] for record in entries),
                sorted_compact_sha256=sha(b''.join(sorted(actual))), raw_sha256=evidence['ledger_sha256'])


def validate(evidence, plan, original):
    git('merge-base', '--is-ancestor', PIN, 'HEAD')
    worker.output(worker.PTQ, 'check-frozen', run36.FROZEN)
    raw = verified(run36.FROZEN, PIN)
    start, end, window = (evidence[key] for key in ('start', 'end', 'windows'))
    trace.metadata([start['before'], end['after']])
    publication = start['publication']
    require(raw == encode(plan) and start['commit'] == publication['revision'] == PIN
            and start['committed'] == publication['committed'] == git('log', '-1', '--no-walk', '--format=%cI', PIN)
            and start['freeze'] == sha(raw) and start['experiment'] == run36.TAG and start['mode'] == run36.MODE
            and start['lane'] == 'l15' and start['gpus'] == run36.GPUS and start['hold'] is False
            and start['jobs_sha256'] == plan['evidence']['hashes']['jobs.json'] and start['jobs'] == 256
            and start['initial'] == end['codes'] == [0] * 8, 'not the published T36 suite')
    elapsed = run36.elapsed(start, end)
    require(start['clock'] == window['clock_bracket_s'] and stamp(original['end']['ended']) < stamp(start['started'])
            and isclose(window['including_locks_s'], elapsed, abs_tol=1e-6)
            and 0 < window['suite_s'] <= elapsed and window['after_barrier_s'] >= 0
            and set(map(int, window['per_gpu'])) == set(run36.GPUS), 'unverified or overlapping window')
    batches = evidence['batches']
    first = min(stamp(batch['started']) for batch in batches.values())
    last = max(stamp(batch['finished']) for batch in batches.values())
    last_primary = max(stamp(batch['finished']) for batch in batches.values() if not batch['replicate'])
    first_repeat = min(stamp(batch['started']) for batch in batches.values() if batch['replicate'])
    require(stamp(start['started']) <= first < last_primary <= first_repeat < last <= stamp(end['ended'])
            and all(stamp(batch['started']) < stamp(batch['finished']) for batch in batches.values()), 'batch order')
    events = evidence['ledger']
    require(all(item['tranche'] == run36.TAG + '-' + run36.MODE for item in events)
            and events[0]['kind'] == events[-1]['kind'] == 'pool-sample'
            and window['ptq'] == runpy.run_path(str(worker.PTQ))['tranche_summary'](events)
            and 'GPU idle' in window['ptq'] and 'n/a' not in window['ptq'], 'missing PTQ bracket')
    workers = [item for item in events if item['kind'] != 'pool-sample']
    require(len(workers) == 16, 'unexpected PTQ workers')
    for gpu in run36.GPUS:
        begin, finish = [item for item in workers if item['gpu'] == str(gpu)]
        trace.metadata([begin['meta'], finish['meta']])
        require(begin['kind'] == 'timed-start' and finish['kind'] == 'timed-exit' and finish['returncode'] == 0
                and begin['started'] == finish['started'] and stamp(begin['time']) <= first
                and all(item['commit'] == PIN and item['sha256'] == start['freeze'] and
                        item['prediction'] == str(run36.FROZEN.relative_to(ROOT.parent)) for item in (begin, finish)),
                'unverified T36 worker')
    before, pool, after = start['clock']
    return dict(gpus=start['gpus'], started=start['started'], ended=end['ended'], prior_s=start['prior_s'],
                elapsed_s=elapsed, cumulative_s=elapsed, overlap=False, suite_s=round(window['suite_s'], 3),
                verified_at=publication['verified_at'], min_publication_lead_s=first + before - pool -
                stamp(publication['verified_at']), clock_bounds_s=[before - pool, after - pool],
                ptq=window['ptq'], missed_pool_samples=end['missed_pool_samples'], samples=window['samples'],
                mean_busy_pct=window['mean_busy_pct'], idle_pct=window['idle_pct'], rocm=start['rocm'])


def build(write):
    plan, _, labels, original, blind = plan36.forecast()
    evidence = parse(TRACE.read_bytes())
    receipt = validate(evidence, plan, original)
    ledger = reconcile(evidence)
    rows = plan36.changes(labels, original, evidence, blind)
    groups = {'all': rows, **{kind: [row for row in rows if row['kind'] == kind]
                              for kind in plan['contract']['secondary']}}
    require({key: len(group) for key, group in groups.items()} ==
            dict(all=plan['contract']['primary'], **plan['contract']['secondary']), 'incomplete drift sample')
    results = {key: plan36.summarize(group) for key, group in groups.items()}
    changes = run36.OUT / 'changes.jsonl'
    summary = run36.OUT / 'drift.json'
    publish(changes, b''.join(map(compact, rows)), write)
    measured = dict(first_pass=results, repeats=len(evidence['replicates']), fingerprint_changes=0,
                    original_start=original['start']['started'], original_end=original['end']['ended'],
                    fresh_window=receipt, ledger=ledger)
    publish(summary, encode(measured), write)
    record = {key: plan[key] for key in ('ops', 'nodes', 'edges', 'path', 'regime', 'invariant', 'structural_changes',
                                         'deployment', 'predicted_delta', 'contract')}
    files = {str(path.relative_to(ROOT)): sha(path.read_bytes()) for path in (TRACE, changes, summary, run36.FROZEN)}
    record.update(schema='attr11/t36/observed/1', measured_delta=measured, units='ln(T/S), new minus E107',
                  evidence=dict(**plan['evidence'], runner=PIN, artifact_sha256=files, guide='graph/attr11/t36/README.md'),
                  caveat='Exposed diagnostic only. Paired body intervals conditional on two windows, not time replicates.',
                  price_changes=[])
    publish(OBSERVED, encode(record), write)
    for key, result in results.items():
        print(key, result['n'], result['absolute'], result['signed'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    build(parser.parse_args().write)
