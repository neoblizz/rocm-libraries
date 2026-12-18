#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m ga3_10.clock_score [--ingest ghz1] [--write]. CPU replay."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from statistics import median

import numpy as np

from busyrate9 import gemm, meter
from ga3_10 import clock_read as reader
from ga3_10.clock_run import DATA, FROZEN, JOBS, SCHEMA
from ga3_10.frame import OUT
from graph_origami.evidence import ROOT, encode, parse, publish, require, sha, verified
from perfwave9 import trace, worker
from perfwave9.panel import compact


ARCHIVE = OUT / 'clock-dispatches.jsonl'
RECORD = ROOT / 'graph/edits/codex-ga3-10-clock.json'
SEED = 10035


def shard(inputs):
    directory, gpu, cases = inputs
    control = reader.calibrate(directory, gpu)
    rows = [reader.exposures(directory, case, gpu, job, control) for case, job in cases]
    completed = parse((directory / f'done-{gpu}.json').read_bytes())
    return str(gpu), dict(control, done=completed), rows


def ingest(folder, data):
    directory = folder / 'result'
    first, last = [parse((directory / (key + '.json')).read_bytes()) for key in ['start', 'end']]
    ledger = list(map(parse, (folder / 'ledger.jsonl').read_bytes().splitlines()))
    require((directory / 'pmc.yaml').read_text() == SCHEMA and first['mode'] == 'clock', 'not the registered CLI run')
    gpus = first['gpus']
    partitions = worker.partition(data['jobs'], gpus)
    tasks = [(directory, gpu, [(case, data['jobs'][case]) for release in sorted(partitions[gpu])
                               for case in partitions[gpu][release]]) for gpu in gpus]
    controls, pairs = {}, {}
    with ProcessPoolExecutor(4) as pool:
        for device, control, rows in pool.map(shard, tasks):
            controls[device] = control
            for row in rows:
                pairs[row['case']] = row
    require(pairs.keys() == data['jobs'].keys(), 'missing G pairs')
    telemetry = (directory / 'use.jsonl').read_bytes()
    utilization = [int(line.split()[gpu + 1]) for line in telemetry.splitlines() for gpu in gpus]
    receipt = dict(start=first, end=last, ledger=[item for item in ledger if item['kind'].startswith('timed-')],
                   controls=controls, ledger_sha256=worker.digest(folder / 'ledger.jsonl'), samples=sha(telemetry),
                   idle_pct=100 * utilization.count(0) / len(utilization), readings=len(utilization),
                   seconds=trace.stamp(last['ended']) - trace.stamp(first['time']))
    return compact(receipt) + b''.join(compact(pairs[case]) for case in data['order'])


def validate(receipt, rows, jobs, contract):
    first, end, controls = receipt['start'], receipt['end'], receipt['controls']
    gpus = first['gpus']
    require(first['mode'] == 'clock' and first['commit'] == reader.PIN and first['freeze'] == worker.digest(FROZEN)
            and first['rocm'] == '7.2.0' and set(map(str, gpus)) == controls.keys() and len(gpus) == len(controls)
            and end['status'] == [0] * len(gpus) and not any(first['use'][gpu] for gpu in gpus)
            and trace.stamp(end['ended']) < trace.stamp(contract['cutoff']) and first['jobs'] == len(rows)
            and [row['case'] for row in rows] == jobs['order'], 'wrong clock scope')
    trace.metadata([first['meta'], end['meta']])
    partitions = worker.partition(jobs['jobs'], gpus)
    for gpu in gpus:
        name = str(gpu)
        control = controls[name]
        begin, finish = [item for item in receipt['ledger'] if item['gpu'] == name]
        trace.metadata([begin['meta'], finish['meta'], control['done']['meta']])
        require(begin['kind'] == 'timed-start' and finish['kind'] == 'timed-exit' and finish['returncode'] == 0
                and begin['commit'] == finish['commit'] == reader.PIN and begin['started'] == finish['started']
                and begin['sha256'] == finish['sha256'] == first['freeze'], 'unverified clock worker')
        captures = {row['case']: row['receipt'] for row in rows if row['gpu'] == gpu}
        assigned = [case for release in sorted(partitions[gpu]) for case in partitions[gpu][release]]
        require(set(assigned) == captures.keys(), 'different shard')
        previous = first['time']
        for item in [control['receipt'], *(captures[case] for case in assigned)]:
            require(previous <= item['started'] < item['ended'] <= control['done']['time'] <= end['ended']
                    and item['gpu'] == gpu and not item['status'], 'invalid capture order')
            previous = item['ended']
        derived = ('surplus', 'direct_ghz', 'cu_units', 'positive', 'ghz', 'duty')
        inputs = [{key: value for key, value in item.items() if key not in derived} for item in control['records']]
        require(all(control[key] == value for key, value in reader.instrument(inputs).items()), 'control replay drift')


