#!/usr/bin/env python3
"""Usage: codex_review_pairs.py ~/pt-data/codex-remap-r2 [--reported REV]

Reconstruct the frozen five-arm and packing frames from individual slots.
Check mirrors and gate keys before reduction. No filtering or GPU calls.
"""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import mean, median, stdev
import subprocess

from codex_review_evidence import ROOT, table
from codex_review_remap import CASES, interval_ranks, read, require


ARMS = ('on', 'null', 'off', 'panel', 'pitch')
COST = ('on', 'off', 'pitch', 'packA', 'packB', 'withB', 'withAB')
STEM = 'data/codex_remap_r2_gfx1201'
TIMES = tuple(f'us{index}' for index in range(1, 8))
FIELDS = ('case', 'stage', 'repeat', 'slot', 'arm', 'task', 'launches', 'gate', *TIMES)


def frame(name, stage, rows, gate):
    benchmark = stage == 'bench'
    count = (80 if name == 'q128' else 30) if benchmark else 10
    batch = {'q128': 64, 'down128': 12, 'gate128': 12, 'gate512': 6}[name]
    long_copy = 16 if name == 'q128' else 6
    sizes = dict(packA=long_copy, packB=128, withAB=long_copy, host=1)
    require(len(rows) == count * (10 if benchmark else 15), (name, stage, 'slots'))
    pending = iter(rows)
    blocks = []
    for index in range(count):
        rotation = index % 10 // 2
        if benchmark:
            first = tuple(ARMS[(rotation + step) % 5] for step in (0, 1, -1, 2, -2))
        else:
            first = COST[rotation:] + COST[:rotation]
        if index % 2:
            first = first[::-1]
        sequence = first + first[::-1] + (() if benchmark else ('host',))
        block = defaultdict(list)
        for slot, tag in enumerate(sequence, 1):
            arm, task = (tag, 'gemm') if tag in ARMS else ('pitch', tag)
            spec = name, stage, index + 1, slot, arm, task, sizes.get(task, batch), gate
            row = next(pending)
            require(tuple(row) == FIELDS and tuple(row.values())[:8] == tuple(map(str, spec)), spec)
            cells = [row[field] for field in TIMES]
            if tag == 'host':
                require(cells[1:] == [''] * 6, spec)
                cells = cells[:1]
            values = list(map(float, cells))
            require(all(0 < value < math.inf for value in values), spec)
            block[tag].append(values)
        blocks.append(block)
    return blocks


def loads(root, revision):
    all_rows, gates, results = [], {}, {}
    for name in CASES:
        folder = root / name
        gates[name] = json.loads((folder / 'gate.json').read_text())
        gate = sha256(json.dumps(gates[name], sort_keys=True).encode()).hexdigest()[:20]
        seen = set()
        for stage in ('bench', 'cost'):
            rows = []
            chunks = (8 if name == 'q128' else 3) if stage == 'bench' else 1
            for lock in range(chunks):
                path = folder / f'{stage}-{lock}.csv'
                part = read(path)
                require(len(part) == (100 if stage == 'bench' else 150), path.name)
                rows.extend(part)
                seen.add(path)
            results[name, stage] = frame(name, stage, rows, gate)
            all_rows.extend(rows)
        require(set(folder.glob('*.csv')) == seen and not any(folder.glob('*.partial')), name)
    if revision:
        require(all_rows == table(revision, f'{STEM}.csv'), 'reported slots differ')
        stored = subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/{STEM}_gates.json'], cwd=ROOT)
        require(json.loads(stored) == gates, 'reported gates differ')
    iterations = {stage: sum(7 * int(row['launches']) for row in all_rows
                             if row['stage'] == stage and row['task'] != 'host') for stage in ('bench', 'cost')}
    print('slots', len(all_rows), 'observations', sum(bool(row[field]) for row in all_rows for field in TIMES),
          'timed iterations', iterations)
    return results


def folded(blocks, arm, inner=median, outer=mean):
    return [outer(map(inner, block[arm])) for block in blocks]


def change(test, control):
    return 100 * (test / control - 1)


def paired(blocks, arm, reference='on', inner=median, outer=mean):
    return list(map(change, folded(blocks, arm, inner, outer), folded(blocks, reference, inner, outer)))


def interval(values):
    lower, upper = interval_ranks(len(values))
    ordered = sorted(values)
    return ordered[lower - 1], ordered[upper - 1]


def show(*values):
    return '/'.join(f'{value:+.3f}' for value in values)


def report(blocks, arm, reference):
    primary = paired(blocks, arm, reference)
    raw = paired(blocks, arm, reference, mean)
    fast = paired(blocks, arm, reference, mean, min)
    earlier = [list(block).index(arm) < list(block).index(reference) for block in blocks]
    require(sum(earlier) == len(blocks) // 2, 'relative order')
    position = [median(value for value, first in zip(primary, earlier) if first == side) for side in (True, False)]
    cuts = range(0, len(blocks), 10)
    locks = [median(primary[start:start + 10]) for start in cuts]
    leave = [median(primary[:start] + primary[start + 10:]) for start in cuts]
    pooled = change(mean(folded(blocks, arm, mean)), mean(folded(blocks, reference, mean)))
    print(f'{arm}/{reference}', 'med/CI', show(median(primary), *interval(primary)), 'mean/sd',
          show(mean(primary), stdev(primary)), 'slower', sum(value > 0 for value in primary),
          'raw/pooled/min', show(mean(raw), pooled, mean(fast)), 'first/last', show(*position),
          'locks', show(*locks), 'leave-one-lock-out', show(min(leave), max(leave)))
    return all(abs(value) <= 1 for value in interval(primary))


def costs(case, blocks):
    central = {tag: median(folded(blocks, tag)) for tag in (*COST, 'host')}
    print('cost us', ' '.join(f'{tag}={value:.3f}' for tag, value in central.items()))
    print('useful read+write GB/s A/B', show(4 * case.depth * case.rows / (1000 * central['packA']),
                                           4 * case.depth * case.tokens / (1000 * central['packB'])))
    for arm in ('pitch', 'withB', 'withAB'):
        saving = [control - test for control, test in zip(folded(blocks, 'off'), folded(blocks, arm))]
        thresholds = []
        if arm != 'withAB':
            for pack in ('packA', 'host'):
                uses = math.floor(central[pack] / median(saving)) + 1 if median(saving) > 0 else math.inf
                costs_us = folded(blocks, pack)
                wins = sum(uses * gain > price for gain, price in zip(saving, costs_us))
                per_block = [math.floor(price / gain) + 1 if gain > 0 else math.inf
                             for gain, price in zip(saving, costs_us)]
                thresholds.append((uses, wins, min(per_block), max(per_block)))
        print(arm, 'on/off', show(median(paired(blocks, arm)), median(paired(blocks, arm, 'off'))),
              'saving us/CI', show(median(saving), *interval(saving)), 'positive', sum(gain > 0 for gain in saving),
              '(uses,wins/10,low,high) device,host', thresholds)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--reported')
    args = parser.parse_args()
    results = loads(args.root, args.reported)
    for name, case in CASES.items():
        blocks = results[name, 'bench']
        print(name, 'median us', show(*(median(folded(blocks, arm)) for arm in ARMS)))
        control = report(blocks, 'null', 'on')
        candidate = report(blocks, 'pitch', 'on')
        for arm, reference in (('off', 'on'), ('panel', 'on'), ('pitch', 'panel'), ('pitch', 'off')):
            report(blocks, arm, reference)
        print('within band (null, pitch, both)', control, candidate, control and candidate)
        costs(case, results[name, 'cost'])


if __name__ == '__main__':
    main()
