#!/usr/bin/env python3
"""Usage: PYTHONPATH=tools python3 -B -m busyrate9.neighbors ARRAY_FREEZE [--write]."""

import argparse
from collections import defaultdict
from math import isfinite
from statistics import median

from busyrate9 import meter, traffic
from busyrate9.score import EDGE, EDITS, PATH
from graph_origami.evidence import encode, parse, publish, require, sha


ARRAY = meter.OUT / 'array-rates.json'
PRIOR = '8a96059568b2e2498a275b811543dea0b05dd7e0756caaa1b17421ea88a1c30f'
MOVES = (16, 32, 4)
LOOPS = 15
COUNT = LOOPS * len(meter.GROUPS)
FAILED = '4868d8d6942a29f5eed3d9c9a6664db9c046e15f'


def registration():
    require(sha(traffic.TRAFFIC.read_bytes()) == PRIOR, 'different solo profile')
    measured = parse(traffic.TRAFFIC.read_bytes())['compute_clocks_ghz']
    empty = [row['ghz'] for row in traffic.registration()['groups']]
    predicted = []
    for steps in MOVES:
        fraction = min(1., 16 / steps)
        clocks = [low + (high - low) * fraction for low, high in zip(empty, measured, strict=True)]
        predicted.append(dict(steps=steps, pressure=16 / steps, ghz=clocks,
                              fixed_work_pct=[100 * (clocks[0] / rate - 1) for rate in clocks]))
    return dict(program='probe', predicted=predicted, groups=list(meter.GROUPS), repeats=LOOPS,
                warm=32, hot=1, tail=32, neighbor_delta_pct=0., solo=7, solo_profile_sha256=PRIOR,
                operation='GRID_FILL and L2 miss bytes per matrix op -> compute clock -> compute -> overlap',
                estimator='median across GPUs of per-GPU block medians; linear in wide bytes per MFMA FLOP '
                          'relative to 1/512, anchored at R2 for zero, clamp above 4; no outcome inputs',
                resolution='paired same GPU7 shift >1% with nonoverlapping valid block ranges',
                refused=FAILED, admission='Require at least seven complete synchronized samples per fill. '
                    'Omit a slot on all eight plus matched solo for any single group rate outside (0,2.2) GHz '
                    'or any nonpositive overlap margin. Keep every other slot, report omissions.',
                timing='same fill on all GPUs throughout all measured hot windows; 32 warm and 32 tail calls')


def window(line, record, phase, steps):
    tokens = line.split()
    require(tokens[:3] == ['WINDOW', str(phase), str(steps)] and len(tokens) == 7, 'phase order')
    issued, finished = map(int, tokens[3:5])
    warm, tail = map(float, tokens[5:])
    hot = float(record.split()[3])
    elapsed = warm + hot + tail
    require(issued > 0 and 0 < min(warm, hot, tail) and isfinite(elapsed)
            and elapsed <= finished - issued + 2., 'implausible overlap clock')
    return dict(start_upper=finished - elapsed, end_lower=issued + elapsed,
                hot_lower=issued + warm, hot_upper=finished - tail, issued=issued, finished=finished)


def margin(windows):
    require(len(windows) == 8, 'partial array')
    before = min(item['hot_lower'] for item in windows) - max(item['start_upper'] for item in windows)
    after = min(item['end_lower'] for item in windows) - max(item['hot_upper'] for item in windows)
    return min(before, after)


def rejected_run():
    _, runs, receipt = meter.archive('array', FAILED)
    invalid = []
    windows = defaultdict(list)
    for run in runs:
        lines = run['stdout']
        for index, (timing, record) in enumerate(zip(lines[1:-1:2], lines[2:-1:2], strict=True)):
            phase, steps = map(int, timing.split()[1:3])
            tokens = record.split()
            rate = .1 * sum(map(int, tokens[5::3])) / sum(map(int, tokens[6::3]))
            if not 0 < rate < 2.2:
                invalid.append(dict(gpu=run['gpu'], steps=steps, block=int(tokens[1]), groups=int(tokens[2])))
            if phase:
                windows[steps, index % 28].append(window(timing, record, phase, steps))
    return dict(receipt=receipt, invalid=invalid, bad_margins=[margin(items) for items in windows.values()
                                                            if margin(items) <= 0], priced=False)


