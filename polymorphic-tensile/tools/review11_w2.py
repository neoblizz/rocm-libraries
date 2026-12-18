#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_w2.py BURST_REV w-ea2 w-sq w-size (local mirror only)."""

from collections import Counter, defaultdict
import csv
import gzip
import json
from pathlib import Path
import sys

from review9_clock import blob, require, sha


def table(folder, name):
    with gzip.open(folder / ('run_' + name + '.csv.gz'), 'rt', newline='') as stream:
        return list(csv.DictReader(stream, strict=True))


def replay(folder, capture, case):
    for name, digest in capture['files'].items():
        require(sha((folder.parent / name).read_bytes()) == digest, 'capture changed')
    calls = table(folder, 'hip_api_trace')
    api = {item['Correlation_Id']: item for item in calls}
    traces = table(folder, 'kernel_trace')
    kernels = {int(item['Dispatch_Id']): item for item in traces}
    require(len(calls) == len(api) and len(traces) == len(kernels) == 1523, 'duplicate trace')
    metrics = set(capture['metrics'])
    values = defaultdict(dict)
    for row in table(folder, 'counter_collection'):
        index = int(row['Dispatch_Id'])
        trace = kernels[index]
        call = api[trace['Correlation_Id']]
        require(all(row[field] == trace[field] for field in ('Correlation_Id', 'Agent_Id', 'Kernel_Id', 'Queue_Id',
                    'Start_Timestamp', 'End_Timestamp')) and row['Thread_Id'] == call['Thread_Id'] and
                row['Process_Id'] == call['Process_Id'] == str(capture['pid']), 'counter join')
        require(row['Grid_Size'] == trace['Grid_Size_X'] and row['Workgroup_Size'] == trace['Workgroup_Size_X'] and
                all(trace[f'{kind}_Size_{axis}'] == '1' for kind in ('Grid', 'Workgroup') for axis in 'YZ'), 'grid')
        value = float(row['Counter_Value'])
        name = row['Counter_Name']
        require(name not in values[index] and value.is_integer() and value >= 0, 'invalid event')
        values[index][name] = int(value)
    encoded = bytearray()
    nonzero = Counter(dict.fromkeys(metrics, 0))
    launch = 'hipExtModuleLaunchKernel'
    expected = ['hipMemset'] * 3 + ['hipMemsetAsync', launch] * 760
    for index, function in enumerate(expected, 1):
        trace = kernels[index]
        counts = values[index]
        require(api[trace['Correlation_Id']]['Function'] == function and counts.keys() == metrics, 'dispatch order')
        if function != launch:
            continue
        threads = case['threads'] * case['grid']
        require(int(trace['Grid_Size_X']) == threads and int(trace['Workgroup_Size_X']) == case['threads'], 'pilot')
        if 'SQ_WAVES' in metrics:
            require(32 * counts['SQ_WAVES'] == threads, 'wave mismatch')
        nonzero.update(key for key, value in counts.items() if value)
        payload = dict(ordinal=(index - 3) // 2, counters=counts)
        encoded.extend((json.dumps(payload, sort_keys=True) + '\n').encode())
    return dict(dispatches=760, nonzero=dict(nonzero), sha256=sha(encoded))


def audit(revision, tag):
    pilot = json.loads(blob('3a1b9fb43ac', 'graph/cpu11/w-pilot.json'))
    path = 'graph/burst11/' + tag + '-audit.json'
    raw = blob(revision, path)
    report = json.loads(raw)
    run = report['run']
    folder = Path.home() / 'pt-data/codex-burst11/jobs' / tag / 'out'
    prior = run['prior']
    freeze = prior['prediction'].removeprefix('polymorphic-tensile/')
    require(run['tag'] == tag and all(sha(blob(pin, freeze)) == prior['sha256']
                                     for pin in (revision, prior['commit'])), 'command freeze')
    ledger = 'orchestration/ledger/ledger.jsonl'
    events = (folder / ledger).read_bytes().splitlines()
    require(len(events) == 2 and all(blob(revision, ledger).splitlines().count(event) == 1 for event in events),
            'counter ledger')
    for name, digest in run['hashes'].items():
        require(sha((folder / name).read_bytes()) == digest, 'run changed')
    coverage = {}
    totals = Counter()
    failures = []
    for phase in ('counter_first', 'counter_repeat'):
        for case in pilot['cases']:
            key = phase + '/' + case['id']
            payload = (folder / (key + '.json')).read_bytes()
            capture = json.loads(payload)
            require(sha(payload) == run['processes'][key] and capture['phase'] == phase and
                    capture['case'] == case['id'] and capture['returncode'] == 0, 'process binding')
            coverage[key] = replay(folder / key, capture, case)
            counts = coverage[key]['nonzero']
            totals.update(counts)
            if not all(counts.values()):
                failures.append(key + ': silent event')
    require(coverage == report['coverage'] and failures == report['failures'] and
            report['admitted'] == (not failures), 'audit discrepancy')
    print(tag, sha(raw)[:12], 'processes', len(coverage), 'nonzero GEMMs', dict(totals), 'refusals', len(failures))


if __name__ == '__main__':
    for group in sys.argv[2:]:
        audit(sys.argv[1], group)
