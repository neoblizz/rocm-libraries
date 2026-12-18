#!/usr/bin/env python3
"""Usage: tools/attr11/cpu.sh python3 -B -m attr11.plan36 [--write]. Pin E107's unprofiled jobs."""

import argparse
from collections import Counter

import numpy as np

from attr11 import budget27, budget34, diagnostics, released, run36, score27, suite27
from eval10 import report
from graph_origami.evidence import ROOT, encode, git, parse, publish, require, sha, unique, verified
from perfwave9 import trace, worker
from perfwave9.panel import compact
from perfwave9.score import log_ratio, measure


CONTRACT = 'bee5247380a24d606fe86a79e7f6ba578b78d03e'
ORIGINAL = '2af180a35dc9d1374defc2a1f49c41e512c9b7b3'
TRACE = '24ae095c75804eab4af221ef389d1aa3af6abdf80f28afcafa04d324433ab1a6'
CONTROLLER = ('tools/attr11/queue.sh', 'tools/attr11/headroom.sh', 'tools/attr11/plan36.py',
              'tools/attr11/diagnostics.py', 'tools/eval10/gate.py', 'tools/eval10/audit.py',
              'tools/eval10/report.py', 'tools/perfwave9/trace.py', 'tools/perfwave9/score.py',
              'tools/perfwave9/protocol.py', 'tools/splitx/score.py', 'tools/graph_origami/score.py')


def summarize(rows):
    changes = np.array([row['change'] for row in rows], dtype=float)
    require(rows and np.isfinite(changes).all(), 'missing drift')
    values = np.column_stack((np.abs(changes), changes))
    samples = np.concatenate([np.median(values[draw], axis=1) for draw in diagnostics.draws(rows)])
    result = dict(n=len(rows), cases_sha256=diagnostics.support(rows))
    for index, field in enumerate(('absolute', 'signed')):
        result[field] = dict(median=float(np.median(values[:, index])), **diagnostics.interval(samples[:, index]))
        require(result[field]['draws'] == diagnostics.DRAWS, 'incomplete drift draws')
    return result


def changes(labels, original, fresh, blind):
    require(fresh['device'] == original['device'] == blind['device'] and
            fresh['batches'].keys() == original['batches'].keys() and
            fresh['rows'].keys() == original['rows'].keys() == labels.keys() and
            fresh['replicates'].keys() == original['replicates'].keys(), 'window support changed')
    report.check_gates(fresh, blind)
    result = []
    for run in ('rows', 'replicates'):
        for case in sorted(fresh[run]):
            first, second = original[run][case], fresh[run][case]
            require(all(first[key] == second[key] for key in ('gpu', 'batch', 'gates')) and
                    second['pairs'].keys() == {'ST'}, 'different GPU, batch, gate or contrast')
            value = measure(second['pairs']['ST'])['observed']
            if run == 'rows':
                old = labels[case]['first']['observed']
                result.append(dict(case=case, kind=labels[case]['kind'], gpu=second['gpu'],
                                   change=log_ratio(value) - log_ratio(old)))
    return result


def launches(case, job, packets):
    identity, arms, pairs = trace.decode(job['command'])
    require(identity == case and pairs == ['ST'] and arms.keys() == packets.keys() == {'S', 'T'} and
            sha(compact(packets)) == job['packets_sha256'], 'wrong packet pair')
    for arm, budget in zip('ST', (256 * 2**20, 0), strict=True):
        spec = packets[arm]
        expected = [f"PACK {arm} {index} {item['symbol']} {item['sha']} {item['groups']} {item['width']}"
                    for index, item in enumerate(spec['launches'])]
        require(spec['gsu'] == 0 and spec['uid'] == job['uid'] and spec['budget'] == budget and
                arms[arm][1:] == (str(spec['workspace']), expected, 3), 'serialized launch drift')


def census(config, frame, labels, packets, original, blind):
    jobs = config['jobs']
    rows = unique((row['id'], row) for row in frame['rows'])
    require(frame['cohort'] == 'L15' and rows.keys() == jobs.keys() == labels.keys() == blind['rows'].keys()
            and len({row['body'] for row in rows.values()}) == 256 and original['device'] == blind['device']
            and config['replicate'] == frame['replicate'] == sorted(original['replicates']) and
            Counter(jobs[case]['kind'] for case in config['replicate']) == {'parallel': 17, 'tree': 9}, 'wrong panel')
    report.check_gates(original, blind)
    shards = worker.partition(jobs, run36.GPUS)
    assigned = unique((case, gpu) for gpu, shard in shards.items() for cases in shard.values() for case in cases)
    require(Counter(assigned.values()) == {gpu: 32 for gpu in run36.GPUS}, 'first pass balance')
    result = []
    for case in sorted(jobs):
        job, label, row = jobs[case], labels[case], rows[case]
        launches(case, job, packets[case])
        first = original['rows'][case]
        repeat = original['replicates'].get(case)
        require(all(job[key] == label[key] == row[key] for key in ('body', 'uid', 'symbol', 'problem', 'kind'))
                and sha(job['command'].encode()) == row['command_sha256'] and label['gsu'] == [0, 0]
                and label['gpu'] == first['gpu'] == assigned[case] and measure(first['pairs']['ST']) == label['first']
                and (measure(repeat['pairs']['ST']) if repeat else None) == label['repeat'], 'E107 identity or timing')
        result.append(dict(case=case, body=job['body'], kind=job['kind'], gpu=assigned[case], batch=first['batch'],
                           repeat_batch=repeat['batch'] if repeat else None, command_sha256=row['command_sha256'],
                           packets_sha256=job['packets_sha256']))
    return result


