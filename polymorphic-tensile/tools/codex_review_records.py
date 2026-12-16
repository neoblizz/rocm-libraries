#!/usr/bin/env python3
"""Usage: codex_review_records.py R22 R20 (CPU controls for the phase 3 log reader)."""

import argparse
from collections import Counter
from math import isclose
from pathlib import Path
import re
import shlex

from codex_review_fe3log import FIELDS, IDS, PREFIX
from codex_review_forecast import FREEZE, geometry
from codex_review_guard import csv_rows, table
from codex_review_phase3 import ARMS, CELLS, check_snapshot, keyed
from codex_review_queue import require
from codex_review_sk4 import show, uid


WIDTH = {'f64_c': 16, 'f64_r': 8, 'i32_r': 4, 'f32_r': 4, 'f16_r': 2, 'bf16_r': 2, 'i8_r': 1,
         'f8_r': 1, 'f8_fnuz_r': 1, 'bf8_fnuz_r': 1}
NORM = {'f64_c': 1e-12, 'f64_r': 1e-12, 'i32_r': 1e-4, 'f32_r': 1e-5, 'f16_r': .01, 'bf16_r': .1,
        'i8_r': .01, 'f8_r': .125, 'f8_fnuz_r': .125, 'bf8_fnuz_r': .25}
LATTICE = {1e-6, 1e-5, 1e-4, 1e-3, 1e-2, .1}
BAD = re.compile(r'(?i)\b(fail\w*|error\w*|exception\w*|abort\w*|mismatch\w*|invalid|segmentation|core dumped|'
                 r'not supported|unsupported|nan|inf(?:inity)?)\b')
LISTING = re.compile(r'^    --(Solution index|Solution UID|Solution name|kernel name): +([^\s]+)$', re.M)
HEAD = re.compile(r'^\[(\d+)\]:(.+)\n    (.+)$', re.M)


def problem(command, rotation=512, timer=0):
    flags = shlex.split(command)

    def value(key):
        require(flags.count(key) == 1, key)
        return flags[flags.index(key) + 1]

    height, width, depth, batch = (int(value(key)) for key in ('-m', '-n', '-k', '--batch_count'))
    require(min(height, width, depth) > 0 and batch == 1, 'bad dimensions')
    trans_a, trans_b = value('--transA'), value('--transB')
    left, right, dest = (value('--' + name + '_type') for name in ('a', 'b', 'd'))
    require(value('--c_type') == dest, 'C type')
    complex_type = dest == 'f64_c'
    bias = 'i32_r' if left == 'i8_r' else dest
    if WIDTH[left] == WIDTH[right] == WIDTH[dest] == 1 and left != 'i8_r':
        bias = 'f16_r'
    expected = dict(transA=trans_a, transB=trans_b, grouped_gemm=0, batch_count=batch,
                    m=height, n=width, k=depth, alpha='(1;0)' if complex_type else 1,
                    lda=height if trans_a == 'N' else depth, stride_a=height * depth,
                    beta='(0;0)' if complex_type else 0, ldb=depth if trans_b == 'N' else width,
                    stride_b=depth * width, ldc=height, stride_c=height * width, ldd=height, stride_d=height * width,
                    a_type=left, b_type=right, c_type=dest, d_type=dest,
                    compute_type='f64_r' if complex_type else value('--compute_type'), scaleA=0, scaleB=0,
                    scaleC=0, scaleD=0, amaxD=0, swizzle_a=int('--swizzleA' in flags), swizzle_b=0,
                    activation_type='none', bias_vector=0, bias_type=bias, aux_type=dest,
                    rotating_buffer=rotation, flush=0, use_gpu_timer=timer)
    operations = (8 if complex_type else 2) * height * width * depth
    nominal = height * depth * WIDTH[left] + depth * width * WIDTH[right] + height * width * WIDTH[dest]
    return {key: str(val) for key, val in expected.items()}, operations, nominal, max(map(NORM.get, (left, right, dest)))


