#!/usr/bin/env python3
"""Usage: python3 -B paired_stats.py [--strip] report | archive DIR | replay DIR. No GPU needed."""

import argparse
import csv
import json
import math
from collections import defaultdict
from itertools import islice
from pathlib import Path
from statistics import mean, median, stdev

from paired import ARMS, CASES, FIELDS, STRIP_ARMS, chunks, read_chunk, schedule, timing_file, validate_gate
from strip_replay import validate as validate_strip


DATA = Path.home() / 'pt-data/codex-remap-r2'
STEM = 'codex_remap_r2_gfx1201'
STRIP_STEM = 'codex_remap_strip_gfx1201'
STAGES = ('bench', 'cost')


def records(folder, strip=False):
    if folder:
        stem = STRIP_STEM if strip else STEM
        gates = json.loads((folder / f'{stem}_gates.json').read_text())
        with (folder / f'{stem}.csv').open() as source:
            rows = list(csv.DictReader(source))
    else:
        gates, rows = {}, []
        for name in CASES:
            root = (DATA / 'strip' if strip else DATA) / name
            gates[name] = json.loads((root / 'gate.json').read_text())
            expected = {timing_file(root, stage, chunk) for stage in STAGES for chunk in range(chunks(name, stage, strip))}
            assert set(root.glob('*.csv')) == expected and not list(root.glob('*.partial'))
            for path in sorted(expected):
                with path.open() as source:
                    rows.extend(csv.DictReader(source))
    return gates, rows


def decode(gates, rows, strip=False):
    assert set(gates) == set(CASES)
    pending = iter(rows)
    results = {}
    for name, case in CASES.items():
        (validate_strip if strip else validate_gate)(case, gates[name])
        for stage in STAGES:
            blocks = defaultdict(lambda: defaultdict(list))
            for chunk in range(chunks(name, stage, strip)):
                size = sum(1 for _ in schedule(name, stage, chunk, strip))
                frame = islice(pending, size)
                for repeat, tag, values in read_chunk(frame, name, stage, chunk, gates[name], strip):
                    blocks[repeat][tag].append(values)
            results[name, stage] = list(blocks.values())
    assert not list(pending), 'extra slots'
    return results


