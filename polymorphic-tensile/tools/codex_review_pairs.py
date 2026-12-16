#!/usr/bin/env python3
"""Usage: codex_review_pairs.py ~/pt-data/codex-remap-r2 [--strip] [--reported REV]

Reconstruct the frozen five-arm and packing frames from individual slots.
Check mirrors and gate keys before reduction. No filtering or GPU calls.
--strip reads the separate same-address experiment in the strip subdirectory.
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
STRIP_ARMS = (*ARMS[:-1], 'strip')
STRIP_COST = ('on', 'null', 'off', 'strip', 'packA', 'withA')
STRIP_STEM = 'data/codex_remap_strip_gfx1201'
TIMES = tuple(f'us{index}' for index in range(1, 8))
FIELDS = ('case', 'stage', 'repeat', 'slot', 'arm', 'task', 'launches', 'gate', *TIMES)


def groups_per_case(name, strip):
    return 8 if name == 'q128' or (strip and name == 'gate128') else 3


def frame(name, stage, rows, gate, strip=False):
    benchmark = stage == 'bench'
    arms = STRIP_ARMS if strip else ARMS
    costs = STRIP_COST if strip else COST
    count = 10 * groups_per_case(name, strip) if benchmark else (12 if strip else 10)
    batch = {'q128': 64, 'down128': 12, 'gate128': 12, 'gate512': 6}[name]
    long_copy = 16 if name == 'q128' else 6
    sizes = dict(packA=long_copy, packB=128, withAB=long_copy, withA=long_copy, host=1)
    require(len(rows) == count * (10 if benchmark else 2 * len(costs) + 1), (name, stage, 'slots'))
    pending = iter(rows)
    blocks = []
    for index in range(count):
        rotation = index // 2
        if benchmark:
            first = tuple(arms[(rotation + step) % 5] for step in (0, 1, -1, 2, -2))
        else:
            first = costs[rotation:] + costs[:rotation]
        if index % 2:
            first = first[::-1]
        sequence = first + first[::-1] + (() if benchmark else ('host',))
        block = defaultdict(list)
        for slot, tag in enumerate(sequence, 1):
            arm, task = (tag, 'gemm') if tag in arms else (arms[-1], tag)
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


def loads(root, revision, strip=False):
    all_rows, gates, results = [], {}, {}
    stem = STRIP_STEM if strip else STEM
    for name in CASES:
        folder = (root / 'strip' if strip else root) / name
        gates[name] = json.loads((folder / 'gate.json').read_text())
        gate = sha256(json.dumps(gates[name], sort_keys=True).encode()).hexdigest()[:20]
        seen = set()
        for stage in ('bench', 'cost'):
            rows = []
            chunks = groups_per_case(name, strip) if stage == 'bench' else 1
            for lock in range(chunks):
                path = folder / f'{stage}-{lock}.csv'
                part = read(path)
                require(len(part) == (100 if stage == 'bench' else (156 if strip else 150)), path.name)
                rows.extend(part)
                seen.add(path)
            results[name, stage] = frame(name, stage, rows, gate, strip)
            all_rows.extend(rows)
        require(set(folder.glob('*.csv')) == seen and not any(folder.glob('*.partial')), name)
    if revision:
        require(all_rows == table(revision, f'{stem}.csv'), 'reported slots differ')
        stored = subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/{stem}_gates.json'], cwd=ROOT)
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


def strip_costs(blocks):
    times = {tag: folded(blocks, tag) for tag in (*STRIP_COST, 'host')}
    print('cost median/sd us', ' '.join(f'{tag}={show(median(values), stdev(values))}'
                                        for tag, values in times.items()))
    for arm, control in (('null', 'on'), ('strip', 'on'), ('withA', 'on'), ('withA', 'off')):
        ratios = paired(blocks, arm, control)
        print(f'cost {arm}/{control}', show(median(ratios), *interval(ratios)),
              'slower', sum(value > 0 for value in ratios))
    for control, factor in (('off', 1), ('on', 1), ('on', 1.01)):
        savings = [factor * ref - test for ref, test in zip(times[control], times['strip'], strict=True)]
        for pack in ('packA', 'host'):
            prices = times[pack]
            uses = math.floor(median(prices) / median(savings)) + 1 if median(savings) > 0 else math.inf
            thresholds = [math.floor(price / gain) + 1 if gain > 0 else math.inf
                          for price, gain in zip(prices, savings, strict=True)]
            wins = sum(gain > price / uses for gain, price in zip(savings, prices, strict=True))
            print(control, factor, pack, 'margin/uses/wins/range/central ranks', round(median(savings), 4),
                  uses, wins if math.isfinite(uses) else 'no finite estimate', min(thresholds), max(thresholds),
                  interval(thresholds))


def strip_sensitivity(blocks):
    null = sorted(map(abs, paired(blocks, 'null')))
    print('absolute null median/p95', show(median(null), null[math.ceil(.95 * len(null)) - 1]),
          'largest submean', max(max(slot) for block in blocks for arm in block for slot in block[arm]))
    print('first vs later six by arm', {arm: round(median(change(slot[0], median(slot[1:]))
          for block in blocks for slot in block[arm]), 3) for arm in STRIP_ARMS})
    for arm, reference in (('strip', 'on'), ('null', 'on'), ('panel', 'on'), ('strip', 'panel'), ('strip', 'null')):
        primary = paired(blocks, arm, reference)
        early = paired(blocks, arm, reference, lambda slot: slot[0])
        late = paired(blocks, arm, reference, lambda slot: median(slot[1:]))
        locks = [median(primary[index:index + 10]) for index in range(0, len(blocks), 10)]
        print(f'{arm}/{reference}', 'early', show(median(early), *interval(early)),
              'late', show(median(late), *interval(late)), 'lock CI',
              show(*interval(locks)) if len(locks) >= 6 else 'unbounded')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--reported')
    parser.add_argument('--strip', action='store_true')
    args = parser.parse_args()
    results = loads(args.root, args.reported, args.strip)
    arms = STRIP_ARMS if args.strip else ARMS
    edit = arms[-1]
    for name, case in CASES.items():
        blocks = results[name, 'bench']
        print(name, 'median us', show(*(median(folded(blocks, arm)) for arm in arms)))
        control = report(blocks, 'null', 'on')
        candidate = report(blocks, edit, 'on')
        for arm, reference in (('off', 'on'), ('panel', 'on'), (edit, 'panel'), (edit, 'off')):
            report(blocks, arm, reference)
        print(f'within band (null, {edit}, both)', control, candidate, control and candidate)
        if args.strip:
            print('no loss', control and interval(paired(blocks, edit))[1] <= 1)
            report(blocks, edit, 'null')
            strip_sensitivity(blocks)
            strip_costs(results[name, 'cost'])
        else:
            costs(case, results[name, 'cost'])


if __name__ == '__main__':
    main()