def result(header, body, request, validation, rejected=False):
    expected, operations, nominal, tolerance = request
    names = FIELDS + (' CPU-Gflops CPU-us norm_error atol rtol' if validation else '')
    require(header.split(',') == names.split(), 'unexpected result columns')
    values = re.sub(r'\(([01]),0\)', r'(\1;0)', body).split(',')
    fields = dict(zip(names.split(), values, strict=True))
    for key, wanted in expected.items():
        require(fields[key] == wanted, (key, fields[key], wanted))
    for key in names.split()[len(expected):]:
        if rejected and key in ('atol', 'rtol'):
            continue
        require(re.fullmatch(r'\d+(?:\.\d+)?(?:[eE][+-]?\d+)?', fields[key]), (key, 'not a number'))
    for rate, time in [('hipblaslt-Gflops', 'us')] + ([('CPU-Gflops', 'CPU-us')] if validation else []):
        require(isclose(float(fields[rate]) * float(fields[time]) * 1000, operations, rel_tol=2e-5), (rate, 'units'))
    recovered = float(fields['hipblaslt-GB/s']) * float(fields['us']) * 2**30 / 1e6
    require(isclose(recovered, nominal, rel_tol=2e-5), ('GiB/s', recovered, nominal))
    if rejected:
        require(validation and float(fields['norm_error']) >= tolerance and fields['atol'] == fields['rtol'] == 'failed',
                'not the expected norm/allclose failure')
    elif validation:
        require(0 <= float(fields['norm_error']) < tolerance and
                {float(fields['atol']), float(fields['rtol'])} <= LATTICE, 'reference validation')
    return fields


def human(size):
    for power, unit in enumerate(('B', 'KiB', 'MiB', 'GiB', 'TiB')):
        if size < 1024 ** (power + 1):
            value = f'{size / 1024**power:.2f}' if power else str(size)
            return f'{size} ({value} {unit})'
    raise ValueError('byte count')


