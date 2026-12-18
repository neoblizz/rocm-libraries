#!/usr/bin/env python3
"""Usage: python3 -B tools/review10_profiler.py [campaign] (archive only; default ghzpilot2)."""

from collections import Counter
import csv
import gzip
from itertools import groupby
import json
from math import isclose, log
from pathlib import Path
from statistics import mean, median
import sys

import numpy as np

from review10_clock import FREEZE, PATH, blob, require, sha, verify
from review10_gate import opening
from review10_pool import metadata, stamp


def samples(directory):
    receipt = json.loads((directory / 'receipt.json').read_bytes())
    for key in ('stdout', 'pmc.gz'):
        require(sha((directory / key).read_bytes()) == receipt['hashes'][key], key)
    require(receipt['status'] == 0, 'profiler status')
    names = [f'PT_{kind}_{index}' for kind in 'GBW' for index in range(8)] + ['PT_DUTY']
    data = []
    with gzip.open(directory / 'pmc.gz', 'rt') as stream:
        for _, block in groupby(csv.DictReader(stream), key=lambda row: row['Dispatch_Id']):
            rows = list(block)
            first = rows[0]
            values = {item['Counter_Name']: float(item['Counter_Value']) for item in rows}
            require(len(rows) == 25 and values.keys() == set(names), 'missing or duplicate metric')
            duration = int(first['End_Timestamp']) - int(first['Start_Timestamp'])
            metrics = [values[name] for name in names]
            data.append(dict(duration=duration, grid=int(first['Grid_Size']), width=int(first['Workgroup_Size']),
                             kernel=first['Kernel_Id'], clocks=metrics[:8], busy=metrics[8:16],
                             waves=metrics[16:24], duty=metrics[-1]))
    return (directory / 'stdout').read_text().splitlines(), data


def rates(sample, offsets):
    corrected = [clock-offset for clock, offset in zip(sample['clocks'], offsets, strict=True)]
    cycles = mean(corrected)
    return cycles/sample['duration'], sample['duty']/(304*cycles), min(corrected), cycles


