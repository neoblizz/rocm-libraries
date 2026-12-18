#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.attribution RUN_ID [RUN_ID ...] [--write] (CPU)."""

import argparse
from collections import Counter, defaultdict
from itertools import groupby
from math import isfinite
from statistics import median, quantiles

from add11 import capture, reader
from busyrate9 import meter
from graph_origami.evidence import ROOT, parse, publish, require, sha, verified
from perfwave9 import trace
from perfwave9.panel import compact


PIN = capture.ORIGINAL
REPORT = ROOT / 'graph/edits/codex-add11-traffic.json'
CASES = capture.OUT / 'traffic-observed.jsonl'
FIELDS = [*capture.METRICS[1:], *capture.EA, 'duration_ns']
READ, WRITE = [FIELDS.index('TCP_TCC_' + key + '_REQ_sum') for key in ('READ', 'WRITE')]


def summary(values):
    if not values:
        return None
    cuts = quantiles(values, n=10, method='inclusive') if len(values) > 1 else values * 9
    return [cuts[0], median(values), cuts[-1]]


def finish(lines):
    trace.expect(lines, 'END')
    require(next(lines, None) is None, 'trailing control text')


def control(directory, gpu, metrics):
    launch_sha, lines, _ = reader.read_case(directory, gpu, 'launch', None, [])
    floor = []
    for index in range(9):
        *header, value = next(lines).split()
        require(header == ['LAUNCH', str(index), '48'] and 0 < float(value) < 1e6, 'launch control')
        floor.append(float(value))
    finish(lines)
    copy_sha, lines, rows = reader.read_case(directory, gpu, 'copy', None, metrics)
    runs = [list(group) for _, group in groupby(rows, lambda item: (item['kernel'], reader.geometry(item)))]
    copies = iter([run for run in runs if len(run) == 8])
    controls, roles = [], {}
    for size in (1 << 20, 16 << 20):
        for width in (4, 16):
            groups = size // (width * 256)
            trace.expect(lines, f'COPY {size} {width} {groups} 8')
            visits = next(copies)
            meter.validate_order(visits)
            require(all(reader.geometry(item) == (groups, 256) and roles.setdefault(width, item['kernel']) ==
                        item['kernel'] for item in visits), 'copy geometry')
            good = [item['counts'][1:] for item in visits if reader.valid_waves(item)]
            require(len(good) >= 6 and all(row[READ] > 0 and row[WRITE] > 0 for row in good), 'copy instrumentation')
            counts = list(map(median, zip(*good, strict=True)))
            controls.append(dict(size=size, width=width, valid=len(good), counts=counts,
                                 bytes_per_request=[size / counts[column] for column in (READ, WRITE)]))
    finish(lines)
    require(next(copies, None) is None and len(set(roles.values())) == 2, 'unexpected copy dispatch')
    factors = list(zip(*(item['bytes_per_request'] for item in controls), strict=True))
    scale = [median(values) for values in factors]
    stable = [all(abs(value / center - 1) <= .05 for value in values)
              for values, center in zip(factors, scale, strict=True)]
    return dict(launch=launch_sha, copy=copy_sha, launch_us=floor, copy_controls=controls, scale=scale, stable=stable,
                metrics=metrics)


def read_row(directory, gpu, case, job, forecast, calibration):
    digest, lines, rows = reader.read_case(directory, gpu, case, job, calibration['metrics'])
    grids = reader.witness(lines, job)
    require(grids == {arm: [(item['groups'], item['width']) for item in value['launches']]
                      for arm, value in forecast['arms'].items()}, 'forecast not bound to dispatch')
    visits, refused = reader.visits(lines, rows, case, grids)
    endpoints = {arm: list(map(median, zip(*(visit[arm] for visit in visits), strict=True))) for arm in visits[0]}
    difference = [list(map(lambda after, before: after - before, visit['T'], visit['S'])) for visit in visits]
    delta = list(map(median, zip(*difference, strict=True)))
    post = forecast['delta']['post']
    require(bool(post) == ('Tp' in endpoints), 'post attribution')

    def requests(visit, diff):
        return [visit['Tp'][READ], visit['T'][WRITE]] if post else [diff[READ], diff[WRITE]]

    pairs = [requests(visit, diff) for visit, diff in zip(visits, difference, strict=True)]
    movement = list(map(median, zip(*pairs, strict=True)))
    scales, stable = calibration['scale'], calibration['stable']
    equivalent = [value * factor if ok and not refused else None
                  for value, factor, ok in zip(movement, scales, stable, strict=True)]
    fabric = None
    if calibration['metrics'] == capture.METRICS:
        for vector in [*endpoints.values(), delta]:
            vector[-1:-1] = [None, None]
    else:
        fabric = [median(diff[index] + (visit['Tp'][index] if post else 0)
                         for visit, diff in zip(visits, difference, strict=True)) for index in (-3, -2)]
    return dict(case=case, gpu=gpu, receipt=digest, invalid=refused, endpoints=endpoints, main_delta=delta,
                partial_requests=pairs, partial_bytes=equivalent, post=post, fabric_requests=fabric)