def schedule(row, arch, arm, occupancy, cap=None):
    units, tiles, _, _, partial, _, factor = geometry(row, (arch, int(row['cell'])))
    dynamic = arm.startswith('sk4')
    if cap is not None:
        require(dynamic and arch == 942 and row['cell'] == '11' and cap in (14, 15, 16), 'fingerprint')
        tiles, factor = 304, 1
    if dynamic:
        items = tiles * factor
        grid = min(items, units * occupancy) if cap is None else cap
        reduction, split = 'tree', max(factor, 2)
        split_tiles = tiles if factor > 1 else 0
        slots = split_tiles * split
    else:
        require(arm == 'sk3', 'static arm')
        grid = int(row['sk_grid'])
        items = tiles
        parallel = row['reduction'] == 'parallel'
        reduction, split = ('parallel(DP)', grid // tiles) if parallel else ('tree', 1)
        split_tiles = split if parallel else min(tiles, grid + tiles % grid)
        slots = grid if tiles % grid else 0
    workspace = human(slots * partial)
    fields = dict(reduction=reduction, isDynamic='yes' if dynamic else 'no', selected=grid, final=grid,
                  changedBy='none', tiles=tiles, skTiles=split_tiles, skSplit=split, totalItems=items,
                  partials='yes' if split_tiles else 'no', allocated='yes' if slots else 'no',
                  required=workspace, ideal=workspace, given=workspace, dpOnly='no', source='none',
                  forceDPOnly='no', streamKDP='no')
    if dynamic:
        fields.update({'numQueues(NUM_XCD)': 8, 'dynamicPartialsSlots': slots})
    fields.update(fixedGrid='no', workspaceDPFallback='no', treeBoundsFallback='no', clusterDPMulticast='no')
    return {key: str(val) for key, val in fields.items()}


def check_summary(text, symbol, fields):
    require(text.count('LAUNCH SUMMARY') == 1, 'missing or extra summary')
    before, summary = text.split(f"{PREFIX}  kernel='{symbol}'\n")
    require(not re.search(r'(?m)^    \S+ += |WorkAssignment=|TileProcessingStrategy=', before), 'stray field')
    dynamic = fields['isDynamic'] == 'yes'
    policy = 'DynamicWorkQueue' if dynamic else 'StaticGrid'
    strategy = f'  TileProcessingStrategy=StreamK WorkAssignment={policy} EffectiveWorkAssignment={policy}'
    headings = [strategy, '  mode:', '  grid:', '  tiles:', '  workspace:', '  dp-only:', '  work-queue:']
    if not dynamic:
        headings.append('    NA (work-queues not used)')
    headings.append('  fallbacks:')
    lines = summary.rstrip('\n').splitlines()
    pattern = re.compile(r'    ([\w()]+) += (.+)')
    require([line for line in lines if not pattern.fullmatch(line)] == headings, 'summary framing')
    pairs = [match.groups() for line in lines if (match := pattern.fullmatch(line))]
    require(pairs == list(fields.items()), ('wrong packet', [pair for pair in pairs if pair not in fields.items()]))


def call(block, arch, pin, request, validation=False, summary=None, rejected=False):
    require(len(re.findall(r'^Device ID \d+ : .* gfx' + str(arch) + r'[: ]', block, re.M)) == 1, 'device')
    require(rejected or not BAD.search(block), 'failure text')
    require(len(re.findall(r'^\s*\[\d+\]:', block, re.M)) == len(re.findall(r'^\s*[NTC],', block, re.M)) == 1,
            'wrong result count')
    (number, header, body), = HEAD.findall(block)
    require(number == '0' and len(re.findall(r'--\s*(?:solution|kernel)\b', block, re.I)) == 4, 'listing frame')
    identity = (pin['index'], pin['uid'], pin['name'], pin['kernel'])
    uid(pin['uid'])
    require(re.fullmatch(r'0|[1-9]\d*', pin['index']) and all(identity), 'invalid pin')
    require(LISTING.findall(block) == list(zip(('Solution index', 'Solution UID', 'Solution name', 'kernel name'),
                                              identity, strict=True)), 'wrong listing')
    if summary is not None:
        check_summary(block, pin['kernel'], summary)
    else:
        require(not re.search(r'(?m)LAUNCH SUMMARY|WorkAssignment=|TileProcessingStrategy=|^    \S+ += ', block),
                'unexpected summary')
    return result(header, body, request, validation, rejected)


def inputs(root, arch):
    report = root / 'replay/report.csv'
    check_snapshot(root / 'panel', report)
    emitted = keyed([row for row in csv_rows(report) if row['arch'] == str(arch)], 'cell', 'arm')
    frozen = keyed(table(FREEZE, f'data/feature_enable_p3_frozen_gfx{arch}.csv'), 'cell')
    commands = {int(line.split('|')[0]): line.split('|')[1]
                for line in (root / f'panel/cells{arch}.txt').read_text().splitlines()}
    require(set(commands) == set(CELLS[arch]) and set(frozen) == {(str(cell),) for cell in commands}, 'frame')
    return emitted, frozen, commands


def control(root):
    emitted, frozen, commands = inputs(root, 942)
    fixture = show('468838684b5', 'polymorphic-tensile/tools/fixtures/fe3_cell11_gfx942.log').decode()
    request = problem(commands[11])
    cases = []
    for arm, code in zip(ARMS, IDS, strict=True):
        pin = emitted['11', arm]
        identity = dict(index=str(24 + ARMS.index(arm)), uid=code, name=pin['name'], kernel=pin['symbol'])
        fields = None if arm == 'inc' else schedule(frozen['11',], 942, arm, int(pin['occupancy']))
        for action in (['discover'] if arm == 'inc' else []) + [f'summary {arm}', f'validate {arm}']:
            block = fixture.split(f'## {action} rc=0\n')[1].split('## ')[0]
            validate = action.startswith('validate')
            options = (942, identity, request, validate, None if validate else fields)
            result_row = call(block, *options)
            if arm == 'sk4_ws' and validate:
                for first, second in [(code, '0u0'), ('index: 27', 'index: 26'), ('1e-06,1e-06', '0.055,0.01'),
                                      (',2,51200,', ',1,51200,'), (',512,0,0,', ',512,0,1,'),
                                      (',0,1e-06,', ',1,1e-06,'), (',CPU-us,', ',us,'),
                                      (',' + result_row['CPU-us'] + ',', ',0.1,')]:
                    require(first in block, first)
                    cases.append((block.replace(first, second, 1), options))
                cases.extend([(HEAD.sub('', block), options), (block + 'error\n', options), (block + PREFIX, options),
                              (block + f'    --Solution UID: {code}\n', options)])
            if arm == 'sk4_ws' and not validate:
                cases.extend([(re.sub(r'((?:selected|final) += )96', r'\g<1>192', block), options),
                              (re.sub(r'(numQueues\(NUM_XCD\) += )8', r'\g<1>1', block), options),
                              (re.sub(r'^    required .+\n', '', block, flags=re.M), options),
                              (block.replace(' (384.00 KiB)', ' (384.00 MiB)'), options),
                              (re.sub(r'(^    required .+\n)(    ideal .+\n)', r'\2\1', block, flags=re.M), options)])
    for index, (block, options) in enumerate(cases):
        try:
            call(block, *options)
        except ValueError:
            continue
        raise ValueError(('accepted mutation', index))
    print('phase 3 cell 11: 9 valid calls; rejected', len(cases), 'faults')


def historical(root, archive):
    counts = Counter()
    for arch, cells in CELLS.items():
        emitted, frozen, commands = inputs(root, arch)
        directory = archive / f'run{arch}v4'
        meta = keyed(csv_rows(directory / 'meta.csv'), 'cell')
        for cell in cells:
            fields = schedule(frozen[str(cell),], arch, 'sk3', int(emitted[str(cell), 'sk3']['occupancy']))
            request = problem(commands[cell])
            sections = (directory / f'logs/cell{cell}.log').read_text().split('## ')[1:]
            require(len(sections) == len(set(item.split('\n', 1)[0] for item in sections)), 'duplicate entry')
            for arm in ('inc', 'sk3'):
                pin = emitted[str(cell), arm]
                record = meta[str(cell),]
                for phase in ('summary', 'validate'):
                    failed = (arch, cell, arm, phase) == (942, 38, 'sk3', 'validate')
                    key = f'{phase} {arm} rc={2 if failed else 0}'
                    blocks = [section.split('\n', 1)[1] for section in sections if section.startswith(key + '\n')]
                    if (arch, cell, phase) == (942, 20, 'validate'):
                        require(not blocks and record[arm + '_valid'] == 'skipped(size)', '20 validation status')
                        counts['skipped'] += 1
                        continue
                    require(len(blocks) == 1, (arch, cell, key))
                    try:
                        block, = blocks
                        require(not LISTING.search(block), 'unexpected listing in legacy log')
                        require(failed or not BAD.search(block), 'legacy check failed')
                        (number, header, body), = HEAD.findall(block)
                        require(number == '0', 'legacy row number')
                        result(header, body, request, phase == 'validate', failed)
                        if arm == 'sk3' and phase == 'summary':
                            check_summary(block, pin['symbol'], fields)
                        if failed:
                            require('library index 20, kernel ' + pin['symbol'] in block, 'old failure binding')
                    except ValueError as error:
                        raise ValueError((arch, cell, key, error)) from error
                    counts['expected fail' if failed else phase] += 1
    print('phase 2 row and packet controls only (no per-call listings)', counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('archive', type=Path)
    args = parser.parse_args()
    control(args.root)
    historical(args.root, args.archive)


if __name__ == '__main__':
    main()