def forecast():
    raw = verified(suite27.FROZEN, budget27.FORECAST_PIN)
    plan = parse(raw)
    labels, prices, packets = score27.observations(plan)
    tables = {}
    for key in suite27.PANELS:
        score27.endpoints(key, plan, labels, prices, packets)
        tables[key] = {name: plan['predicted_delta'][key][name] for name in ('kind', 'bodies', 'path', 'sha256')}
    jobs = score27.prior_file(plan, 'jobs.json')
    config = parse(jobs)
    frame, blind, commitment = (parse(score27.prior_file(plan, name + '.json')) for name in ('plan', 'gate', 'commitment'))
    original_raw = released.read_at(suite27.REVEAL, 'graph/eval11/l15-trace.json')
    original = parse(original_raw)
    start = original['start']
    hashes = dict(plan['evidence']['hashes'], **{'trace.json': TRACE})
    require(sha(original_raw) == TRACE and start['commit'] == commitment['timing_revision'] == ORIGINAL
            and commitment['labels_sha256'] == hashes['labels.jsonl'] and start['jobs_sha256'] == sha(jobs)
            and start['freeze'] == commitment['receipt_sha256'] == hashes['release.json']
            and config['plan_sha256'] == hashes['plan.json'] and config['packets_sha256'] == hashes['packets.json']
            and start['jobs'] == len(original['rows']) == 256 and start['gpus'] == run36.GPUS, 'E107 binding')
    trace.metadata([start['before'], original['end']['after']])
    bodies = census(config, frame, labels, packets, original, blind)
    git('merge-base', '--is-ancestor', CONTRACT, 'HEAD')
    for name in ('orchestration/bin/ptq', 'orchestration/ptpool.sh', 'tools/perfwave9/worker.py',
                 'tools/eval10/audit.py', 'tools/eval10/report.py', 'tools/perfwave9/trace.py',
                 'tools/perfwave9/score.py', 'tools/perfwave9/protocol.py', 'tools/splitx/score.py'):
        verified(name, ORIGINAL)
    record = {key: plan[key] for key in ('ops', 'nodes', 'edges', 'regime', 'invariant', 'path', 'caveat')}
    record.update(schema='attr11/t36/forecast/1', experiment=run36.TAG, status='exposed repeatability only',
                  deployment=False, structural_changes=[], measured_delta=None, bodies=bodies,
                  predicted_delta=dict(commit=budget27.FORECAST_PIN, forecast_sha256=sha(raw), tables=tables,
                                       field='delta_pct.F0 unchanged; no window input', between_window_log_change=0),
                  contract=dict(revision=CONTRACT, section='notes/codex-attr11.md:T36', primary=256,
                                secondary=dict(parallel=168, tree=88), repeats='26 controls only',
                                estimand='first passes only: median abs(d), median d; d = new minus E107 ln(T/S)',
                                draws=diagnostics.DRAWS, seed=diagnostics.SEED,
                                bootstrap='paired bodies in case order, reset per set, linear 2.5/97.5 percentiles'),
                  budget=dict(mode=run36.MODE, gpus=run36.GPUS, attempts=1, last_start_exclusive=budget34.CUTOFF.isoformat(),
                              stop=budget34.STOP.isoformat(), timeout_s=275,
                              rule='0 < elapsed < 300 s; no overlap, prior <= 300 s; final <= 600 s; no retry'),
                  evidence=dict(reveal=suite27.REVEAL, original=ORIGINAL, hashes=hashes),
                  staged={name: sha((ROOT / name).read_bytes()) for name in run36.STAGED},
                  controller={name: sha((ROOT / name).read_bytes()) for name in CONTROLLER})
    return record, jobs, labels, original, blind


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    record, jobs, *_ = forecast()
    if args.write:
        run36.DATA.mkdir(exist_ok=True)
        with run36.JOBS.open('xb') as stream:
            stream.write(jobs)
    publish(run36.FROZEN, encode(record), args.write)