def aggregate(keys, rows, predictions):
    keep = [key for key in keys if not rows[key]['invalid']]
    result = dict(n=len(keys), valid=len(keep), post=sum(rows[key]['post'] for key in keys))
    for column, name in enumerate(('read', 'write')):
        measured = {key: rows[key]['partial_bytes'][column] for key in keep if rows[key]['partial_bytes'][column] is not None}
        estimates = {key: predictions[key]['delta']['write_main'] for key in measured}
        allocated = {key: predictions[key]['arms']['T']['workspace'] for key in measured}
        ratios = [value / estimates[key] for key, value in measured.items()]
        rival = [value / allocated[key] for key, value in measured.items()]
        fabric = {key: rows[key]['fabric_requests'][column] for key in keep if rows[key]['fabric_requests'] is not None}
        result[name] = dict(n=len(measured), negative=sum(value < 0 for value in measured.values()),
                            requests=summary([median(pair[column] for pair in rows[key]['partial_requests']) for key in keep]),
                            logical=summary(ratios), reserved=summary(rival),
                            within10=sum(abs(value - 1) <= .1 for value in ratios),
                            absolute_error=summary([abs(value - 1) for value in ratios]),
                            ea_n=len(fabric), ea_positive=sum(value > 0 for value in fabric.values()),
                            ea_per_64B=summary([64 * value / predictions[key]['delta']['write_main']
                                                for key, value in fabric.items()]))
    post = [rows[key] for key in keep if rows[key]['post']]
    result['post_ns'] = summary([row['endpoints']['Tp'][-1] for row in post])
    result['post_to_s_writes'] = summary([row['endpoints']['Tp'][WRITE] / row['endpoints']['S'][WRITE]
                                         for row in post if row['endpoints']['S'][WRITE]])
    result['main_read_fraction'] = summary([row['main_delta'][READ] / row['endpoints']['S'][READ]
                                           for row in post if row['endpoints']['S'][READ]])
    return result


def run(names, write=False):
    raw = verified(capture.FROZEN, PIN)
    forecast = parse(raw)
    predictions = forecast['predicted_delta']
    source = verified(capture.JOBS, PIN)
    require(sha(source) == forecast['jobs_sha256'], 'unbound jobs')
    jobs = parse(source)['jobs']
    parts, chunks, rows = capture.batches(predictions), {}, {}
    for name in names:
        directory = capture.DATA / name / 'result'
        mode = parse((directory / 'start.json').read_bytes())['mode']
        require(mode in parts and mode not in chunks, 'duplicate run')
        info, devices = reader.audit(directory, capture.FROZEN, jobs, mode, parts[mode], 'add11-' + mode, PIN)
        if mode == 'pilot':
            require(info['start']['commit'] == PIN, 'different pilot')
            metrics = capture.METRICS
        else:
            require(parse(verified(capture.SUPPLEMENT, info['start']['commit'])) == capture.supplement(), 'EA seal')
            metrics = capture.METRICS + capture.EA
        controls = {gpu: control(directory, gpu, metrics) for gpu in info['start']['gpus']}
        chunks[mode] = dict(run=name, metadata=info, controls=controls)
        for case in parts[mode]:
            gpu = devices[case]
            rows[case] = read_row(directory, gpu, case, jobs[case], predictions[case], controls[gpu])
        print(mode, len(devices), 'seconds', round(info['elapsed_s'], 1), 'wave refusals',
              sum(bool(rows[case]['invalid']) for case in devices), 'scales',
              Counter(tuple(map(round, item['scale'])) for item in controls.values()), flush=True)
    if not write and rows.keys() != predictions.keys():
        return
    require(rows.keys() == predictions.keys() == jobs.keys() and chunks.keys() == parts.keys(), 'partial census')
    data = b''.join(compact(rows[key]) for key in sorted(rows))
    populations = defaultdict(list)
    for key, item in predictions.items():
        fields = item['stratum'].split('/')
        for group in ('all', fields[1], '/'.join(fields[1:3]), '/'.join(fields[:2]), item['stratum'],
                      fields[1] + '/' + fields[3], fields[1] + '/' + fields[4]):
            populations[group].append(key)
    groups = {group: aggregate(keys, rows, predictions) for group, keys in sorted(populations.items())}
    launch = [median(item['launch_us']) for chunk in chunks.values() for item in chunk['controls'].values()]
    require(all(isfinite(value) and value > 0 for value in launch), 'launch control')
    record = {key: forecast[key] for key in ('regime', 'ops', 'nodes', 'edges', 'path', 'structural_changes')}
    record.update(schema='add11/traffic-result/1', deployment=False, predicted_delta=dict(commit=PIN, sha256=sha(raw),
                  record=capture.FROZEN.name), measured_delta=dict(launch_us=summary(launch), groups=groups),
                  evidence=dict(rows=CASES.relative_to(ROOT).as_posix(), sha256=sha(data), runs=chunks, columns=FIELDS,
                                method='tools/add11/reader.py:visits; tools/add11/attribution.py:control,read_row,aggregate'),
                  units='p10/median/p90; equivalent TCP→TCC bytes, read then write. EA requests per 64 live bytes, '
                        'T (including post) minus S. Not address-filtered or HBM.',
                  caveat='GA3 signed main read difference includes input movement. Reject pair if a sampled wave count fails.')
    publish(CASES, data, write)
    publish(REPORT, compact(record), write)
    for group in ('GA2', 'GA3'):
        print(group, groups[group])
    print('launch_us', summary(launch))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs', nargs='+')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    run(args.runs, args.write)
