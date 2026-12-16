#!/usr/bin/env python3
"""Usage: codex_review_column.py ~/pt-data/uso-column-mode

Match the raw launch/gate frames against the full graph-delta design, not
the set of successfully parsed rows. Column tests do not imply row safety.
"""

import argparse
from collections import Counter
import csv
from itertools import product
from pathlib import Path
import re

from codex_review_evidence import GRAPH, RESULTS, groups, table
from codex_review_fp8 import SHAPES, require


SHAPES_COL = {**SHAPES, 'llama3-70b-gateup': (28672, 8192)}
MODES = {'base': '0', 'col': '2', 'map0': '0', 'uso1': '1'}
KEY = 'shape', 'tokens', 'solution_index'


def design(pinned, expanded=False):
    if not pinned:
        return set(product(SHAPES_COL, ('128', '512'), ('-1',)))
    pins = table(GRAPH, RESULTS + 'graph_delta_pins_gfx1201.csv')
    return {(row['name'], tokens, row['solution_index']) for row in pins
            for tokens in (('128', '512') if expanded else (row['tokens'],))}


def read(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def arguments(root, label, arms):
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
    print(label, 'launches', len(rows) * 3, Counter((row['arm'], row['internalArg0']) for row in rows))
    return kernels


def gate_log(root, key, arm, clause, rows):
    shape, tokens, pin = key
    height, depth = map(str, SHAPES_COL[shape])
    path = root / 'gate_logs' / f'{shape}_t{tokens}_s{pin}_{arm}_{clause}.log'
    lines = path.read_text().splitlines()
    require(len(lines) == 4 and len(rows) == 3, path.name)
    for number, (row, line) in enumerate(zip(rows, lines[:3]), 1):
        require((row['N_out'], row['K'], row['uso'], row['rep']) == (height, depth, MODES[arm], str(number)), path.name)
        require(pin == '-1' or row['algo'] == pin, path.name)
        require(row['of'] == (tokens if clause == 'col' else height), path.name)
        expected = 'ALGO {algo} {distinct} of {of} first_diff={first_diff} hash={hash} col0={col0} name={kernel}'
        require(line == expected.format(**row), path.name)
        distinct, first = int(row['distinct']), int(row['first_diff'])
        require(1 <= distinct <= int(row['of']) and ((first == -1) if distinct == 1 else 0 < first < int(row['of'])),
                path.name)
    require(len(set(lines[:3])) == 1, path.name)
    passed = int(rows[0]['distinct'] == '1')
    expected = (f'SUMMARY mode={clause} dtype=f16/f16/f16 layout=TN uso={MODES[arm]} fill=narrow '
                f'M={height} K={depth} N={tokens} ran=1 uniform={passed} nonuniform={1 - passed} refused=0')
    require(lines[-1] == expected, path.name)
    return rows[0]


def gates(root, label):
    pinned = label == 'pin'
    arms = set(MODES) if pinned else set(MODES) - {'map0'}
    kernels = arguments(root, label, arms)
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


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    args = parser.parse_args()
    for cohort in ('pin', 'heur'):
        gates(args.root, cohort)
