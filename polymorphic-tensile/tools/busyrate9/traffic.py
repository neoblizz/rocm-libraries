#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m busyrate9.traffic TRAFFIC_FREEZE [--write]."""

import argparse
from math import isfinite
from statistics import median

from busyrate9.meter import DEVICE, GROUPS, OUT, archive, summary
from busyrate9.predict import CLOCK_SHA
from busyrate9.score import EDGE, EDITS, PATH
from graph_origami.evidence import encode, parse, publish, require, sha


SIZES = [2 ** exponent for exponent in (16, 18, 20, 22, 24, 26, 27, 28)]
TRAFFIC = OUT / 'stream.json'
LANES = ('control', 'write', 'reduce', 'consecutive')


def registration():
    probe = (OUT / 'clocks.json').read_bytes()
    require(sha(probe) == CLOCK_SHA, 'wrong rate control')
    clocks = parse(probe)['compute_clocks_ghz']
    fills = [dict(groups=count, ghz=rate, fixed_work_pct=100 * (clocks[0] / rate - 1))
             for count, rate in zip(GROUPS, clocks, strict=True)]
    launch = 3520 / 2100
    mall = 1.21875121875121875122 * 6 * 1.e6
    levels = [dict(bytes=count, control=launch, write=launch + count / mall,
                   reduce=launch + 1.25 * count / mall, consecutive=2 * launch + 2.25 * count / mall)
              for count in SIZES]
    return dict(program='probe', repeats=7, mixed_warm=32, groups=fills, control_sha256=CLOCK_SHA,
                stream_repeats=9, stream_warm=8, stream_hot=48, stream_us=levels,
                gates='exact first wave and repeatable mixed; exact all four-plane reductions',
                path=['fill -> rate -> time at same per-CU compute', 'GA2 -> FP32 bytes -> MALL + launch'],
                aggregation='median of all block slots; stamp rate = 0.1 * sum(cycles)/sum(ticks); '
                            'linear interpolation of elapsed us in payload, no extrapolation or GEMM fit')


def mixed(lines, rejected=()):
    observed = {count: [] for count in GROUPS}
    for position, line in enumerate(lines):
        values = line.split()
        block, step = divmod(position, len(GROUPS))
        count = GROUPS[(block + step) % len(GROUPS)]
        require(len(values) == 28 and values[:3] == ['MIX', str(block), str(count)], 'mixed order')
        event = float(values[3])
        per_die, cycles, ticks = [list(map(int, values[offset::3])) for offset in (4, 5, 6)]
        if position in rejected:
            continue
        require(sum(per_die) == count and min(per_die + cycles + ticks) > 0 and 0 < event < float('inf'),
                'mixed counters')
        rate = .1 * sum(cycles) / sum(ticks)
        require(0 < rate < 2.2, 'nonphysical rate')
        observed[count].append(dict(ghz=rate, us=event, per_group_us=sum(ticks) / count / 100,
                                    direct_cycles=sum(cycles) / count))
    require(min(map(len, observed.values())) >= 7, 'insufficient valid complete blocks')
    base = median(item['ghz'] for item in observed[76])
    return [dict(groups=count, fixed_work_pct=100 * (base / median(item['ghz'] for item in readings) - 1),
                 **{key: summary([item[key] for item in readings]) for key in readings[0]})
            for count, readings in observed.items()]


def stream(lines):
    observed = {size: [] for size in SIZES}
    for position, line in enumerate(lines):
        block, step = divmod(position, len(SIZES))
        size = SIZES[(block + step) % len(SIZES)]
        fields = line.split()
        require(fields[:3] == ['STREAM', str(block), str(size)], 'streaming order')
        samples = dict(zip(LANES, map(float, fields[3:]), strict=True))
        require(all(value > 0 and isfinite(value) for value in samples.values()), 'streaming sample')
        samples['interaction'] = samples['consecutive'] - samples['write'] - samples['reduce']
        observed[size].append(samples)
    return [dict(bytes=size, **{key: summary([item[key] for item in readings]) for key in readings[0]})
            for size, readings in observed.items()]


def replay(pin):
    frozen, runs, receipt = archive('traffic', pin)
    design = registration()
    require(frozen['design'] == design and len(runs) == 1 and runs[0]['gpu'] == '7', 'traffic registration')
    lines = runs[0]['stdout']
    boundary = 1 + design['repeats'] * len(GROUPS)
    require(lines[0] == DEVICE + ' 100000 1' and lines[-1] == 'END'
            and len(lines) == boundary + design['stream_repeats'] * len(SIZES) + 1, 'probe or length')
    clocks = mixed(lines[1:boundary])
    bandwidth = stream(lines[boundary:-1])
    return dict(schema='busyrate9/traffic/1', compute_clocks_ghz=[row['ghz']['median'] for row in clocks],
                mixed=clocks, stream_us=bandwidth, receipt=receipt)


def interpolate(samples, lane, size):
    require(lane in LANES and [row['bytes'] for row in samples] == SIZES and SIZES[0] <= size <= SIZES[-1],
            'outside probe support')
    for lower, upper in zip(samples, samples[1:]):
        if lower['bytes'] <= size <= upper['bytes']:
            share = (size - lower['bytes']) / (upper['bytes'] - lower['bytes'])
            return (1 - share) * lower[lane]['median'] + share * upper[lane]['median']


def edit(result):
    forecast = registration()
    return dict(schema='busyrate9/probe-edit/1', regime='gfx942 750W GPU7 synthetic; not GEMM',
                ops=[EDGE, dict(op='probe performance edge', source='PARTIAL_BYTES', target='TIME')],
                nodes=['GRID_FILL', 'TIME', 'SummationSplit', 'GlobalAccumulation', 'PARTIAL_BYTES'],
                edges=PATH + ['perf:GlobalAccumulation->PARTIAL_BYTES', 'perf:PARTIAL_BYTES->TIME'],
                predicted_delta=dict(path=forecast['path'], rate=forecast['groups'], stream_us=forecast['stream_us']),
                measured_delta=dict(rate=[dict(groups=row['groups'], ghz=row['ghz']['median'],
                                                fixed_work_pct=row['fixed_work_pct']) for row in result['mixed']],
                                    stream_us=[dict(bytes=row['bytes'], **{key: row[key]['median'] for key in LANES})
                                               for row in result['stream_us']]),
                evidence=dict(receipt=result['receipt'], profile_sha256=sha(encode(result))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pin')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = replay(args.pin)
    publish(TRAFFIC, encode(result), args.write)
    publish(EDITS / 'codex-busyrate9-traffic.json', encode(edit(result)), args.write)
    print(result['receipt'])
    print(result['compute_clocks_ghz'])