def archive(folder, gates, rows, strip=False):
    stem = STRIP_STEM if strip else STEM
    folder.mkdir(exist_ok=True)
    with (folder / f'{stem}_gates.json').open('x') as output:
        json.dump(gates, output, indent=2)
        output.write('\n')
    with (folder / f'{stem}.csv').open('x') as output:
        writer = csv.DictWriter(output, FIELDS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def interval(values):
    ordered = sorted(values)
    count = len(ordered)
    offset = 0
    tail = 0
    while 40 * (tail + math.comb(count, offset)) <= 2 ** count:
        tail += math.comb(count, offset)
        offset += 1
    assert offset, 'not enough blocks'
    return ordered[offset - 1], ordered[-offset]


def times(blocks, arm, within=median, between=mean):
    return [between(within(samples) for samples in block[arm]) for block in blocks]


def delta(blocks, test, reference, within=median, between=mean):
    return [100 * (candidate / control - 1) for candidate, control in
            zip(times(blocks, test, within, between), times(blocks, reference, within, between), strict=True)]


def contrast(blocks, test, reference):
    ratios = delta(blocks, test, reference)
    low, high = interval(ratios)
    raw = delta(blocks, test, reference, mean)
    pooled = 100 * (mean(times(blocks, test, mean)) / mean(times(blocks, reference, mean)) - 1)
    minima = delta(blocks, test, reference, mean, min)
    positions = [list(block).index(test) < list(block).index(reference) for block in blocks]
    orders = [median(value for first, value in zip(positions, ratios) if first == side) for side in (True, False)]
    locks = [median(ratios[start:start + 10]) for start in range(0, len(blocks), 10)]
    print(f'{test}/{reference} median {median(ratios):+.3f} [{low:+.3f},{high:+.3f}] '
          f'mean {mean(ratios):+.3f} SD {stdev(ratios):.3f} slower {sum(value > 0 for value in ratios)} '
          f'raw mean {mean(raw):+.3f} SD {stdev(raw):.3f} median {median(raw):+.3f} pooled {pooled:+.3f} '
          f'min mean {mean(minima):+.3f} median {median(minima):+.3f} '
          f'first/last {orders[0]:+.3f}/{orders[1]:+.3f} locks', *(f'{value:+.3f}' for value in locks))


def sensitivity(blocks):
    absolute = sorted(map(abs, delta(blocks, 'null', 'on')))
    print('Absolute null median / p95 (%):', round(median(absolute), 3),
          round(absolute[math.ceil(0.95 * len(absolute)) - 1], 3))
    for arm in STRIP_ARMS:
        early = [100 * (slot[0] / median(slot[1:]) - 1) for block in blocks for slot in block[arm]]
        print(arm, 'first vs later six sections (%)', round(median(early), 3))
    for test, base in (('null', 'on'), ('panel', 'on'), ('strip', 'on'), ('strip', 'panel')):
        first = delta(blocks, test, base, lambda values: values[0])
        later = delta(blocks, test, base, lambda values: median(values[1:]))
        ratios = delta(blocks, test, base)
        locks = [median(ratios[start:start + 10]) for start in range(0, len(blocks), 10)]
        bounds = interval(locks) if len(locks) >= 6 else None
        print(f'{test}/{base} first vs later contrast (%):',
              *(f'{median(values):+.3f} [{interval(values)[0]:+.3f},{interval(values)[1]:+.3f}]'
                for values in (first, later)),
              'lock CI:', [round(bound, 3) for bound in bounds] if bounds else 'not estimable')


def pack_costs(costs):
    for arm in ('host', 'packA', 'on', 'null', 'off', 'strip', 'withA'):
        values = times(costs, arm)
        print(arm, *(f'{stat(values):.3f}' for stat in (median, mean, stdev)))
    for test, base in (('null', 'on'), ('strip', 'on'), ('withA', 'on'), ('withA', 'off')):
        ratios = delta(costs, test, base)
        low, high = interval(ratios)
        print(f'{test}/{base} median (%) {median(ratios):+.3f} [{low:+.3f},{high:+.3f}]')
    for base, limit in (('off', 1), ('on', 1), ('on', 1.01)):
        savings = [limit * ref - elapsed for ref, elapsed in zip(times(costs, base), times(costs, 'strip'), strict=True)]
        for task in ('packA', 'host'):
            packs = times(costs, task)
            estimates = [math.floor(pack / saving) + 1 if saving > 0 else math.inf
                         for pack, saving in zip(packs, savings, strict=True)]
            uses = math.floor(median(packs) / median(savings)) + 1 if median(savings) > 0 else math.inf
            wins = sum(value <= uses and value < math.inf for value in estimates)
            print(f'{task} vs {limit}*{base}: margin {median(savings):.3f} us, estimated uses {uses}, '
                  f'block thresholds {min(estimates)}..{max(estimates)}, wins by estimate {wins}/{len(costs)}')


def report(results, strip=False):
    edit = 'strip' if strip else 'pitch'
    for name in CASES:
        blocks = results[name, 'bench']
        print(f'{name} n={len(blocks)}. Time in us: median mean SD. Delta in %, SD in pp.')
        for arm in (STRIP_ARMS if strip else ARMS):
            values = times(blocks, arm)
            print(arm, *(f'{stat(values):.3f}' for stat in (median, mean, stdev)))
        for test, reference in [('null', 'on'), ('off', 'on'), ('panel', 'on'), (edit, 'on'),
                                (edit, 'panel'), (edit, 'off')]:
            contrast(blocks, test, reference)
        candidate = interval(delta(blocks, edit, 'on'))
        null = interval(delta(blocks, 'null', 'on'))
        print('within +/-1%:', all(-1 <= value <= 1 for value in (*candidate, *null)))
        costs = results[name, 'cost']
        print(f'Packing n={len(costs)}, us median mean SD; paired median vs on/off (%)')
        if strip:
            print('one-sided no loss:', -1 <= null[0] and null[1] <= 1 and candidate[1] <= 1)
            sensitivity(blocks)
            pack_costs(costs)
            continue
        for arm in ('host', 'packA', 'packB', 'on', 'off', 'pitch', 'withB', 'withAB'):
            values = times(costs, arm)
            print(arm, *(f'{stat(values):.3f}' for stat in (median, mean, stdev)),
                  *(f'{median(delta(costs, arm, ref)):+.3f}' for ref in ('on', 'off') if arm in ('pitch', 'withB', 'withAB')))
        for arm in ('pitch', 'withB'):
            saving = median(base - run for base, run in zip(times(costs, 'off'), times(costs, arm)))
            print(arm, 'vs off saving us', round(saving, 3), 'estimated uses to beat off (packA, host):',
                  *(math.floor(median(times(costs, pack)) / saving) + 1 if saving > 0 else 'never'
                    for pack in ('packA', 'host')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--strip', action='store_true', help='read the separate same-address module experiment')
    parser.add_argument('action', choices=('report', 'archive', 'replay'))
    parser.add_argument('folder', nargs='?', type=Path)
    options = parser.parse_args()
    if (options.action == 'report') != (options.folder is None):
        parser.error('only archive and replay require DIR')
    gates, rows = records(options.folder if options.action == 'replay' else None, options.strip)
    results = decode(gates, rows, options.strip)
    if options.action == 'archive':
        archive(options.folder, gates, rows, options.strip)
    else:
        report(results, options.strip)
