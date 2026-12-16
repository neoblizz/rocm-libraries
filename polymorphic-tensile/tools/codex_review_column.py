#!/usr/bin/env python3
"""Usage: codex_review_column.py ~/pt-data/uso-column-mode [--reported REV] [--build DIR]

Match the raw launch/gate frames against the full graph-delta design, not
the set of successfully parsed rows. Column tests do not imply row safety.
"""

import argparse
from collections import Counter
from copy import deepcopy
import csv
import filecmp
from itertools import product
from pathlib import Path
import re
import subprocess
import zlib

from codex_review_evidence import GRAPH, RESULTS, groups, table
from codex_review_fp8 import SHAPES, require


SHAPES_COL = {**SHAPES, 'llama3-70b-gateup': (28672, 8192)}
MODES = {'base': '0', 'col': '2', 'map0': '0', 'uso1': '1'}
KEY = 'shape', 'tokens', 'solution_index'
SPLITS = {'base': 1, 'uso1': 1, 'b4': 4, 'b8': 8, 'b16': 16, 'b8rt': 8}
GSUC = {'base': 1, 'uso1': 1, 'b4': 4, 'b4c': 4}
OPT_B = {(name, '128', '729') for name in ('llama3-8b-down', 'qwen2.5-7b-down')}
POST = 'Cijk_SH_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU{}_VW4'


def design(pinned, expanded=False):
    if not pinned:
        return set(product(SHAPES_COL, ('128', '512'), ('-1',)))
    pins = table(GRAPH, RESULTS + 'graph_delta_pins_gfx1201.csv')
    return {(row['name'], tokens, row['solution_index']) for row in pins
            for tokens in (('128', '512') if expanded else (row['tokens'],))}


