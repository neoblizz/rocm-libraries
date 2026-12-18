#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.traffic [--write] (masked CPU; exposed E/F/G/L/L2 only)."""

import argparse
from collections import Counter, defaultdict
from statistics import median

from add11 import capture
from add11.adopt import BASE
from eval10 import panel
from graph_origami.evidence import parse, publish, require, sha, unique, verified
from perfwave9 import protocol, schedule
from perfwave9.panel import compact


PANELS = ('E', 'F', 'G', 'L', 'L2')
SELECTOR = 'add11:traffic:'


def population(name):
    frame = panel.plan(name)
    files = {key: verified(panel.OUT / f'{name.lower()}-{key}', BASE) for key in ('packets.tsv', 'jobs.json', 'gate.json')}
    jobs, gates = parse(files['jobs.json']), parse(files['gate.json'])
    require(jobs['plan_sha256'] == panel.plan_digest(frame) and jobs['build']['packets_sha256'] == sha(files['packets.tsv'])
            and gates['run']['jobs_sha256'] == sha(files['jobs.json']) and not any(gates['run']['codes']), 'unbound gate')
    images = protocol.bind(frame, files['packets.tsv'].decode('ascii'), resolve=panel.strict)
    observed = verified(f'graph/ga3-10/{name.lower()}-observed.jsonl', BASE)
    labels = unique((item['case'], item) for item in map(parse, observed.splitlines()))
    require(images.keys() == gates['rows'].keys() == jobs['jobs'].keys() == labels.keys(), 'different rosters')
    for row in frame['rows']:
        case = row['id']
        arms, witness, job = images[case], gates['rows'][case], jobs['jobs'][case]
        require(labels[case]['body'] == row['body'] and labels[case]['uid'] == row['uid']
                and not witness['failed'] and not witness['pairs'] and set(witness['gates']) == {'S', 'T'}
                and all(len(values) == 4 and all(code == 8 for code, _ in values) for values in witness['gates'].values())
                and job['command'] == schedule.command(row, arms, ['ST'], strided=name in ('F', 'L', 'L2'))
                and job['release'] == row['release'], 'changed packet, command or checks')
        command = schedule.command(row, arms, ['ST'], strided=True)
        yield row, arms, dict(job, command=command, gates=witness['gates']), labels[case]


def payload(ga, parts, elements):
    require(ga in (2, 3) and parts in (1, 2) and elements > 0, 'unsupported partial path')
    planes = (parts - int(ga == 3)) if parts > 1 else 0
    size = 4 * elements * planes
    helper = ga == 2 and parts > 1
    return dict(write_main=size, read_main=0 if helper else size, read_post=size if helper else 0, post=int(helper))


def prediction(name, row, arms, label):
    cell, ga = row['cell'], row['ga']
    elements = cell['M'] * cell['N'] * cell['batch']
    endpoints = {}
    for arm in 'ST':
        item = arms[arm]
        main, *post = item['launches']
        parts = main['raw'][1] & 0x3fff
        require(parts == item['gsu'] and item['mode'] == 1 and item['mask'] == 3 and item['effective'] == 0
                and main['raw'][4:7] == [cell['M'], cell['N'], cell['batch']]
                and main['groups'] == parts * row['tiles'], 'not a protected GSU packet')
        predicted = payload(ga, parts, elements)
        require(len(post) == predicted['post'], 'helper count vs GA')
        endpoints[arm] = dict(parts=parts, workspace=main['space'], launches=[
            dict(groups=launch['groups'], width=launch['width'], packet=launch['sha']) for launch in item['launches']],
            **predicted)
    require([endpoints[arm]['workspace'] for arm in 'ST'] == label['workspace_bytes'], 'allocation mismatch')
    delta = {key: endpoints['T'][key] - endpoints['S'][key] for key in ('write_main', 'read_main', 'read_post', 'post')}
    return dict(panel=name, ga=ga, uid=row['uid'], body=row['body'], batch=cell['batch'], elements=elements,
                output_bytes=elements * (4 if row['out'] == 'f32' else 2), arms=endpoints, delta=delta,
                prior_pct=label['delta_pct']['Fp' if ga == 3 else ('F2+M' if name == 'F' else 'F2+GA3')])


def stratum(name, row, arms, label):
    size = arms['T']['launches'][0]['space']
    time_bin = sum(label['median_us'][0] >= limit for limit in (30, 150))
    space_bin = sum(size >= limit << 20 for limit in (4, 32))
    batch = 'multiple' if row['cell']['batch'] > 1 else 'single'
    return f"{name}/GA{row['ga']}/{batch}/time{time_bin}/space{space_bin}"


