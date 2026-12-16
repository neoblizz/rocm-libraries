#!/usr/bin/env python3
"""Usage: codex_review_remap.py [--baseline ~/pt-data/codex-remap]

Recompute the panel-only paired contrasts and the pre-measurement phase
accounting for the activation pitch. --baseline also checks the client
output bytes, integer dot products and launch records (requires NumPy).
"""

import argparse
from collections import Counter
import hashlib
from itertools import permutations
import math
from pathlib import Path
import re
from statistics import mean, median, stdev
from typing import NamedTuple

from codex_review_column import read
from codex_review_evidence import groups, table
from codex_review_fp8 import require


BASE = '736720fa6e11292450db86a9c3ff7b003f90403a'
ARMS = ('on', 'off', 'panel')


class Case(NamedTuple):
    rows: int
    tokens: int
    depth: int
    height: int
    width: int
    unroll: int
    pin: int
    symbol: str


CASES = {
    'q128': Case(4096, 128, 4096, 64, 64, 64, 739, '72f43b314e54497c'),
    'down128': Case(4096, 128, 14336, 64, 64, 64, 739, '72f43b314e54497c'),
    'gate128': Case(14336, 128, 4096, 64, 128, 64, 601, 'c5473801e0016719'),
    'gate512': Case(14336, 512, 4096, 256, 256, 32, 784, 'b2b072161be9260d'),
}


def interval_ranks(size):
    lower = max(rank for rank in range(1, size) if
                40 * sum(math.comb(size, term) for term in range(rank)) <= 2 ** size)
    return lower, size + 1 - lower