def read(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def compare_summary(revision, label, entries, gate):
    kind = f'gate_{label}_summary' if gate else f'args_{label}'
    if label in ('optb', 'optb4c'):
        kind = label + '_gate_summary'
    expected = []
    for row in entries:
        record = {key: row[key] for key in KEY + ('arm',)}
        record['kernel_mt'], = re.findall(r'_(MT\d+x\d+x\d+)_', row['kernel'])
        if gate:
            record.update({key: row[key] for key in ('clause', 'algo', 'of', 'first_diff', 'hash', 'col0')})
            record.update(reps='3', uniform_all_reps=str(int(row['distinct'] == '1')),
                          max_distinct=row['distinct'], run_to_run_identical='1')
        else:
            record.update({key: row[key] for key in ('N_out', 'K', 'internalArg0', 'StaggerU',
                                                      'strideShift', 'StaggerUMapping')})
        expected.append(record)
    actual = table(revision, RESULTS + f'uso_col_{kind}_gfx1201.csv')
    if gate and actual and 'complete' in actual[0]:
        for record in expected:
            record['complete'] = '1'
    fields = KEY + (('arm', 'clause') if gate else ('arm',))
    require(groups(actual, *fields) == groups(expected, *fields), kind)
    print(kind, 'reconciled', len(actual))


def arguments(root, label, arms, revision):
    base = root / f'uso_col_args_{label}'
    rows = read(base.with_suffix('.csv'))
    raw = base.with_suffix('.raw.log').read_text().split('=== ')
    require(len(raw) == len(rows) + 1, label)
    sections = {}
    fields = 'StaggerUMapping', 'StaggerU', 'strideShift'
    for row, section in zip(rows, raw[1:]):
        key = tuple(row[field] for field in KEY)
        header = f"{row['shape']} t={row['tokens']} si={row['solution_index']} {row['arm']} ===\n"
        require(section.startswith(header), header)
        require((key, row['arm']) not in sections, header)
        word = int(row['internalArg0'], 16)
        words = re.findall(r'internalArgs: (.*?) \((\d+)\)', section)
        require(len(words) == 3 and all(int.from_bytes(bytes.fromhex(encoded), 'little') == int(number) == word
                                        for encoded, number in words), header)
        require(re.findall('^Kernel (\\S+)', section, re.M) == [row['kernel']] * 3, header)
        require((word >> 29, word >> 16 & 255, word >> 24 & 31) == tuple(int(row[field]) for field in fields), header)
        require(word & 65535 == 1, header)
        sections[key, row['arm']] = word
    kernels = {}
    for key, frame in groups(rows, *KEY).items():
        require({row['arm'] for row in frame} == arms, key)
        kernel, = {row['kernel'] for row in frame}
        kernels[key] = kernel
        shipped = sections[key, 'base']
        require(shipped >> 29 == (label == 'pin') and (shipped >> 16 & 255) == 32, key)
        require(sections[key, 'uso1'] == 1, key)
        require(all(sections[key, arm] == (shipped & 0x1fffffff) for arm in arms & {'col', 'map0'}), key)
    require(set(kernels) == design(label == 'pin'), label)
    if revision:
        compare_summary(revision, label, rows, False)
    print(label, 'launches', len(rows) * 3, Counter((row['arm'], row['internalArg0']) for row in rows))
    return kernels


def gate_log(root, key, arm, clause, rows, option_b=False):
    shape, tokens, pin = key
    height, depth = map(str, SHAPES_COL[shape])
    path = root / 'gate_logs' / f'{shape}_t{tokens}_s{pin}_{arm}_{clause}.log'
    if option_b:
        path = root / 'optb_gate_logs' / f'{shape}_{arm}_{clause}.log'
    mode = str(int(arm != 'base')) if option_b else MODES[arm]
    lines = path.read_text().splitlines()
    require(len(lines) == 4 and len(rows) == 3, path.name)
    for number, (row, line) in enumerate(zip(rows, lines[:3]), 1):
        require((row['N_out'], row['K'], row['uso'], row['rep']) == (height, depth, mode, str(number)), path.name)
        require(pin == '-1' or row['algo'] == pin, path.name)
        require(row['of'] == (tokens if clause == 'col' else height), path.name)
        expected = 'ALGO {algo} {distinct} of {of} first_diff={first_diff} hash={hash} col0={col0} name={kernel}'
        require(line == expected.format(**row), path.name)
        distinct, first = int(row['distinct']), int(row['first_diff'])
        require(1 <= distinct <= int(row['of']) and ((first == -1) if distinct == 1 else 0 < first < int(row['of'])),
                path.name)
    require(len(set(lines[:3])) == 1, path.name)
    passed = int(rows[0]['distinct'] == '1')
    expected = (f'SUMMARY mode={clause} dtype=f16/f16/f16 layout=TN uso={mode} fill=narrow '
                f'M={height} K={depth} N={tokens} ran=1 uniform={passed} nonuniform={1 - passed} refused=0')
    require(lines[-1] == expected, path.name)
    return rows[0]


def gates(root, label, revision=None):
    pinned = label == 'pin'
    arms = set(MODES) if pinned else set(MODES) - {'map0'}
    kernels = arguments(root, label, arms, revision)
    rows = read(root / f'uso_col_gate_{label}.csv')
    frames = groups(rows, *KEY)
    require(set(frames) == design(pinned, expanded=True), label)
    totals, token_check, exceptions = Counter(), Counter(), []
    for key, frame in frames.items():
        index, = {row['algo'] for row in frame}
        kernel, = {row['kernel'] for row in frame}
        if key in kernels:
            require(kernels[key] == kernel, key)
        sections = groups(frame, 'arm', 'clause')
        require(set(sections) == set(product(arms, ('col', 'row'))), key)
        checked = {}
        for (arm, clause), section in sections.items():
            entry = gate_log(root, key, arm, clause, section)
            checked[arm, clause] = entry
            uniform = entry['distinct'] == '1'
            totals[arm, clause, uniform] += 1
            if (arm, clause) == ('col', 'row') and uniform:
                exceptions.append((key, index))
        for clause in ('col', 'row'):
            reference = 'map0' if pinned else 'base'
            require(checked['col', clause]['hash'] == checked[reference, clause]['hash'], key)
        if key[1] == '128':
            alternate = frames[key[0], '512', key[2]]
            other = next(row for row in alternate if (row['arm'], row['clause']) == ('col', 'col'))
            token_check[index == other['algo'], checked['col', 'col']['col0'] == other['col0']] += 1
    print(label, 'frames, raw rows, unique indices', len(frames), len(rows), len({row['algo'] for row in rows}))
    print('uniform', sorted(totals.items()), 'mode 2 row passes', exceptions)
    print('same index, same column 0 at N 128 and 512', dict(token_check))
    if revision:
        compare_summary(revision, label, [row for row in rows if row['rep'] == '1'], True)


def post_bodies(library):
    binary, = library.glob('Kernels.*.hsaco')
    info = subprocess.check_output(['readelf', '-SWs', binary], text=True)
    section, address, offset = re.search(r'\[\s*(\d+)\] \.text +PROGBITS +([\da-f]+) +([\da-f]+)', info).groups()
    data = binary.read_bytes()
    bodies = {}
    for split in (4, 8, 16):
        symbol = POST.format(split)
        matches = re.findall(rf'([\da-f]+) +(\d+) FUNC +GLOBAL +PROTECTED +{section} {symbol}$', info, re.M)
        (start, length), = set(matches)
        first = int(start, 16) - int(address, 16) + int(offset, 16)
        bodies[split] = data[first:first + int(length)]
        require(0 < len(bodies[split]) == int(length), symbol)
    return bodies


def verify_build(build, coalesced=False):
    import msgpack

    control = build / 'optb/control'
    library = control / 'library/gfx1201'
    full = build / 'release/Tensile/library/gfx1201'
    metadata, = library.glob('*Alik_Bljk*dat.zlib')
    main = metadata.name.replace('.dat.zlib', '.co')

    def decode(folder):
        return msgpack.unpackb(zlib.decompress((folder / metadata.name).read_bytes()), strict_map_key=False)

    require(filecmp.cmp(library / main, full / main, shallow=False), main)
    bodies = post_bodies(library)
    require(bodies == post_bodies(full), 'post-GSU function bytes')
    baseline = decode(library)
    incumbent = baseline['solutions'][729]
    require(incumbent['index'] == 729 and incumbent['sizeMapping']['globalSplitU'] == 1, 'scoped index')
    require(dict(incumbent, index=10613) == decode(full)['solutions'][729], 'full index')
    asm = control / 'build_tmp/CONTROL'
    sources = {path.relative_to(asm) for path in asm.rglob('*.s')}
    require(len(sources) == 718, 'control assembly count')
    for variant in (('4', '4c') if coalesced else ('4', '8', '16')):
        split = int(variant.rstrip('c'))
        scoped = build / f'optb/gsu{variant}'
        edited = scoped / 'library/gfx1201'
        other = scoped / f'build_tmp/GSU{variant.upper()}'
        require({path.relative_to(other) for path in other.rglob('*.s')} == sources, split)
        require(all(filecmp.cmp(asm / name, other / name, shallow=False) for name in sources), split)
        require({path.name for path in library.iterdir()} == {path.name for path in edited.iterdir()}, split)
        differences = [path for path in library.iterdir() if not filecmp.cmp(path, edited / path.name, shallow=False)]
        require(differences == [metadata], split)
        expected = deepcopy(baseline)
        solution = expected['solutions'][729]
        solution['sizeMapping']['globalSplitU'] = split
        solution['name'] = solution['name'].replace('_GSU1_', f'_GSU{split}_')
        if variant == '4c':
            solution['sizeMapping']['globalSplitUCoalesced'] = True
            solution['name'] = solution['name'].replace('_GSUC0_', '_GSUC1_')
        for predicate in solution['problemPredicate']['value']:
            if predicate['type'] in ('GlobalSplitUCheckMinK', 'WorkgroupNumberCheck'):
                predicate['value'][-1] = split
        require(decode(edited) == expected, ('unexpected metadata change', split))
    print('scoped vs control: identical assembly', len(sources), 'per build, UID', incumbent['solutionUid'],
          'post bodies vs full', {split: len(body) for split, body in bodies.items()})
    return incumbent['kernelName']


def split_launches(log, header, variant, kernel, height, depth, split, packed, repeats=3):
    require(re.findall(r'^loaded code object .*/optb/(\w+)/', log, re.M) == [variant] * 2, header)
    names = [kernel] + ([POST.format(split)] if split > 1 else [])
    require(re.findall(r'^Kernel (\S+)', log, re.M) == names * repeats, header)
    groups_main = height // 64 * 2 * split
    grids = [(128, groups_main)] + ([(256, height // 8)] if split > 1 else [])
    dims = re.findall(r'^ l\((\d+), 1, 1\) x g\((\d+), 1, 1\)', log, re.M)
    require([(int(local), int(grid)) for local, grid in dims] == grids * repeats, (header, 'grids'))
    parts = log.split('\nKernel ')[1:]
    require(len(parts) == len(names) * repeats, (header, 'frames'))
    frames = []
    for position, part in enumerate(parts):
        post = position % len(names) == 1
        required = {'size_0': height, 'size_1': 128, 'size_2': 1, 'alpha': 0x3f800000, 'beta': 0}
        if post:
            required['gsu'] = split
        else:
            required.update(internalArgs=packed, internalArgs1=0x08010008, numWorkGroups=groups_main, size_3=depth)
        fields = re.findall(r'^\[\d+\.\.\d+\] (\w+): ([0-9a-f ]+) \(', part, re.M)
        words = {name: int.from_bytes(bytes.fromhex(raw), 'little') for name, raw in fields}
        require(len(words) == len(fields) and required.items() <= words.items(), (header, 'arguments', position))
        if post:
            require(words['WS'] == frames[-1]['ws_c'] == frames[-1]['ws_d'] != 0, (header, 'workspace'))
        frames.append(words)
    return [{name: val for name, val in frame.items()
             if name not in {'a', 'b', 'ws_d', 'ws_c', 'C', 'D', 'WS'}} for frame in frames]


def option_b(root, revision, kernel, coalesced=False):
    label = 'optb4c' if coalesced else 'optb'
    splits = GSUC if coalesced else SPLITS
    sections = (root / f'uso_col_{label}_ab.args.log').read_text().split('=== ')[1:]
    wanted = {(key[0], arm) for key in OPT_B for arm in splits}
    launches = {}
    for section in sections:
        header, log = section.split('\n', 1)
        shape, arm, suffix = header.split()
        require(suffix == '===' and (shape, arm) in wanted, header)
        wanted.remove((shape, arm))
        height, depth = SHAPES_COL[shape]
        split = splits[arm]
        variant = f'gsu{split}' if split != 1 and arm != 'b8rt' else 'control'
        packed = 0x01200001 if arm == 'base' else split
        if arm == 'b4c':
            variant, packed = 'gsu4c', 0x8004
        launches[shape, arm] = split_launches(log, header, variant, kernel, height, depth, split, packed)
    require(not wanted, wanted)
    for shape, _, _ in OPT_B:
        if coalesced:
            expected = [dict(frame, internalArgs=0x8004) if 'internalArgs' in frame else frame
                        for frame in launches[shape, 'b4']]
            require(expected == launches[shape, 'b4c'], (shape, 'more than bit 15 changed'))
        else:
            require(launches[shape, 'b8'] == launches[shape, 'b8rt'], (shape, 'runtime split'))
    rows = read(root / f'uso_col_{label}_gate.csv')
    by_key = groups(rows, *KEY, 'arm', 'clause')
    gate_arms = set(splits) - ({'base'} if coalesced else {'b8rt'})
    require(set(by_key) == {key + (arm, axis) for key in OPT_B for arm in gate_arms
                            for axis in ('col', 'row')}, 'option B gate design')
    full = groups(read(root / 'uso_col_gate_heur.csv'), *KEY, 'arm', 'clause')
    passed = Counter()
    for key, frame in by_key.items():
        shape, tokens, pin, arm, axis = key
        row = gate_log(root, (shape, tokens, pin), arm, axis, frame, option_b=True)
        require(row['kernel'] == kernel, key)
        if arm in ('base', 'uso1'):
            match = full[shape, tokens, '-1', arm, axis][0]
            require(match['algo'] == '10613' and match['hash'] == row['hash'] and match['kernel'] == kernel, key)
        else:
            require(row['hash'] != by_key[shape, tokens, pin, 'uso1', axis][0]['hash'], key)
            if arm == 'b4c':
                require(row['hash'] != by_key[shape, tokens, pin, 'b4', axis][0]['hash'], key)
        passed[arm, axis] += int(row['distinct'] == '1')
    print('option B uniform', sorted(passed.items()))
    if revision:
        compare_summary(revision, label, [frame[0] for frame in by_key.values()], True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--reported', help='verify published argument and gate summaries at this revision')
    parser.add_argument('--build', type=Path, help='also verify option B, given the column-mode build root')
    args = parser.parse_args()
    for cohort in ('pin', 'heur'):
        gates(args.root, cohort, args.reported)
    if args.build:
        option_b(args.root, args.reported, verify_build(args.build))