def sample():
    bins = defaultdict(list)
    for name in PANELS:
        for row, arms, job, label in population(name):
            if (row['natural'], row['parts']) == (1, 2):
                key = stratum(name, row, arms, label)
                token = sha((SELECTOR + row['uid']).encode())
                bins[key].append((token, row['id'], job, prediction(name, row, arms, label)))
    counts = {key: len(values) for key, values in bins.items()}
    jobs, forecasts = {}, {}
    for key in sorted(bins):
        for token, case, job, price in sorted(bins[key]):
            require(case not in jobs, 'duplicate exposed case')
            jobs[case] = job
            forecasts[case] = dict(price, stratum=key, hash=token)
    require(sum(counts.values()) == len(jobs) == 2648
            and len({value['body'] for value in forecasts.values()}) == len(jobs)
            and len({value['uid'] for value in forecasts.values()}) == len(jobs), 'different stratified exposure')
    for mode, cases in capture.batches(forecasts).items():
        for case in cases:
            forecasts[case]['chunk'] = mode
    return counts, jobs, forecasts


def binaries():
    data = capture.DATA
    records = unique((path, digest) for digest, path in
                     (line.split() for line in (data / 'build1.log').read_text().splitlines()))
    require(len(records) == 8 and all(records[key] == sha((capture.PROGRAM / key).read_bytes())
            for key in ('probe.cpp', 'control.cpp')) and records['/opt/rocm/share/rocprofiler-sdk/counter_defs.yaml']
            == sha((data / 'counter_defs.yaml').read_bytes()), 'unexpected capture source or counters')
    return records


def run_inputs(jobs, built):
    build = parse(verified(panel.OUT / 'l2-jobs.json', BASE))['build']
    require(build['probe_inputs'] and build['hip'] == built['/opt/rocm/lib/libamdhip64.so'], 'different ROCm build')
    for name in PANELS:
        prior = parse(verified(panel.OUT / f'{name.lower()}-jobs.json', BASE))['build']
        require(all(build['releases'][key] == images for key, images in prior['releases'].items())
                and prior['libraries'] == build['libraries'] and prior['hip'] == build['hip'], 'image drift')
    return dict(build=dict(build, probe_source=built['probe.cpp'], probe=built['probe']), order=list(jobs), jobs=jobs)


def freeze(write):
    counts, jobs, predictions = sample()
    built = binaries()
    runs = run_inputs(jobs, built)
    if write:
        capture.OUT.mkdir(exist_ok=True)
    publish(capture.JOBS, compact(runs), write)
    profiles = parse(verified('graph/busyrate9/stream.json', BASE))['stream_us']
    expectation = median(level['control']['median'] for level in profiles)
    record = dict(schema='add11/traffic/1', regime='gfx942 750 W static USO1 E/F/G/L/L2 1->2; exposed calibration only',
                  ops=['set(GlobalSplitU=2) on S; attribute workspace traffic and post launch'], structural_changes=[],
                  nodes=['GlobalSplitU', 'GRID_FILL', 'REDUCTION_TRAFFIC', 'EXTRA_LAUNCH', 'TIME'],
                  edges=['perf:SummationSplit->REDUCTION_TRAFFIC', 'perf:REDUCTION_TRAFFIC->TIME', 'perf:EXTRA_LAUNCH->TIME'],
                  path='GA3 fixed-last: g-1; GA2: g planes + POSTGSU -> FP32 payload per live element -> TIME',
                  predicted_delta=predictions, measured_delta=None, deployment=False, eligible=counts,
                  sample='census; by panel/GA/batch/S us (30,150)/T MiB (4,32); chunks by sha256(add11:traffic: + UID)',
                  units='T minus S logical partial bytes (per direction); post in launches; prior_pct from archived ST',
                  null='T workspace bytes each way, includes padding and all g planes',
                  launch_us=expectation, launch_source='graph/busyrate9/stream.json:median of control medians',
                  control='1/16 MiB 4/16 B contiguous copy, 8 reps; one 128-byte no-op-like launch, 9 x 48 after 8 warm',
                  order=['ST', 'TS'] * 3, warm=4, measured=1, metrics=capture.METRICS, binaries=built,
                  base=BASE, jobs_sha256=sha(compact(runs)), cutoff='2026-12-17T22:45:00-08:00',
                  evidence='notes/codex-add11.md:A4; tools/add11/traffic.py:population,prediction,sample',
                  staged=parse(verified(capture.FROZEN, capture.ORIGINAL))['staged'])
    publish(capture.FROZEN, compact(record), write)
    print('exposed', len(jobs), len(counts), Counter((item['panel'], item['ga']) for item in predictions.values()),
          'bytes', len(compact(record)), 'launch_us', expectation)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    parser.add_argument('--ea', action='store_true')
    args = parser.parse_args()
    freeze(False)
    if args.ea:
        publish(capture.SUPPLEMENT, compact(capture.supplement()), args.write)
