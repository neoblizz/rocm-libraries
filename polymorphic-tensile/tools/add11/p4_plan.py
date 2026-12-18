#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m add11.p4_plan [--write] (masked CPU, A8 D and R)."""

import argparse
from collections import Counter

from add11 import p4_run, traffic
from add11.adopt import BASE
from ga3_10 import clock_run
from graph_core import ARCH
from graph_origami.evidence import parse, publish, require, sha, unique, verified
from perfwave9.panel import compact


CONTRACT = 'e07ce7f5fbd'


def dram():
    forecasts, jobs = {}, {}
    for row, images, job, label in traffic.population('F'):
        if (row['natural'], row['parts']) != (2, 1):
            continue
        case, cell = row['id'], row['cell']
        require(row['ga'] == 2 and cell['batch'] == 1 and cell['dtype'] in ('bf16', 'f16'), 'not F removal')
        height, width, depth = (cell[field] for field in ('M', 'N', 'K'))
        primary = min(height, width) <= 112 and max(height, width) > 65536 and depth >= 8192
        bound = traffic.prediction('F', row, images, label)
        inputs = 2 * depth * (height + width)
        output = bound['output_bytes']
        partial = 8 * height * width
        require(bound['arms']['S']['write_main'] == partial and bound['arms']['T']['write_main'] == 0
                and bound['arms']['S']['post'] == 1 and bound['arms']['T']['post'] == 0, 'different reduction')
        expected = dict(S=dict(read=inputs + partial, write=output + partial), T=dict(read=inputs, write=output))
        forecasts[case] = dict(bound, shape=[height, width, depth], primary=primary, stream=expected,
                               prior_fp_pct=label['delta_pct']['Fp'], exposed_us=label['median_us'])
        jobs[case] = job
    require(len(forecasts) == 21, 'changed F removals')
    spec = dict(regime='F GA2 batch 1, 2->1; skinny primary plus retained controls',
                ops=['remove split on same protected static incumbent; diagnose bandwidth saturation only'],
                nodes=['GlobalSplitU', 'GRID_FILL', 'REDUCTION_TRAFFIC', 'DRAM_BYTES', 'TIME'],
                edges=['perf:GRID_FILL->TIME', 'perf:REDUCTION_TRAFFIC->TIME', 'perf:DRAM_BYTES->TIME'],
                path='one stream A/B/D, S two FP32 planes both ways -> MC-destined bytes vs HBM ceiling',
                primary='min(M,N)<=112, max(M,N)>65536, K>=8192', dram_gbs=ARCH['gfx942']['dram_gbs'],
                diagnostic='>=15 primary, both median rates >=70% peak, median T/S bytes within 10% of unity',
                passes=['read', 'write'], warm=4, measured=1, per_case='logical stream bytes, prior_pct=F2+M',
                caveat='Fabric before MALL, not physical HBM pins. Not a time price.')
    return forecasts, jobs, traffic.binaries(), spec


def ramp():
    frozen = parse(verified(clock_run.FROZEN, BASE))
    previous = frozen['predicted_delta']
    forecasts, jobs = {}, {}
    for row, images, job, label in traffic.population('G'):
        case = row['id']
        if case not in previous:
            continue
        prior = previous[case]
        require(prior['uid'] == row['uid'] and prior['body'] == row['body'] and row['ga'] == 3
                and min(label['median_us']) >= 150, 'G clock roster changed')
        for arm in 'ST':
            main, = images[arm]['launches']
            endpoint = prior['arms'][arm]
            require((main['sha'], main['groups'], main['width'], main['raw'][1] & 0x3fff) ==
                    (endpoint['packet'], endpoint['groups'], endpoint['width'], endpoint['parts']), 'G packet drift')
        jobs[case] = job
        forecasts[case] = dict(prior, history_delta_ghz=0., prior_fp_pct=label['delta_pct']['Fp'],
                               exposed_us=label['median_us'])
    require(len(jobs) == 162 and set(jobs) == set(previous), 'missing G rows')
    binaries = unique((name, value) for value, name in (line.split() for line in
                      (p4_run.DATA / 'ramp1.log').read_text().splitlines()))
    require(len(binaries) == 8 and all(binaries[name] == frozen['binaries'][name] for name in binaries
            if name not in ('probe', 'probe.cpp')) and binaries['probe.cpp'] == sha((p4_run.RAMP / 'probe.cpp').read_bytes())
            and frozen['definitions'] == sha(clock_run.SCHEMA.encode()), 'ramp instrumentation differs')
    spec = dict(regime='G GA3 batch 1, all 162 phase-10 clock bodies, both protected static endpoints',
                ops=['change preceding idle interval and burst position, not kernel or launch parameters'],
                nodes=['GlobalSplitU', 'TIME', 'CLOCK', 'COMPUTE_PRESSURE'],
                edges=['perf:COMPUTE_PRESSURE->CLOCK', 'perf:TIME->CLOCK (hypothesis)'],
                path='prior work duration -> warmed clock vs Fp history-independent null, original ST prices retained',
                definitions=frozen['definitions'], passes=['ramp'], idle_us=50000, calls=[1, 33], min_cycles=262144,
                blocks=6, min_valid=4, seed=11042, draws=10000, rule='A8 body median log(late/early) lower 95% >0',
                alternative='late clock higher at fixed arm; no new price',
                caveat='Idle, cache history, queue and profiler effects not isolated. Conditional support.')
    return forecasts, jobs, binaries, spec


def freeze(label, write):
    forecasts, jobs, built, spec = (dram if label == 'dram' else ramp)()
    require(len({row['body'] for row in forecasts.values()}) == len(jobs), 'duplicate bodies')
    frozen, path = p4_run.paths(label)
    commands = compact(traffic.run_inputs(jobs, built))
    metrics = {key: p4_run.METRICS[key] for key in spec['passes']}
    record = dict(schema='add11/p4/1', **spec, structural_changes=[], deployment=False,
                  predicted_delta=forecasts, measured_delta=None, evidence='notes/codex-add11.md:A8',
                  base=BASE, contract=CONTRACT, arm_order=['ST', 'TS'] * 3, hardware='gfx942 304 CU 750 W',
                  cutoff='2026-12-18T01:30:00-08:00', staged=p4_run.sources(), metrics=metrics,
                  binaries=built, jobs_sha256=sha(commands))
    publish(path, commands, write)
    publish(frozen, compact(record), write)
    print(label, len(jobs), Counter(item.get('primary', True) for item in forecasts.values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    for label in ('dram', 'ramp'):
        freeze(label, args.write)