def forecast(case, capacity):
    bands = case.tokens // case.width
    require(bands <= 8 and case.width % 16 == 0 and case.depth % 2048 == 0, case)
    grid = bands * (case.rows // case.height)
    extra = [0., 0.]
    total = 0
    peaks = []
    for start in range(0, grid, capacity):
        cohort = [divmod(serial, bands) for serial in range(start, min(start + capacity, grid))]
        strip = {tile for tile, _ in cohort}
        users = Counter(band for _, band in cohort)
        starts = {(band, tile % 32) for tile, band in cohort}
        dense = [case.height * sum(tile % 16 == phase for tile in strip) for phase in range(16)]
        stagger = dense.copy()
        distinct = dense.copy()
        for tile, band in cohort:
            stagger[tile % 16] += case.width / users[band]
        for _, click in starts:
            distinct[click % 16] += case.width
        reference = max(stagger)
        panel = max(max(dense), dense[0] + len(users) * case.width)
        pitch = max(dense) + len(users) * case.width // 16
        peaks.append((len(cohort), reference, panel, pitch, len(starts), max(distinct)))
        volume = case.depth * (case.height * len(strip) + case.width * len(users))
        total += volume + len(cohort) * case.height * case.width
        for index, peak in enumerate((panel, pitch)):
            extra[index] += volume * (2 * case.unroll / case.depth) * (peak / reference - 1)
    old, new = (1 + value / total for value in extra)
    return tuple(round(100 * (factor - 1), 3) for factor in (old, new, new / old)), sorted(set(peaks))


def timed(entries, launches, folder):
    orders = list(permutations(ARMS)) if launches == '96' else [('on', 'panel'), ('panel', 'on')] * 3
    require(len(entries) == len(orders), launches)
    unrolled = []
    ratios, low, outside, inner, relative = [], [], [], [], []
    for rep, (row, order) in enumerate(zip(entries, orders), 1):
        expected = order + order[::-1]
        require(row['repeat'] == str(rep) and row['order'] == '/'.join(expected), (launches, rep))
        values = [float(row[f'slot{slot}_us']) for slot in range(1, len(expected) + 1)]
        require(all(0 < value < math.inf for value in values) and
                all(not row[f'slot{slot}_us'] for slot in range(len(expected) + 1, 7)), rep)
        unrolled.extend((str(rep), str(slot), arm, value)
                        for slot, (arm, value) in enumerate(zip(expected, values), 1))
        pair = {arm: [values[idx], values[-idx - 1]] for idx, arm in enumerate(order)}
        change = 100 * (mean(pair['panel']) / mean(pair['on']) - 1)
        ratios.append(change)
        low.append(100 * (min(pair['panel']) / min(pair['on']) - 1))
        (outside if order.index('on') < order.index('panel') else inner).append(change)
        if 'off' in pair:
            relative.append(100 * (mean(pair['panel']) / mean(pair['off']) - 1))
    if folder:
        raw = read(folder / ('times.csv' if launches == '96' else 'confirm.csv'))
        require(unrolled == [(row['repeat'], row['slot'], row['arm'], float(row['us'])) for row in raw], folder.name)
    print(entries[0]['case'], launches, 'panel/on mean SD median minpair on-first panel-first',
          *(round(value, 3) for value in (mean(ratios), stdev(ratios), median(ratios), mean(low),
                                         mean(outside), mean(inner))),
          'slower', sum(delta > 0 for delta in ratios), 'panel/off median',
          round(median(relative), 3) if relative else '-')
    return len(unrolled)


def integer_reference(case):
    import numpy as np

    inner = np.arange(case.depth, dtype=np.uint32) * 40503
    tokens = np.arange(case.tokens)
    signs = 2 * ((tokens[:, None] >> np.arange(9)) & 1) - 1
    for start in range(0, case.rows, 256):
        rows = np.arange(start, start + 256, dtype=np.uint32)
        bits = (rows[:, None] * np.uint32(2654435761)) ^ np.uint32(0xa5a5a5a5) ^ inner
        bits ^= bits >> 15
        bits *= np.uint32(2246822519)
        bits ^= bits >> 13
        negative = (bits % 20001) < 10000
        sums = np.array([negative[:, offset::9].shape[1] - 2 * negative[:, offset::9].sum(axis=1)
                         for offset in range(9)])
        yield start, (signs @ sums).astype('<f2').view('<u2')


def validate(folder, case):
    import numpy as np

    planes = {}
    for arm in ARMS:
        log = (folder / f'{arm}.log').read_text()
        config, = re.findall(r'^CONFIG (.*)$', log, re.M)
        require(config.startswith(f'arm={arm} solution={case.pin} uso={int(arm != "on")} gpu=gfx1201 '), arm)
        word = 1 if arm != 'on' else (0x01200001 if case.unroll == 64 else 0x02200001)
        frames = log.split('\nKernel ')[1:]
        require(len(frames) == 4, (arm, 'launch count'))
        for frame in frames:
            symbol = frame.split()[0]
            require(hashlib.sha256(symbol.encode()).hexdigest().startswith(case.symbol), symbol[:60])
            fields = re.findall(r'^\[\d+\.\.\d+\] (\w+): ([0-9a-f ]+) \(', frame, re.M)
            words = {key: int.from_bytes(bytes.fromhex(raw), 'little') for key, raw in fields}
            needed = dict(internalArgs=word, internalArgs1=0x08010008, size_0=case.rows, size_1=case.tokens,
                          size_2=1, size_3=case.depth, strideA1=case.depth, strideB1=case.depth,
                          strideD1=case.rows, strideC1=case.rows, alpha=0x3f800000, beta=0,
                          numWorkGroups=(case.rows // case.height) * (case.tokens // case.width))
            require(len(fields) == len(words) and needed.items() <= words.items(), (folder.name, arm, 'arguments'))
        raw = np.memmap(folder / f'{arm}.bin', dtype='<u2', mode='r').reshape((4, case.tokens, case.rows))
        planes[arm] = raw
        require(np.all(np.isfinite(raw.view('<f2'))), (arm, 'nonfinite'))
        row_errors = np.count_nonzero(raw[1] != raw[1, :, :1])
        col_errors = np.count_nonzero(raw[2] != raw[2, :1, :])
        expected = [('integer', '0'), ('row', str(row_errors)), ('col', str(col_errors)), ('general', '0')]
        require(re.findall(r'^CHECK mode=(\w+) mismatches=(\d+)$', log, re.M) == expected, arm)
        require(col_errors == 0 and (row_errors > 0) == (arm == 'on'), (folder.name, arm))
        if arm == 'on':
            print(folder.name, 'on row mismatches', row_errors)
    require(np.array_equal(planes['off'], planes['panel']), (folder.name, 'output changed'))
    for start, expected in integer_reference(case):
        for arm in ARMS:
            require(np.array_equal(expected, planes[arm][0, :, start:start + 256]), (folder.name, arm, start))
    return planes['off'].size


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path)
    args = parser.parse_args()
    rows = groups(table(BASE, 'data/codex_remap_gfx1201.csv'), 'case', 'launches')
    wanted = {(name, '96') for name in CASES} | {('q128', '384'), ('gate128', '384')}
    require(set(rows) == wanted, 'timing frame')
    slots = sum(timed(entries, launches, args.baseline / name if args.baseline else None)
                for (name, launches), entries in rows.items())
    print('slots', slots, '95% ranks', {count: interval_ranks(count) for count in (80, 30)})
    elements = 0
    for name, case in CASES.items():
        for capacity in (64, 32):
            print('forecast', name, capacity, *forecast(case, capacity))
        if args.baseline:
            elements += validate(args.baseline / name, case)
    if args.baseline:
        print('equal off/panel elements', elements)


if __name__ == '__main__':
    main()
