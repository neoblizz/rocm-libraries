#!/usr/bin/env python3
"""Usage: codex_review_exposure5.py [EXT_REV] [--replication] — replay S4 or S6 offline."""

import argparse
from collections import Counter
from itertools import product
from math import isfinite, log1p
import os
from pathlib import Path
import re
import runpy
from statistics import mean, median, stdev
import struct
import sys
from tempfile import TemporaryDirectory
from typing import NamedTuple
from unittest.mock import patch

from scipy.stats import spearmanr

import codex_review_strided5 as strided
from codex_review_backtest5 import check
from codex_review_counterguard5 import snapshot_environment
from codex_review_counters5 import stamp, time_of
from codex_review_freeze5 import parse, sha
from codex_review_pub4 import PREFIX, ancestor, git, published
from codex_review_queue import require


class Study(NamedTuple):
    name: str
    registered: str
    measured: str
    digest: str
    sources: int


EXPOSURE = Study('exposure', '440bb777964', 'cd3fa297ed7',
                 '558b7e5c7330b384c59791e42aa843c2cce7ba389f11b98e2847e24cf59f43b1', 6)
REPLICATION = Study('replication', '9a39eb47abd', '5525990ef7f',
                    '7be58991c24c7b70cab545f0b8ab8d603ce86be084e88731e96e326789101b03', 12)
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


def trials(lines, gate, key, launches):
    for intensity, arm in product(FLOPS, range(3)):
        require(next(lines) == f'verified {gate} {intensity} {arm}', 'missing gate')
    collected = {intensity: [] for intensity in FLOPS}
    for block, position in product(range(7), range(3)):
        offset = (block + position) % 3
        intensity = FLOPS[offset]
        by_arm = [[], [], []]
        for number, step in enumerate((0, 1, 2, 2, 1, 0)):
            arm = (step + offset) % 3
            label, token = next(lines).rsplit(' ', 1)
            require(label == f'slot {key} {block} {intensity} {number} {arm}' and
                    re.fullmatch(r'(0|[1-9][0-9]*)\.[0-9]{9}', token), 'identity, order or format')
            value = float(token)
            require(0 < value and isfinite(value), 'bad event')
            bits = struct.pack('>f', value * launches / 1000)
            require(f'{struct.unpack(">f", bits)[0] * 1000 / launches:.9f}' == token, 'event precision')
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


def level(size, table):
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


def cells(lines, gate, key, launches):
    samples, pad = [trials(lines, f'{gate} {extra}', f'{key} {extra}', launches) for extra in (0, 128)]
    return {str(work): summarize(samples[work], pad[work], samples[0]) for work in FLOPS}


def replication(lines, freeze, plan, prior):
    model = '371a329f7b6'
    require(ancestor(strided.RESULT, model) and ancestor(model, EXPOSURE.measured)
            and ancestor(EXPOSURE.measured, freeze.rev), 'reader chronology')
    for revision, path in [(model, strided.CONSTANTS), (strided.RESULT, strided.RECORD),
                           (strided.RESULT, strided.RAW), (EXPOSURE.registered, 'tools/origami_ext/exposure.py')]:
        require(sha(revision, path) == sha(freeze.rev, path), 'changed prior or gate: ' + path)
    design = parse(freeze.text(strided.RECORD))['design']
    coefficients = parse(freeze.text(strided.CONSTANTS))['address_phase']
    require(prior['model'] == model and prior['pad_pct'] == prior['compute_dominant_pct'] ==
            prior['exposed_fraction'] == 0, 'changed null forecast')
    fields = ('private_mib', 'useful_pitch_bytes', 'rows', 'groups', 'chunk_bytes')
    geometries = list(zip(*(design[key] for key in fields), strict=True))
    tables = {32: {}, 256: {}}
    predicted, observed = [], []
    for geometry, case, forecast in zip(geometries, plan['cases'], prior['cases'], strict=True):
        size, pitch, rows, groups, chunk = geometry
        vectors, remainder = divmod(rows * chunk, 256 * 16)
        require(not remainder and pitch * rows * groups == size << 20, 'invalid geometry')
        check(case, dict(zip(fields, geometry), vectors_per_step_per_lane=vectors), 'private traversal')
        spread, aligned = [strided.exposure(pitch, 0, rows, groups, chunk, mask)[0] for mask in (31, 0)]
        for mask in (31, 0):
            require(not any(strided.exposure(pitch, 128, rows, groups, chunk, mask)), 'padded concentration')
        price = coefficients['mall_excess' if size == 32 else 'dram_excess']
        predicted.append((31 + price * aligned) / (31 + price * spread) - 1)
        check(forecast, dict(pitch=pitch, size_mib=size, spread_C_x31=spread, aligned_C_x31=aligned,
                             zero_math_service_pct=100 * predicted[-1]), 'start price')
        rows_by_work = cells(lines, f'{pitch} {rows} {groups} {chunk}', str(pitch), 4)
        tables[size][str(pitch)] = rows_by_work
        observed.append(rows_by_work['0']['delta'])
    require(all(len(table) == 3 for table in tables.values()), 'missing pitch')
    levels = {str(size): level(size, table) for size, table in tables.items()}
    for size, report in levels.items():
        report['private_controls'] = sum(cell['0']['signal'] for cell in report['cells'].values())
        print(size, 'eligible', report['eligible'], 'gap ratios',
              [[cell[str(work)]['gap_us'] / cell['0']['gap_us'] for cell in report['cells'].values()]
               for work in report['eligible']])
    print('descriptive only: no-math rho, log error, zero', spearmanr(predicted, observed)[0],
          median(abs(log1p(price) - log1p(delta)) for price, delta in zip(predicted, observed, strict=True)),
          median(abs(log1p(delta)) for delta in observed))
    return dict(levels=levels, all_private_controls=all(row['private_controls'] == 3 for row in levels.values()))