def replay(pin):
    frozen, runs, receipt = meter.archive('cohort', pin)
    design = registration()
    require(frozen['design'] == design and len(runs) == 8, 'changed design')
    raw, windows = defaultdict(dict), defaultdict(list)
    invalid = {steps: [0] * COUNT for steps in MOVES}
    solo = []
    for run in runs:
        gpu, lines = run['gpu'], iter(run['stdout'])
        require(next(lines) == meter.DEVICE + ' 100000 1', 'wrong header')
        for phase, steps in ([(0, 16)] if gpu == '7' else []) + [(1, steps) for steps in MOVES]:
            blocks = []
            for position in range(COUNT):
                timing, line = next(lines), next(lines)
                metadata, count = timing.rsplit(' ', 1)
                require(0 <= int(count) <= int(line.split()[2]), 'invalid group counter')
                invalid[steps][position] += int(count)
                bounds = window(metadata, line, phase, steps)
                if phase:
                    windows[steps, position].append(bounds)
                else:
                    solo.append(bounds)
                blocks.append(line)
            raw[steps][gpu if phase else 'solo'] = blocks
        require(next(lines) == 'END' and next(lines, None) is None, 'unconsumed samples')
    require(len(solo) == COUNT and max(item['finished'] for item in solo) < min(item['issued']
            for block in windows.values() for item in block), 'overlapping solo and loaded')
    coverage = {str(steps): [margin(windows[steps, index]) for index in range(COUNT)] for steps in MOVES}
    readings, rejected = {}, {}
    for steps, gpu_blocks in raw.items():
        excluded = [position for position, value in enumerate(coverage[str(steps)])
                    if not value > 0. or invalid[steps][position]]
        rejected[steps] = excluded
        readings[steps] = {gpu: traffic.mixed(entries, excluded) for gpu, entries in gpu_blocks.items()}
    comparison = []
    for index, groups in enumerate(meter.GROUPS):
        single = readings[16]['solo'][index]['ghz']
        shared = readings[16]['7'][index]['ghz']
        shift = 100 * (shared['median'] / single['median'] - 1)
        separated = shared['high'] < single['low'] or shared['low'] > single['high']
        comparison.append(dict(groups=groups, solo=single, loaded=shared, delta_pct=shift,
                               resolved=abs(shift) > 1. and separated))
    profiles = [dict(pressure=0., ghz=[row['ghz'] for row in traffic.registration()['groups']])]
    for steps in sorted(MOVES, reverse=True):
        profiles.append(dict(pressure=16 / steps, ghz=[median(readings[steps][str(gpu)][index]['ghz']['median']
                            for gpu in range(8)) for index in range(len(meter.GROUPS))]))
    return dict(schema='busyrate9/array/1', profiles=profiles, neighbors=comparison,
                margin_us=coverage, invalid_groups=invalid, rejected=rejected, readings=readings, receipt=receipt,
                prior=rejected_run())


def rates(profiles, pressure):
    require(isfinite(pressure) and pressure >= 0 and [row['pressure'] for row in profiles] == [0., .5, 1., 4.],
            'invalid pressure')
    for left, right in zip(profiles, profiles[1:]):
        if pressure <= right['pressure']:
            share = (pressure - left['pressure']) / (right['pressure'] - left['pressure'])
            return [(1 - share) * low + share * high for low, high in zip(left['ghz'], right['ghz'], strict=True)]
    return profiles[-1]['ghz']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pin')
    parser.add_argument('--write', action='store_true')
    args = parser.parse_args()
    result = replay(args.pin)
    publish(ARRAY, encode(result), args.write)
    document = dict(schema='busyrate9/array-edit/1', regime='gfx942 synthetic 750 W, 8 simultaneous GPUs',
                    nodes=['GRID_FILL', 'TIME', 'SummationSplit', 'L2_MISS_BYTES'],
                    edges=PATH + ['perf:L2_MISS_BYTES->TIME'], ops=[EDGE, 'interpolate four profile knots'],
                    predicted_delta=registration(), measured_delta=dict(neighbors=result['neighbors'],
                    profiles=result['profiles']), evidence=dict(receipt=result['receipt'], profile_sha256=sha(encode(result))))
    publish(EDITS / 'codex-busyrate9-array.json', encode(document), args.write)
    print(result['receipt'])
    print(result['profiles'])
    print('GPU7 shift %', [row['delta_pct'] for row in result['neighbors']], 'minimum margin',
          min(map(min, result['margin_us'].values())))
