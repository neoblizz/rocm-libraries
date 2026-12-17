#!/usr/bin/env python3
"""Usage: PYTHONPATH=PEER_TOOLS:tools python3 -B -m busyrate9.precision PRECISION_FREEZE [--write]."""

import argparse
from statistics import median

from busyrate9 import attribution as initial, meter
from busyrate9.predict import compact
from graph_origami.evidence import encode, publish, require, sha


REFERENCE = 'f3cde9a86ad243ff8a650f9edad057c9767edb35d96d0711ebd71263e3d866e7'


def first():
    frozen, runs, _ = meter.archive('service', initial.PIN)
    samples = {}
    rows = initial.analyze(frozen, runs, samples)
    require(sha(b''.join(map(compact, rows))) == sha(initial.COMPONENTS.read_bytes()) == REFERENCE, 'R13 drift')
    return frozen, samples, rows


def registration(files):
    frozen, _, rows = first()
    require(files == frozen['files'], 'different precision replay program')
    selected = {row['case'] for row in rows if not row['precise']['joint']}
    require(len(selected) == 110, 'different precision screen')
    plan = frozen['design']
    subset = {key: row for key, row in plan['rows'].items() if key in selected}
    design = dict(plan, rows=subset, original=initial.PIN, original_results=REFERENCE, repetitions=2,
                  rule='Both contrasts on the same card for every body missing either 5us joint screen. '
                       'Pool with first for interval width only, report same-card replicate drift. '
                       'No trial removal. Original estimand, prices and full-panel estimates unchanged.')
    shards = {}
    for gpu, shard in frozen['shards'].items():
        batches = []
        for batch in shard:
            commands = [command for command in batch['commands'] if command.split()[0] in selected]
            if commands:
                batches.append(dict(batch, commands=commands))
        shards[gpu] = [dict(batch, id=f"{replica}-{batch['id']}")
                       for replica in range(design['repetitions']) for batch in batches]
    require(all(shards.values()), 'empty precision shard')
    return design, shards


def replay(pin):
    frozen, runs, receipt = meter.archive('precision', pin)
    design, shards = registration(frozen['files'])
    require(frozen['design'] == design and frozen['shards'] == shards, 'different repeat registration')
    base, samples, original = first()
    between = {}
    for replica in range(design['repetitions']):
        prefix = f'{replica}-'
        subset = {gpu: [batch for batch in shard if batch['id'].startswith(prefix)] for gpu, shard in shards.items()}
        inputs = [run for run in runs if run['id'].startswith(prefix)]
        measured = {}
        checks = initial.analyze(dict(frozen, shards=subset), inputs, measured)
        for row in checks:
            key = row['case'], row['pair']
            for arm, data in measured[key].items():
                for signal, values in data.items():
                    samples[key][arm][signal].extend(values)
            between.setdefault(key, []).append(row['budget_us'])
    merged = []
    for row in original:
        key = row['case'], row['pair']
        timings = {arm: {name: initial.interval(data) for name, data in arm_samples.items()}
                   for arm, arm_samples in samples[key].items()}
        for arm in key[1]:
            require(len(samples[key][arm]['full']) == (24 if key in between else 8), 'inconsistent pool')
        result = initial.decompose(*key, base['design']['rows'][key[0]], timings, design['resolution_us'])
        drifts = {}
        if key in between:
            for term in ('gap', 'main', 'post', 'measured_main', 'measured_post', 'unsplit', 'split'):
                points = [item[term] for item in [row['budget_us'], *between[key]]]
                drifts[term] = max(points) - min(points)
        merged.append(dict(result, across_runs_us=drifts))
    summary = {}
    for pair in ('AG', 'ST'):
        selected = [row for row in merged if row['pair'] == pair]
        intervals = [item['across_runs_us'] for item in selected if item['across_runs_us']]
        summary[pair] = dict(precision=initial.summarize(selected)['within_5us'], n=len(selected), repeats=len(intervals),
                             median_range_us={key: median(item[key] for item in intervals) for key in intervals[0]},
                             range_over_5us={key: sum(item[key] > 5 for item in intervals) for key in intervals[0]})
    require(len(between) == 220 and len(merged) == 302, 'different repeat roster')
    return dict(receipt=receipt, primary=REFERENCE, results=summary, rows_sha256=sha(b''.join(map(compact, merged)))), merged


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pin')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result, records = replay(args.pin)
    publish(meter.OUT / 'repeat.jsonl', b''.join(map(compact, records)), args.write)
    publish(meter.OUT / 'precision-result.json', encode(result), args.write)
    print(result)