def challenge(target, inputs, raw, root, study):
    project = root / PREFIX
    for name in inputs:
        path = project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(git('show', f'{target.rev}:{PREFIX}{name}'))
    folder = project / 'tools/origami_ext'
    path = root / 'events.txt'
    with patch.dict(os.environ, snapshot_environment(target, root)), patch.object(sys, 'path', [str(folder), *sys.path]):
        reduce_slots = runpy.run_path(str(folder / f'{study.name}.py'))['reduce_slots']
        path.write_text(raw)
        require(all(row['exposure'] is None for row in reduce_slots(path)['levels'].values()), 'positive control')
        lines = raw.splitlines()
        changes = ((0, lines[0].replace('2026-', '2025-')), (0, lines[0].replace(study.digest, '0' * 64)),
                   (1, lines[1].replace('1201', '1200')), (2, 'unverified'), (11, lines[12]),
                   (11, lines[11] + '1'), (11, lines[11].rsplit(' ', 1)[0] + ' 0.000000000'),
                   (-3, ''), (-1, lines[-1].replace('rc=0', 'rc=2')), (-1, lines[0]))
        for index, bad in changes:
            require(bad != lines[index], 'inert mutation')
            altered = list(lines)
            altered[index] = bad
            path.write_text('\n'.join(altered) + '\n')
            try:
                reduce_slots(path)
            except ValueError:
                continue
            raise ValueError('native reducer accepted mutation at ' + str(index))
        print('native faults rejected', len(changes))


def audit(target, study):
    freeze = published('codex-origami-ext', study.registered)
    design = f'graph/origami/{study.name}-plan.json'
    forecast = f'graph/edits/codex-origami-ext-{study.name}.json'
    receipt = f'graph/origami/{study.name}.txt'
    require(ancestor(freeze.rev, study.measured) and ancestor(study.measured, target.rev)
            and sha(freeze.rev, design) == study.digest == sha(target.rev, design)
            and sha(target.rev, receipt) == sha(study.measured, receipt), 'history')
    plan, original = map(parse, (freeze.text(design), freeze.text(forecast)))
    require(len(plan['source_sha256']) == study.sources and all(sha(freeze.rev, name) == sha(target.rev, name) == digest
            for name, digest in plan['source_sha256'].items()), 'source drift')
    require(original['predicted_delta']['plan_sha256'] == study.digest and original['measured_delta'] is None, 'prior')
    current = parse(target.text(forecast))
    check(dict(current, measured_delta=None), original, 'moved prediction')
    raw = target.text(receipt)
    records = raw.splitlines()
    require(len(records) == 1624 and records[-2] == 'complete', 'incomplete')
    label, start, revision, digest = records[0].split(' ')
    idle, status, end, final = records[-1].split(' ')
    require((label, revision, digest, idle, status, final) == ('start', freeze.rev, study.digest, 'idle', 'rc=0', study.digest)
            and time_of(revision) < stamp(start) < stamp(end) < time_of(study.measured), 'registration and completion')
    require(records[1] == 'device gfx1201 32 70226015 70226015 2520000 1259000 8388608', 'device')
    lines = iter(records[2:-2])
    inputs = [*plan['source_sha256'], design, forecast]
    if study == REPLICATION:
        results = replication(lines, freeze, plan, original['predicted_delta'])
        inputs.append(strided.RAW)
    else:
        concentration()
        levels = {}
        for size, launches in LAUNCHES.items():
            table = {str(pitch): cells(lines, f'{size} {pitch}', f'{size} {pitch}', launches) for pitch in PITCHES}
            levels[str(size)] = level(size, table)
        results = dict(levels=levels)
    require(next(lines, None) is None, 'extra events')
    check(current['measured_delta'], dict(start=start, end=end, revision=revision,
                                          slots_sha256=sha(study.measured, receipt), **results), 'exposure')
    print(start, end, 'admissions', [row['exposure'] for row in results['levels'].values()])
    with TemporaryDirectory() as directory:
        challenge(target, inputs, raw, Path(directory), study)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?')
    parser.add_argument('--replication', action='store_true')
    args = parser.parse_args()
    study = REPLICATION if args.replication else EXPOSURE
    audit(published('codex-origami-ext', args.revision or study.measured), study)