def calibration(folder):
    output, counters = samples(folder)
    require(output[0].endswith(' 100000 1') and output[-1] == 'END' and len(output) == 114, 'stamps')
    dominant, count = Counter(item['kernel'] for item in counters).most_common(1)[0]
    require(count == 112*34, 'control cadence')
    dispatches = [item for item in counters if item['kernel'] == dominant][33::34]
    offsets, tests, failures = [], [], []
    for index, (line, sample) in enumerate(zip(output[1:-1], dispatches, strict=True)):
        block, step = divmod(index, 16)
        groups = 76 * (1 + (block + step//4) % 4)
        fields = list(map(int, line.split()[1:]))
        counts, cycles, ticks = (fields[offset::3] for offset in range(3))
        require(line.startswith('STAMP ') and sample['grid'] == groups*256 and sum(counts) == groups and
                len(counts) == 8, 'control layout')
        if [4*count for count in counts] != sample['waves']:
            failures.append(('waves', index, sum(sample['waves']), groups*4))
        if index % 4 < 2:
            offsets.append([clock-sample['duration']*cycle/(10*tick) for clock, cycle, tick in
                            zip(sample['clocks'], cycles, ticks, strict=True)])
        if index % 4 == 3:
            tests.append((sample, groups, sum(cycles)/(10*sum(ticks))))
    correction = list(map(median, zip(*offsets, strict=True)))
    for fill in (76, 152, 228, 304):
        trials = [(rates(item, correction), truth) for item, groups, truth in tests if groups == fill]
        clock_error = median(abs(value/truth-1) for (value, *_), truth in trials)
        duty_error = median(abs(duty-fill/304) for (_, duty, *_), _ in trials)
        require(len(trials) == 7, fill)
        if max(clock_error, duty_error) > .05 or min(row[2] for row, _ in trials) <= 0:
            failures.append((fill, clock_error, duty_error))
    return correction, failures


def visits(directory, key, job, prediction, correction, refusals):
    output, counters = samples(directory)
    stream = iter(output)
    require(next(stream).startswith('DEVICE gfx942 304 ') and opening(stream, key, job) == job['gates'] and
            next(stream) == 'PAIR ST', key)
    dominant, count = Counter(item['kernel'] for item in counters).most_common(1)[0]
    require(count == 16+12*33, key)
    launches = [item for item in counters if item['kernel'] == dominant][16:]
    pairs = []
    for block in range(6):
        observed = {}
        for slot, arm in enumerate('TS' if block % 2 else 'ST'):
            line = next(stream).split()
            require(line[:-1] == f'CLOCK {block} {slot} {int(arm == "T")} {41+33*block} 0'.split(), key)
            endpoint = prediction['arms'][arm]
            offset = 33 * (block*2+slot)
            batch = launches[offset:offset+33]
            require(all(item['width'] == endpoint['width'] and item['grid'] == endpoint['width']*endpoint['groups']
                        for item in batch), key)
            item = batch[-1]
            clock, duty, minimum, cycles = rates(item, correction)
            checks = dict(waves=sum(item['waves']) == item['grid']/64, window=minimum > 0,
                          duration=cycles >= 262144, range=1.05 <= clock <= 2.31, duty=0 <= duty <= 1.05,
                          busy=all(0 <= active <= total for active, total in zip(item['busy'], item['clocks'], strict=True)))
            if all(checks.values()):
                observed[arm] = clock
            else:
                refusals.update(name for name, passed in checks.items() if not passed)
                refusals['visits'] += 1
        if len(observed) == 2:
            pairs.append(observed)
    require(list(stream) == ['CALLS S 206 0', 'CALLS T 206 0', 'END ' + key], key)
    return pairs


def inference(commands, forecasts, observations, minimum):
    errors = []
    for key in commands['order']:
        pairs = observations[key]
        if len(pairs) < minimum:
            continue
        endpoint = [median(pair[arm] for pair in pairs) for arm in 'ST']
        errors.append([[abs(log(forecasts[key]['arms'][arm][method]/measured))
                        for arm, measured in zip('ST', endpoint, strict=True)] for method in ('nominal', 'Fp', 'F0')])
    require(errors, 'no valid pairs')
    values = np.asarray(errors)
    points = np.median(values, axis=(0, 2))
    rng = np.random.default_rng(10035)
    samples = []
    for _ in range(40):
        indices = rng.integers(len(errors), size=(250, len(errors)))
        draws = np.median(values[indices], axis=(1, 3))
        samples.extend(draws[:, 1] - draws[:, 0])
    print('minimum', minimum, 'n', len(values), 'nominal/Fp/F0', points, 'gap', points[1]-points[0],
          np.percentile(samples, [2.5, 97.5]))


def published(order, observations, predictions, refusals):
    report = json.loads(blob('8c1892d16f4', 'graph/edits/codex-ga3-10-clock.json'))
    measured, assumed = [], []
    counts = report['dispatch_refusals']
    require(sum(counts.values()) == refusals['visits'] and all(count == refusals[key] for key, count in
            counts.items()), 'visit refusal counts')
    for key, row in zip(order, report['measured_delta'], strict=True):
        pairs = observations[key]
        require(key == row['case'] and len(pairs) == row['valid_pairs'] and row['accepted'] == (len(pairs) >= 4), key)
        if not row['accepted']:
            require(row['measured'] is None, key)
            continue
        rates = {arm: median(pair[arm] for pair in pairs) for arm in 'ST'}
        require(all(isclose(rates[arm], row['measured'][arm]['ghz'], rel_tol=1e-12) for arm in 'ST'), key)
        measured.append(100*(rates['T']/rates['S']-1))
        assumed.append(predictions[key]['delta_pct']['Fp'])
    print('median predicted vs measured clock change', median(assumed), median(measured))


def audit(campaign='ghzpilot2'):
    folder = Path.home() / 'pt-data/codex-ga3-10' / campaign
    commands, predictions = verify()
    result = folder / 'result'
    ledger = list(map(json.loads, (folder / 'ledger.jsonl').read_bytes().splitlines()))
    start = json.loads((result / 'start.json').read_bytes())
    metadata(start['meta'])
    digest = sha(blob(FREEZE, PATH))
    require(digest == start['freeze'] and start['jobs'] == 162, 'start seal')
    observations, excluded = {}, {}
    refusals = Counter()
    for gpu in start['gpus']:
        before, after = [item for item in ledger if item.get('gpu') == str(gpu)]
        for item in (before, after):
            metadata(item['meta'])
            require(item['sha256'] == digest and item['commit'] == start['commit'], 'worker seal')
        require(before['kind'] == 'timed-start' and after['kind'] == 'timed-exit' and after['returncode'] == 0, gpu)
        previous = stamp(before['time'])
        directories = sorted(result.glob(f'{gpu}-*/receipt.json'), key=lambda path: json.loads(path.read_bytes())['started'])
        for position, path in enumerate(directories):
            record = json.loads(path.read_bytes())
            require(previous <= stamp(record['started']) < stamp(record['ended']) <= stamp(after['time']), gpu)
            previous = stamp(record['ended'])
            key = record['case']
            if position == 0:
                require(key == 'control', gpu)
                correction, failures = calibration(path.parent)
                print(gpu, record['started'], 'control failures', failures)
            else:
                job = commands['jobs'][key]
                require(key not in observations and sha((job['command']+'\n').encode()) == record['input_sha256'], key)
                pairs = visits(path.parent, key, job, predictions[key], correction, refusals)
                observations[key] = [] if any(issue[0] != 'waves' for issue in failures) else pairs
                excluded[key] = [] if gpu == 1 else observations[key]
    if start['mode'] != 'pilot':
        require(observations.keys() == predictions.keys(), 'incomplete campaign')
        published(commands['order'], observations, predictions, refusals)
        print('refusals (overlap)', refusals, 'invalid blocks', 6*len(observations)-sum(map(len, observations.values())))
        for label, readings in [('D13 primary', observations), ('sensitivity, GPU 1 out', excluded)]:
            print(label, Counter(map(len, readings.values())))
            for minimum in (4, 6):
                inference(commands, predictions, readings, minimum)
    print(start['mode'], 'valid paired block counts', Counter(map(len, observations.values())))
    return predictions, observations


if __name__ == '__main__':
    audit(*sys.argv[1:])
