#!/usr/bin/env python3
"""Usage: codex_review_exposure5.py [EXT_REV] — verify S4 publication, not a benchmark."""

import argparse
from collections import Counter
from itertools import product
from math import isfinite
import os
from pathlib import Path
import re
import runpy
from statistics import mean, median, stdev
import struct
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

from codex_review_backtest5 import check
from codex_review_counterguard5 import snapshot_environment
from codex_review_counters5 import stamp, time_of
from codex_review_freeze5 import parse, sha
from codex_review_pub4 import PREFIX, ancestor, git, published
from codex_review_queue import require


PLAN = 'graph/origami/exposure-plan.json'
FORECAST = 'graph/edits/codex-origami-ext-exposure.json'
RAW = 'graph/origami/exposure.txt'
REGISTERED = '440bb777964'
MEASURED = 'cd3fa297ed7'
DIGEST = '558b7e5c7330b384c59791e42aa843c2cce7ba389f11b98e2847e24cf59f43b1'
PITCHES = (4096, 8192)
FLOPS = (0, 16, 128)
LAUNCHES = {4: 16, 32: 4, 256: 1}


def concentration():
    for pitch, pad, mask in product(PITCHES, (0, 128), (0, 31)):
        steps = pitch // 128
        for step in range(steps):
            bins = Counter(((16 * group + row) * ((pitch + pad) // 128) + (step + (group & mask)) % steps) % 32
                           for group, row in product(range(32), range(16)))
            metric = (32 * sum(population ** 2 for population in bins.values()) / 512 ** 2 - 1) / 31
            require(metric == int(not mask and not pad), 'not the predicted concentration')


def trials(lines, size, pitch, pad):
    for intensity, arm in product(FLOPS, range(3)):
        require(next(lines) == f'verified {size} {pitch} {pad} {intensity} {arm}', 'missing gate')
    collected = {intensity: [] for intensity in FLOPS}
    for block, position in product(range(7), range(3)):
        offset = (block + position) % 3
        intensity = FLOPS[offset]
        by_arm = [[], [], []]
        for number, step in enumerate((0, 1, 2, 2, 1, 0)):
            arm = (step + offset) % 3
            label, token = next(lines).rsplit(' ', 1)
            require(label == f'slot {size} {pitch} {pad} {block} {intensity} {number} {arm}' and
                    re.fullmatch(r'(0|[1-9][0-9]*)\.[0-9]{9}', token), 'identity, order or format')
            value = float(token)
            require(0 < value and isfinite(value), 'bad event')
            bits = struct.pack('>f', value * LAUNCHES[size] / 1000)
            require(f'{struct.unpack(">f", bits)[0] * 1000 / LAUNCHES[size]:.9f}' == token, 'event precision')
            by_arm[arm].append(value)
        require(all(len(pair) == 2 for pair in by_arm), 'missing replicate')
        spread, aligned, compute = map(mean, by_arm)
        collected[intensity].append((spread, aligned, compute, abs(by_arm[0][1] / by_arm[0][0] - 1)))
    return collected


def summarize(samples, controls, base):
    spread, aligned, compute, null = zip(*samples, strict=True)
    gaps = [right - left for left, right, *_ in samples]
    relative = [gap / left for gap, left in zip(gaps, spread, strict=True)]
    residual = [gap - abs(right - left) for gap, (left, right, *_) in zip(gaps, controls, strict=True)]
    signal = (sorted(gaps)[1] > 0 and median(relative) > median(null) and median(relative) > stdev(relative)
              and median(residual) > stdev(residual))
    dominant = sum(duration > max(idle[:2]) for duration, idle in zip(compute, base, strict=True))
    return dict(delta=median(relative), gap_us=median(gaps), sd=stdev(relative), signal=signal, null=median(null),
                arithmetic_only_us=median(compute), spread_us=median(spread), aligned_us=median(aligned),
                pad_delta=median(right / left - 1 for left, right, *_ in controls), dominant_blocks=dominant)


def level(lines, size):
    table = {}
    for pitch in PITCHES:
        samples, pad = [trials(lines, size, pitch, extra) for extra in (0, 128)]
        table[str(pitch)] = {str(work): summarize(samples[work], pad[work], samples[0]) for work in FLOPS}
    eligible = [work for work in FLOPS[1:] if min(data[str(work)]['dominant_blocks'] for data in table.values()) >= 6]
    ratios = []
    passed = bool(eligible)
    for pitch, cells in table.items():
        baseline = cells['0']
        passed &= baseline['signal']
        for work in eligible:
            row = cells[str(work)]
            passed &= row['signal'] and 0 < row['gap_us'] < baseline['gap_us']
            if baseline['gap_us'] > 0:
                ratios.append(row['gap_us'] / baseline['gap_us'])
        print(size, pitch, 'delta%, SD pp, pad%, signal, dominance',
              [(round(row['delta'] * 100, 3), round(row['sd'] * 100, 3), round(row['pad_delta'] * 100, 3),
                row['signal'], row['dominant_blocks']) for row in cells.values()])
    return dict(cells=table, eligible=eligible, exposure=median(ratios) if passed else None)


def challenge(target, plan, raw, root):
    project = root / PREFIX
    for name in (*plan['source_sha256'], PLAN, FORECAST):
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(git('show', f'{target.rev}:{PREFIX}{name}'))
    folder = project / 'tools/origami_ext'
    path = root / 'events.txt'
    with patch.dict(os.environ, snapshot_environment(target, root)), patch.object(sys, 'path', [str(folder), *sys.path]):
        reduce_slots = runpy.run_path(str(folder / 'exposure.py'))['reduce_slots']
        path.write_text(raw)
        require(all(row['exposure'] is None for row in reduce_slots(path)['levels'].values()), 'positive control')
        lines = raw.splitlines()
        changes = ((0, lines[0].replace('2026-', '2025-')), (0, lines[0].replace(DIGEST, '0' * 64)),
                   (1, lines[1].replace('1201', '1200')), (2, 'unverified'), (11, lines[12]),
                   (11, lines[11] + '1'), (11, lines[11].rsplit(' ', 1)[0] + ' 0.000000000'),
                   (-3, ''), (-1, lines[-1].replace('rc=0', 'rc=2')), (-1, lines[0]))
        for index, bad in changes:
            altered = list(lines)
            altered[index] = bad
            path.write_text('\n'.join(altered) + '\n')
            try:
                reduce_slots(path)
            except ValueError:
                continue
            raise ValueError('native reducer accepted mutation at ' + str(index))
        print('native faults rejected', len(changes))


def audit(target):
    freeze = published('codex-origami-ext', REGISTERED)
    require(ancestor(freeze.rev, MEASURED) and ancestor(MEASURED, target.rev)
            and sha(freeze.rev, PLAN) == DIGEST == sha(target.rev, PLAN)
            and sha(target.rev, RAW) == sha(MEASURED, RAW), 'history')
    plan, original = map(parse, (freeze.text(PLAN), freeze.text(FORECAST)))
    require(len(plan['source_sha256']) == 6 and all(sha(freeze.rev, name) == sha(target.rev, name) == digest
            for name, digest in plan['source_sha256'].items()), 'source drift')
    require(original['predicted_delta']['plan_sha256'] == DIGEST and original['measured_delta'] is None, 'prior')
    current = parse(target.text(FORECAST))
    check(dict(current, measured_delta=None), original, 'moved prediction')
    concentration()
    raw = target.text(RAW)
    records = raw.splitlines()
    require(len(records) == 1624 and records[-2] == 'complete', 'incomplete')
    label, start, revision, digest = records[0].split(' ')
    idle, status, end, final = records[-1].split(' ')
    require((label, revision, digest, idle, status, final) == ('start', freeze.rev, DIGEST, 'idle', 'rc=0', DIGEST)
            and time_of(revision) < stamp(start) < stamp(end) < time_of(MEASURED), 'registration and completion')
    require(records[1] == 'device gfx1201 32 70226015 70226015 2520000 1259000 8388608', 'device')
    lines = iter(records[2:-2])
    levels = {str(size): level(lines, size) for size in LAUNCHES}
    require(next(lines, None) is None, 'extra events')
    check(current['measured_delta'], dict(start=start, end=end, revision=revision, slots_sha256=sha(MEASURED, RAW),
                                          levels=levels), 'exposure')
    print(start, end, 'admissions', [row['exposure'] for row in levels.values()])
    with TemporaryDirectory() as directory:
        challenge(target, plan, raw, Path(directory))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?', default=MEASURED)
    audit(published('codex-origami-ext', parser.parse_args().revision))
