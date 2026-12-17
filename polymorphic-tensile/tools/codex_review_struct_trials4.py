#!/usr/bin/env python3
"""Usage: codex_review_struct_trials4.py STRUCT_REV [--release] [--batch id|cap|pairs|under|full|all] — CPU only."""

import argparse
from collections import Counter
from datetime import datetime, timezone
from functools import cache
from hashlib import sha256
import math
from pathlib import Path
import re
from statistics import mean, median, stdev
import struct
import subprocess
from tempfile import TemporaryDirectory

import msgpack
import numpy as np

from codex_review_cross4 import read
from codex_review_id4 import near, ordered, timeline
from codex_review_identity4 import LIBRARY
from codex_review_library import LLVM, unbundle
from codex_review_mag import digest
from codex_review_pub4 import PREFIX, ancestor, git, published
from codex_review_queue import require
from codex_review_struct_panel4 import PANEL, PLAN
from codex_review_struct_prices4 import PRIOR, PROPOSAL, arms, evidence


SEALED = 'e2da3598d5a'
REPAIRED = '0fe321ab1b3'
ABI = 'graph/codex-struct/abi.json'
SHORT = {10536, 10580, 10582, 10642, 10650}
DRIVER = 'tools/codex_struct/device.py'
PATCH = 'tools/codex_struct/probe.patch'
PARENT = 'tools/codex_graph2_device/incumbent.cpp'
BUILD = 'graph/codex-struct/build.json'
UNLAUNCHED = 'ac9c8c1c56014b0155cf522cf7825075670d7279726a78593f2674fece957c23'
BUILD_SHA = '0f562e05ddae128a619fddf47d18dba2da9c746e32f1c4f31ccadee4ba292f24'
RAW = 'graph/codex-struct/raw/'
FROZEN = 'graph/edits/codex-struct-frozen.json'
BATCHES = {'id': ('IC', 'IF', 'IU'), 'cap': ('C1', 'C2', 'C3', 'C4', 'C5', 'C6'),
           'pairs': ('K1s', 'K1l', 'K2l', 'K2s', 'K3s', 'K3l'), 'under': ('U1', 'U2', 'U3', 'U4'),
           'full': ('F1', 'F2', 'F3', 'F4', 'F5', 'F6')}


def sha(raw):
    return sha256(raw).hexdigest()


def post(parts):
    return 'direct' if parts == 1 else f'Cijk_SH_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU{parts}_VW4'


def packed(index):
    return 204 if index in SHORT else 208


def kernels(image):
    listing = subprocess.check_output([LLVM / 'llvm-readelf', '-SW', image], text=True)
    data = image.read_bytes()
    for address, size in re.findall(r'\sNOTE\s+[a-f0-9]+\s+([a-f0-9]+)\s+([a-f0-9]+)', listing):
        offset = int(address, 16)
        end = offset + int(size, 16)
        while offset < end:
            name_size, length, kind = struct.unpack_from('<III', data, offset)
            offset += 12
            name = data[offset:offset + name_size]
            offset += (name_size + 3) & ~3
            if kind == 32 and name == b'AMDGPU\0':
                record = msgpack.unpackb(data[offset:offset + length])
                yield from record['amdhsa.kernels']
            offset += (length + 3) & ~3
        require(offset == end, 'invalid note alignment')


def abi(source, pins, release):
    metadata = read(source, ABI)
    name, = [name for name in read(source, BUILD)['objects'] if name.endswith('.co')]
    require(metadata['code_object'] == read(source, BUILD)['objects'][name], 'wrong image')
    wanted = {pin['symbol_sha256']: index for index, pin in pins.items() if index not in (10555, 10591)}
    require(len(wanted) == len(metadata['sizes']) == 13, 'packet count')
    for symbol, index in wanted.items():
        near(metadata['sizes'][str(index)], dict(symbol_sha256=symbol, packed=packed(index), segment=208,
                                                last_offset=packed(index) - 8))
    if not release:
        return
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        bodies = unbundle(LIBRARY / name, 1201, folder)
        text = {}
        for descriptor in kernels(folder / 'bundle.hsaco'):
            kernel = descriptor['.name']
            hashed = sha(kernel.encode())
            if hashed not in wanted:
                continue
            index = wanted[hashed]
            require(index not in text and descriptor['.kernarg_segment_size'] == 208, 'alias or segment drift')
            text[index] = sha(bodies[kernel])
            fields = descriptor['.args']
            layout = {entry['.name']: (entry['.offset'], entry['.size']) for entry in fields}
            near(layout, {'kernel info0': (4, 4), 'kernel info1': (8, 4), 'numWG': (12, 4),
                          'SizesFree0': (16, 4), 'SizesFree1': (20, 4), 'SizesSum0': (28, 4), 'A': (32, 8),
                          'B': (40, 8), 'alpha': (64, 4), 'beta': (68, 4), 'D': (72, 8), 'C': (80, 8),
                          'batchOffsetB': (packed(index) - 8, 8)})
            require(max(entry['.offset'] + entry['.size'] for entry in fields) == packed(index), 'wrong length')
        require(len(text) == len(set(text.values())) == 13, 'missing or duplicate symbol extent')
        print('release metadata: distinct code extents', len(text), 'packed main packet sizes',
              dict(Counter(packed(index) for index in text)))