def paired(row, control, forecast):
    visits = row['visits']
    require(len(visits) == 12, 'incomplete clock pair')
    complete = []
    for block in range(6):
        items = visits[2 * block:2 * block + 2]
        require(''.join(item['arm'] for item in items) == ('TS' if block % 2 else 'ST'), 'unbalanced visits')
        for item in items:
            cost = forecast['arms'][item['arm']]
            require(item['block'] == block and item['groups'] == cost['groups'] and item['width'] == cost['width']
                    and item['end'] - item['start'] == item['duration_ns'] > 0, 'unbound visit')
            reasons = [] if control['supported'] else ['instrument']
            if reader.raw_ok(item):
                values = meter.rates(item, control['offsets'])
                require(all(item[key] == value for key, value in values.items()), 'derived clock drift')
                reasons.extend(gemm.classify(values, reader.FLOOR))
            else:
                reasons.append('waves' if sum(item['waves']) != item['groups'] * (item['width'] // 64) else 'counters')
            require(reasons == item['refusals'], 'counter gate drift')
        if not any(item['refusals'] for item in items):
            complete.append({item['arm']: item for item in items})
    observation = dict(case=row['case'], gpu=row['gpu'], cell=forecast['cell'], dtype=forecast['dtype'],
                       valid_pairs=len(complete), accepted=len(complete) >= 4, measured=None)
    if observation['accepted']:
        measured = {arm: {field: median(pair[arm][field] for pair in complete)
                          for field in ('ghz', 'raw_ghz', 'duty', 'scope')} for arm in 'ST'}
        observation.update(measured=measured, delta_pct=100 * (measured['T']['ghz'] / measured['S']['ghz'] - 1))
    return observation


def contrast(costs, indices, left, right):
    target, reference = costs[left], costs[right]
    def draws(values):
        return np.median(values[indices].reshape(len(indices), -1), axis=1, overwrite_input=True)
    interval = np.quantile(draws(target) - draws(reference), [.025, .975]).tolist()
    return dict(difference=float(np.median(target) - np.median(reference)), interval95=interval,
                upper_below_zero=interval[1] < 0)


def metrics(rows, forecast, field='ghz'):
    if not rows:
        return dict(bodies=0, status='unsupported')
    actual = np.array([[item['measured'][arm][field] for arm in 'ST'] for item in rows])
    split = np.array([[forecast[row['case']]['arms'][arm]['parts'] > 1 for arm in 'ST'] for row in rows])
    indices = np.random.default_rng(SEED).integers(len(rows), size=(10000, len(rows)))
    costs, summary = {}, {}
    for key in ('nominal', 'F0', 'Fp'):
        prices = np.array([[forecast[row['case']]['arms'][arm][key] for arm in 'ST'] for row in rows])
        costs[key] = np.abs(np.log(prices / actual))
        summary[key] = dict(median_abs_log=float(np.median(costs[key])), median_ghz=float(np.median(prices)),
                            change_pct=float(np.median(100 * (prices[:, 1] / prices[:, 0] - 1))))
    details = {}
    for name, mask in [('split', split), ('unsplit', ~split), ('S', (slice(None), 0)), ('T', (slice(None), 1))]:
        details[name] = dict(measured_ghz=float(np.median(actual[mask])),
                             distance_to_nominal=float(np.median(np.abs(actual[mask] / 2.1 - 1))),
                             errors={key: float(np.median(values[mask])) for key, values in costs.items()})
    return dict(bodies=len(rows), endpoints=2 * len(rows), methods=summary, strata=details,
                measured_ghz=float(np.median(actual)), change_pct=float(np.median(100 * (actual[:, 1] / actual[:, 0] - 1))),
                primary=contrast(costs, indices, 'Fp', 'nominal'), vs_F0=contrast(costs, indices, 'Fp', 'F0'),
                both_nominal=all(details[key]['distance_to_nominal'] <= .05 for key in 'ST'))


def score(raw, jobs):
    meta, *rows = map(parse, raw.splitlines())
    contract = parse(verified(FROZEN, reader.PIN))
    validate(meta, rows, jobs, contract)
    forecast = contract['predicted_delta']
    observations = [paired(row, meta['controls'][str(row['gpu'])], forecast[row['case']]) for row in rows]
    eligible = [row for row in observations if row['accepted']]
    reasons = Counter(reason for row in rows for visit in row['visits'] for reason in visit['refusals'])
    coverage = Counter(str(item['valid_pairs']) for item in observations)
    checks = {gpu: data['validation'] for gpu, data in meta['controls'].items()}
    exceptions = [dict(gpu=int(gpu), **item) for gpu, data in meta['controls'].items() for item in data['exceptions']]
    results = dict(overall=metrics(eligible, forecast), raw=metrics(eligible, forecast, 'raw_ghz'),
                   all_six=metrics([item for item in eligible if item['valid_pairs'] == 6], forecast),
                   exclude_gpu1=dict(decided='S20 after R24; exclude whole device, no replacement',
                                     **metrics([item for item in eligible if item['gpu'] != 1], forecast)),
                   per_cell={name: metrics([item for item in eligible if item['cell'] == name], forecast)
                             for name in sorted({item['cell'] for item in observations})},
                   per_dtype={name: metrics([item for item in eligible if item['dtype'] == name], forecast)
                              for name in sorted({item['dtype'] for item in observations})})
    tested = results['overall']
    decision = dict(passed=tested.get('primary', {}).get('upper_below_zero'), nominal=tested.get('both_nominal'),
                    deployment=False)
    return dict(schema='ga3-10/clock-measurement/1', status='exposed G counter check, no held-out latency or refit',
                **{key: contract[key] for key in ('regime', 'ops', 'nodes', 'edges', 'structural_changes', 'path',
                                                 'inference')},
                predicted_delta='graph/edits/codex-ga3-10-clock-forecast.json:predicted_delta',
                measured_delta=observations, tests=results, validation=checks, paired_blocks=coverage,
                control_exceptions=exceptions, dispatch_refusals=reasons, verdict=decision,
                evidence=dict(pin=reader.PIN, freeze=meta['start']['freeze'], source=ARCHIVE.relative_to(ROOT).as_posix(),
                              sha256=sha(raw), seconds=meta['seconds'], idle_pct=meta['idle_pct'],
                              metadata='first record: start,end,ledger,controls; other records: receipt,visits'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ingest')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    jobs = parse(verified(JOBS, reader.PIN))
    raw = ingest(DATA / args.ingest, jobs) if args.ingest else ARCHIVE.read_bytes()
    result = score(raw, jobs)
    publish(ARCHIVE, raw, args.write)
    publish(RECORD, encode(result), args.write)
    print(result['verdict'], result['paired_blocks'], result['dispatch_refusals'])
    print(result['tests']['overall'])
