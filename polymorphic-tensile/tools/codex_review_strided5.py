#!/usr/bin/env python3
"""Usage: codex_review_strided5.py [EXT_REV] — independently replay strided calibration, no device."""

import argparse
from collections import Counter
from hashlib import sha256
from math import gcd, isfinite
from pathlib import Path
import re
from statistics import mean, median, stdev
import subprocess
import sys
from tempfile import TemporaryDirectory

from codex_review_freeze5 import parse
from codex_review_graphrows import Snapshot
from codex_review_pub4 import ancestor, published
from codex_review_queue import require


PLAN = 'f2e020027d9'
RESULT = '72b4131eacc'
SOURCE = 'tools/origami_ext/strided.cpp'
SCRIPT = 'tools/origami_ext/strided.py'
RECORD = 'graph/edits/codex-origami-ext-strided.json'
RAW = 'graph/origami/strided.txt'
CONSTANTS = 'graph/origami/constants-ext.json'


def exposure(pitch, pad, rows, groups, chunk, mask):
    """31*C per step for uniform, complete private rows. Useful pitches are powers of two."""
    count = pitch // chunk
    stride = pitch + pad
    period = 4096 // gcd(stride, 4096)
    require(rows % period == 0 and pitch % chunk == 0 and count >= 32 and count & (count - 1) == 0, 'phase design')
    values = []
    for step in range(count):
        bins = Counter(((row * stride + ((step + (group & mask)) % count) * chunk) // 128) % 32
                       for row in range(period) for group in range(groups))
        values.append(32 * sum(freq ** 2 for freq in bins.values()) / (groups * period) ** 2 - 1)
    return values


def slots(lines, pitch, rows, groups, chunk, pad, shared):
    for mask in (0, 31):
        require(next(lines) == f'verified {pitch} {rows} {groups} {chunk} {pad} {shared} {mask}', 'gate')
    ratios, nulls = [], []
    for block in range(7):
        aligned, spread = [], []
        for slot, mask in enumerate(((31, 0, 0, 31), (0, 31, 31, 0))[block % 2]):
            label, time = next(lines).rsplit(' ', 1)
            require(label == f'slot {pitch} {pad} {shared} {block} {slot} {mask}', 'slot identity')
            require(re.fullmatch(r'(?:0|[1-9][0-9]*)\.[0-9]{9}', time) and 0 < float(time) and isfinite(float(time)),
                    'event grammar')
            (spread if mask else aligned).append(float(time))
        ratios.append(sum(aligned) / sum(spread))
        nulls.append(abs(spread[1] / spread[0] - 1))
    return median(ratios), stdev(ratios), median(nulls), median(ratios[::2]), median(ratios[1::2])


def independent(snapshot):
    require(ancestor('55644bc0ac3', PLAN) and ancestor(PLAN, RESULT) and ancestor(RESULT, snapshot.rev), 'chronology')
    plan = parse(Snapshot(PLAN).text(RECORD))
    current = parse(snapshot.text(RECORD))
    require(plan['measured_delta'] is None and all(current[key] == plan[key] for key in (
        'schema', 'edit_ops', 'nodes', 'edges', 'regime', 'design', 'predicted_delta', 'identification')), 'plan drift')
    design, predicted, measured = plan['design'], plan['predicted_delta'], current['measured_delta']
    raw = snapshot.text(RAW)
    require(sha256(snapshot.text(SOURCE).encode()).hexdigest() == design['source_sha256'] and
            sha256(raw.encode()).hexdigest() == measured['slots_sha256'] and measured['prediction_commit'] == PLAN,
            'source binding')
    constants = parse(snapshot.text(CONSTANTS))['address_phase']
    lines = iter(raw.splitlines())
    require(next(lines) == 'device gfx1201 32 70226015 70226015 2520000 1259000 8388608', 'wrong device')
    dimensions = [design[key] for key in ('useful_pitch_bytes', 'rows', 'groups', 'chunk_bytes', 'private_mib')]
    require(all(len(group) == 6 for group in dimensions), 'probe count')
    prices = {32: [], 256: []}
    for index, (pitch, rows, groups, chunk, size) in enumerate(zip(*dimensions, strict=True)):
        require(pitch * rows * groups == size << 20, 'allocation regime')
        cells = {(pad, shared): slots(lines, pitch, rows, groups, chunk, pad, shared)
                 for pad in (0, 128) for shared in (0, 1)}
        aligned, spread = [exposure(pitch, 0, rows, groups, chunk, mask) for mask in (0, 31)]
        for mask in (0, 31):
            require(not any(exposure(pitch, 128, rows, groups, chunk, mask)), 'nonzero padded concentration')
        require([aligned[0], spread[0]] == [predicted['unpad_C_' + arm + '_times31'][index]
                                           for arm in ('aligned', 'spread')], 'start concentration')
        results = []
        for shared, label in enumerate(('private', 'shared')):
            ratio, sigma, null, even, odd = cells[0, shared]
            pad = cells[128, shared][0] - 1
            require(ratio - 1 > max(sigma, null, abs(pad)), 'failed admission')
            require(round(100 * (ratio - 1), 2) == measured[label + '_pct'][index]
                    and round(100 * sigma, 2) == measured[label + '_sd_pp'][index], 'reported data')
            results.append([round(100 * value, 3) for value in (ratio - 1, even - 1, odd - 1, pad)])
        ratio = cells[0, 0][0]
        denominators = [aligned[0] - ratio * spread[0], mean(aligned) - ratio * mean(spread)]
        require(min(denominators) > 0, 'denominator')
        prices[size].append([31 * (ratio - 1) / denominator for denominator in denominators])
        print(pitch, 'private/shared [delta, even, odd, pad] pp', results, '31*C spread start/mean',
              spread[0], mean(spread))
    require(list(lines) == ['complete', 'idle'], 'partial or trailing acquisition')
    for size, key in [(32, 'mall_excess'), (256, 'dram_excess')]:
        require(len(prices[size]) == 3, 'incomplete level')
        start, average = [median(values) for values in zip(*prices[size])]
        require(abs(start - measured[key]) < 1e-12 and measured[key] == constants[key], 'wrong price')
        print(size, 'private coefficients [registered, step-mean sensitivity]', prices[size], 'medians', start, average)


def guard(snapshot):
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for path in (SOURCE, SCRIPT, RECORD, RAW, 'tools/origami_ext/phase.py'):
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / path).write_text(snapshot.text(path))

        def replay():
            return subprocess.run([sys.executable, '-B', SCRIPT], cwd=folder, capture_output=True, check=False)

        require(replay().returncode == 0, 'positive control')
        raw = snapshot.text(RAW)
        bad = [(RAW, raw.replace('verified', 'failed', 1)), (RAW, raw.replace('31.418748200', '31.418748201', 1)),
               (RAW, raw.replace('31.418748200', '31_4.1', 1)), (RAW, raw.replace('slot 2048 0 0 0 0 31', 'slot', 1)),
               (RAW, raw.replace(raw.splitlines(keepends=True)[7], '', 1)), (RAW, raw + 'idle\n'),
               (RECORD, snapshot.text(RECORD) + '\n'), (SOURCE, snapshot.text(SOURCE) + '\n')]
        for path, changed in bad:
            require(changed != snapshot.text(path), 'inert damage')
            (folder / path).write_text(changed)
            require(replay().returncode != 0, 'native publication accepted corruption')
            (folder / path).write_text(snapshot.text(path))
        print('published replay: valid control, rejected', len(bad), 'faults')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?', default=RESULT)
    args = parser.parse_args()
    snapshot = published('codex-origami-ext', args.revision)
    independent(snapshot)
    guard(snapshot)