def plan(cases, pins, fixed):
    recorded = []
    require([label for labels in BATCHES.values() for label in labels] ==
            [label for label, row in cases.items() if row['role'] != 'design'], 'batch assignment/order')
    for batch, labels in BATCHES.items():
        for label in labels:
            row = cases[label]
            pin = pins[row['index']]
            require(row['role'] == ('id' if batch == 'id' else 'test'), 'wrong role')
            groups = (row['rows'] // pin['height']) * (row['cols'] // pin['width'])
            fields = [f'"{batch}"', f'"{label}"', *[str(row[key]) for key in ('rows', 'cols', 'depth', 'parts')],
                      str(groups), str(32 * pin['waves']), str(row['index']), pin['uid'] + 'ULL',
                      '"' + pin['symbol_sha256'] + '"', '"' + post(row['parts']) + '"']
            words = [str(level['word']) for level in arms(row, pin)]
            if fixed:
                fields.insert(8, str(packed(row['index'])))
            recorded.append('{' + ', '.join(fields) + ', {' + ', '.join(words) + '}},')
    return '\n    '.join(recorded).encode('ascii')


def sealed(source, release=False):
    pins, cases, _, _ = evidence(source)
    initial = published('codex-struct', SEALED)
    timeline(initial, ((SEALED, (BUILD, PATCH)),), start=PRIOR)
    fixed = ancestor(REPAIRED, source.rev)
    require(ancestor(SEALED, source.rev) and digest(source, BUILD) == (BUILD_SHA if fixed else UNLAUNCHED), 'wrong build')
    if fixed:
        timeline(source, ((REPAIRED, (ABI,)),), start=SEALED)
        require(digest(source, ABI) == read(source, BUILD)['abi'], 'wrong ABI manifest')
    manifest = read(source, BUILD)
    design = plan(cases, pins, fixed)
    with TemporaryDirectory() as directory:
        parent = Path(directory) / 'incumbent.cpp'
        parent.write_text(source.text(PARENT))
        patched = subprocess.run(['patch', '--silent', '--batch', '--fuzz=0', '-o', '-', parent],
                                 input=source.text(PATCH).encode(), cwd=directory, check=True, capture_output=True)
        require(patched.stdout.count(b'@PANEL@') == 1, 'not the expected template')
        generated = patched.stdout.replace(b'@PANEL@', design)
    near(manifest, dict(parent=digest(source, PARENT), patch=digest(source, PATCH), plan=sha(design), probe=sha(generated),
                        prior_commit=published('codex-struct', PRIOR).rev))
    require(len(manifest['objects']) == 8 and re.fullmatch('[0-9a-f]{64}', manifest['binary']), 'binary or object set')
    gate = source.text('graph/codex-mech/gate.txt').splitlines()
    expected = dict(line.split()[1:] for line in gate if line.startswith('OBJECT '))
    require(manifest['objects'] == expected, 'different reference objects')
    if release:
        for name, checksum in expected.items():
            path = (LIBRARY.parents[2] if '/' in name else LIBRARY) / name
            require(sha(path.read_bytes()) == checksum, ('wrong local release', name))
    if fixed:
        abi(source, pins, release)
    print('sealed', len(design.splitlines()), 'bindings; plan/source', sha(design)[:12], sha(generated)[:12],
          'eight release files checked locally', release)
    return cases, pins, manifest


def clocks(revision):
    return [datetime.fromisoformat(value) for value in git('show', '-s', '--format=%aI %cI', revision).decode().split()]


def introduced(source, path):
    history = git('log', '--full-history', '--no-renames', '-m', '--format=%H', '--name-status',
                  PRIOR + '..' + source.rev, '--', PREFIX + path).decode().splitlines()
    entries = [line for line in history if line]
    require(len(entries) == 2 and entries[1] == 'A\t' + PREFIX + path, ('missing or modified evidence', path))
    return entries[0]


@cache
def exact(row_count, column_count, depth):
    positions = np.arange(depth)
    left = 1 + ((positions % 101) < 33)
    right = 1 + ((positions % 103) < 29)
    total = int(left @ right)
    require(total * 35 < 2**24, 'not float32-exact')
    matrix = np.outer(np.arange(column_count) % 5 + 1, np.arange(row_count) % 7 + 1)
    return sha((matrix * (total / 1024.)).astype('<f2').tobytes())


def bindings(row, pin):
    rows, cols, depth = (row[key] for key in ('rows', 'cols', 'depth'))
    groups = rows * cols // (pin['height'] * pin['width'])
    for arm, level in enumerate(arms(row, pin)):
        parts = row['parts'] if arm else 1
        original = 0x22200001 if row['family'] == 'cap' else parts
        scratch = 4 * rows * cols * parts if parts > 1 else 0
        yield ' '.join(map(str, ('BIND', row['name'], arm, rows, cols, depth, row['index'], pin['uid'],
                                 pin['symbol_sha256'], parts, original, level['word'], groups * parts,
                                 32 * pin['waves'], packed(row['index']), scratch, post(parts))))


def validation(lines, row):
    rows, cols, depth = (row[key] for key in ('rows', 'cols', 'depth'))
    elements = rows * cols
    reference = exact(rows, cols, depth)
    forbidden = {sha(bytes(2 * elements)), sha(b'\x55' * (2 * elements)), sha(b'\xff' * (2 * elements))}
    checks = {}
    patterns = ('exact', 'cols') if row['parts'] == 1 else ('exact', 'rows', 'cols')
    for axis in patterns:
        divisor = {'exact': elements, 'cols': cols, 'rows': rows}[axis]
        for arm in (0, 1):
            for trial in (0, 1):
                prefix, count, errors, checksum = next(lines).rsplit(' ', 3)
                require(prefix == f"GATE {row['name']} {arm} {axis} {trial}" and errors == '0', 'validation error')
                require(re.fullmatch('[1-9][0-9]*', count) and 0 < int(count) <= elements and not int(count) % divisor,
                        'nonzero count disagrees with uniformity')
                require(re.fullmatch('[0-9a-f]{64}', checksum) and checksum not in forbidden and
                        ((axis == 'exact') == (checksum == reference)), 'bad digest')
                if trial:
                    require(checks[axis, arm] == (count, checksum), 'prefill changed output')
                checks[axis, arm] = count, checksum
    return checks


def elapsed(text):
    require(re.fullmatch(r'(?:0|[1-9][0-9]*)\.\d{9}', text), 'event syntax')
    value = float(text)
    require(0 < value < math.inf, 'invalid time')
    event_ms, = struct.unpack('f', struct.pack('f', value * .048))
    require(f'{1000 * event_ms / 48:.9f}' == text, 'not a HIP float event mean')
    return value


def metrics(blocks):
    ratios, noise = [], [[], []]
    for pair in blocks:
        require(len(pair) == 2 and all(len(slots) == 2 for slots in pair), 'not two paired mirrors')
        ratios.append(sum(pair[1]) / sum(pair[0]))
        for side, slots in enumerate(pair):
            noise[side].append(200 * abs(slots[0] - slots[1]) / sum(slots))
    floors = list(map(median, noise))
    return dict(ratios=ratios, delta_pct=100 * (median(ratios) - 1), sd_pp=100 * stdev(ratios),
                null_pct=floors, retained=max(floors) <= 5,
                median_us=[median(mean(pair[side]) for pair in blocks) for side in (0, 1)])


def trace(source, batch, stage, cases, pins, manifest):
    path = RAW + batch + '-' + stage + '.txt'
    publication = introduced(source, path)
    raw = source.text(path)
    require(raw.isascii() and raw.endswith('\n') and '\r' not in raw and digest(source, path) == sha(raw.encode()),
            'line endings')
    lines = iter(raw[:-1].split('\n'))
    begin, commit, stamp = next(lines).rsplit(' ', 2)
    require(begin == f'RUN {batch} {stage}' and re.fullmatch('[0-9a-f]{40}', commit), 'not this run')
    start = datetime.fromisoformat(stamp)
    require(start.tzinfo == timezone.utc and stamp == start.isoformat(timespec='seconds'), 'not canonical UTC')
    freeze = published('codex-struct', PRIOR).rev if batch == 'id' else introduced(source, FROZEN)
    require(ancestor(freeze, commit) and ancestor(REPAIRED, commit) and ancestor(commit, publication) and
            commit != publication and max(clocks(freeze) + clocks(commit)) < start < min(clocks(publication)),
            ('not frozen before acquisition and published later', batch, stage))
    driver = published('codex-struct', commit)
    for item in (BUILD, ABI, PATCH, PARENT, PLAN, PANEL, PROPOSAL, *((FROZEN,) if batch != 'id' else ())):
        require(digest(driver, item) == digest(source, item), ('input changed', item))
    require(next(lines) == f"BUILD {BUILD_SHA} {manifest['probe']} {manifest['binary']}" and
            next(lines) == 'IDLE dxg 0' and next(lines) == 'DEVICE gfx1201 32 70226015 70226015 2520000',
            'environment')
    checks, data = {}, {}
    for label in BATCHES[batch]:
        row = cases[label]
        require([next(lines), next(lines)] == list(bindings(row, pins[row['index']])), ('binding', label))
        checks[label] = validation(lines, row)
        counts = [len(checks[label])] * 2
        with_post = row['parts'] > 1
        if stage == 'measure':
            blocks = []
            for block in range(7):
                pair = [[], []]
                for position, side in enumerate(ordered(block)):
                    counts[side] += 52
                    passes = counts[side] if side and with_post else 0
                    fields, value = next(lines).rsplit(' ', 1)
                    require(fields == f'SLOT {label} {block} {position} {side} 48 {counts[side]} {passes}', 'slot')
                    pair[side].append(elapsed(value))
                blocks.append(pair)
            data[label] = blocks
        require(next(lines) == f'END {label} {counts[0]} 0 {counts[1]} {counts[1] if with_post else 0}', 'counts')
    require(next(lines) == 'IDLE dxg 0' and next(lines, None) is None, 'partial or extra batch')
    print(batch, stage, 'run', commit[:11], start.isoformat(), 'published', publication[:11],
          'validated outputs incl prefills', 2 * sum(map(len, checks.values())))
    return dict(commit=commit, start=start, publication=publication, checks=checks, series=data, digest=digest(source, path))


def trials(source, batches, release=False):
    cases, pins, manifest = sealed(source, release)
    data, reports = {}, {}
    same = Counter()
    for batch in batches:
        gate, timed = [trace(source, batch, stage, cases, pins, manifest) for stage in ('gate', 'measure')]
        require(gate['checks'] == timed['checks'] and gate['commit'] == timed['commit'] and
                gate['start'] < timed['start'] and ancestor(gate['publication'], timed['publication']), 'run mismatch')
        for label, checks in gate['checks'].items():
            for axis, arm in checks:
                if arm == 1 and axis != 'exact':
                    same[axis, checks[axis, 0] == checks[axis, 1]] += 1
        reports[batch] = dict(commit=timed['commit'], start=timed['start'].isoformat(),
                              gate_sha256=gate['digest'], timed_sha256=timed['digest'])
        data.update(timed['series'])
    for label, blocks in data.items():
        result = metrics(blocks)
        print(label, 'median us, delta %, SD pp, nulls %, retained', *(round(value, 6) for value in
              (*result['median_us'], result['delta_pct'], result['sd_pp'], *result['null_pct'])), result['retained'])
    print('slots', len(data) * 28, 'retained', sum(metrics(blocks)['retained'] for blocks in data.values()),
          'cross-arm digest equality (not a gate)', dict(same))
    return data, reports


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--release', action='store_true', help='compare installed library bytes; no loading or dispatch')
    parser.add_argument('--batch', choices=(*BATCHES, 'all'), help='default: sealed plan and source only')
    args = parser.parse_args()
    target = published('codex-struct', args.revision)
    if args.batch:
        trials(target, BATCHES if args.batch == 'all' else [args.batch], args.release)
    else:
        sealed(target, args.release)
