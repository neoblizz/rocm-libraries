#!/usr/bin/env python3
"""Usage: codex_review_e1raw.py ARCHIVE BASE_GFX1201 E1_GFX1201 [--reprobe E1G] (CPU-only log replay)."""

import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path
import re
from statistics import mean, median

from codex_review_colpins import PINS, identities, packets
from codex_review_evidence import geo
from codex_review_graphrows import Snapshot, delta, exact, positive
from codex_review_queue import require


FREEZE = '908e3dc289a'
RECORD = 'graph/edits/uso-col-parity-e1-keep-start-count.json'
PANEL = {**PINS, 10614: ('HHS', 730, '0uR2wNK1CaPE', '15c54f54754d4b41', 'Half', 'Half')}
SLOTS = 'OFF COL E1 E1 COL OFF nA nB'.split()
ARMS = 'OFF COL E1 E1 COL OFF OFF OFFc'.split()
ORDER = 'OFF COL E1 OFFc'.split()
BASE = 'uso_col_parity_'
LEAK = 'Warning: Resource leak detected by SharedSignalPool, 2 Signals leaked.'


def read(path):
    with path.open(newline='') as stream:
        reader = csv.DictReader(stream, strict=True)
        names = reader.fieldnames
        require(names and all(names) and len(names) == len(set(names)), path.name)
        rows = list(reader)
        require(rows and all(None not in row and all(row.values()) for row in rows), path.name)
        return rows


def planned():
    cells = json.loads(Snapshot(FREEZE).text(RECORD))['predicted']['cells']
    frame = {item['cell']: item for item in cells}
    require(len(frame) == len(cells) == 10, 'prediction set')
    return frame


def pin_of(cell):
    return 10475 if cell['cell'] == 'gate128' else int(cell['solution'])


def request(cell):
    return -1 if cell['cell'] == 'gate128' else pin_of(cell)


def dtypes(cell):
    return [item + '_r' for item in re.split('/|->', cell['dtype'])]


def trace(raw, cell, symbol, slot=None):
    pin = pin_of(cell)
    require(not re.search(r'(?i)\b(fail(?:ed|ure)?|error|invalid|aborted|refused)\b', raw), 'failed launch')
    for label, value in [('Solution index', pin), ('Solution UID', PANEL[pin][2]), ('kernel name', symbol)]:
        require(re.findall(rf'(?m)^    --{label}: +(.+)$', raw) == [str(value)], (pin, label))
    require(raw.count('Is supported 1 / Total solutions: 1') == 1, 'support')
    pairs = re.findall(r'(?m)^\[0\]:(.+)\n    (.+)$', raw)
    require(len(pairs) == 1 and len(re.findall(r'(?m)^\[\d+\]:', raw)) == 1, 'bench record')
    header, record = [line.split(',') for line in pairs[0]]
    args = dict(zip(header, record, strict=True))
    require(len(args) == len(header) and all(args.values()), 'missing or duplicate bench fields')
    rows, cols, depth = (cell[key] for key in 'MNK')
    left, right, dest = dtypes(cell)
    exact(args, transA='T', transB='N', grouped_gemm=0, batch_count=1, m=rows, n=cols, k=depth,
          alpha=1, beta=0, lda=depth, ldb=depth, ldc=rows, ldd=rows, stride_a=depth * rows,
          stride_b=depth * cols, stride_c=rows * cols, stride_d=rows * cols, a_type=left, b_type=right,
          c_type=dest, d_type=dest, compute_type='f32_r', scaleA=0, scaleB=0, scaleC=0, scaleD=0,
          amaxD=0, swizzle_a=0, swizzle_b=0, activation_type='none', bias_vector=0, use_gpu_timer=0)
    if slot is not None:
        require(raw.count('Adaptive timing: warmup 50ms. Sample 1ms. Measure 150ms (max 800ms).') == 1,
                'wrong clock protocol')
        exact(slot, N_out=rows, tokens=cols, K=depth, a_type=left, b_type=right, d_type=dest,
              **{key: args[key] for key in ['mean_us', 'min_us', 'cv', 'status']})
        require(positive(args['min_us']) <= positive(args['mean_us']) and 0 <= float(args['cv']) < math.inf
                and args['status'] in ('converged', 'stable', 'noisy'), 'invalid time')
        require(int(args['samples']) * int(args['batch']) == int(args['hot_iters']) > 0, 'sample count')


def gate(root, cell, arm, symbol):
    pin, name = pin_of(cell), cell['cell']
    path = root / 'gate' / f'gate_col_{name}_{arm}.txt'
    lines = path.read_text().splitlines()
    library = 'merged' if arm == 'COL' else 'e1'
    mode = 0 if arm == 'OFF' else 2
    require(len(lines) == 8 and lines[0] == f'# cell={name} arm={arm} lib={library} uso={mode} si={request(cell)}',
            (name, arm, 'gate header/repeats'))
    require(path.with_suffix('.txt.err').read_text().splitlines() in ([], [LEAK]), 'unexpected gate diagnostic')
    require(lines[1:7:2] == [f'NONFINITE {pin} 0'] * 3, (name, arm, 'nonfinite'))
    require(len(set(lines[2:7:2])) == 1, (name, arm, 'unstable repeat'))
    count, width, first, digest, kernel = re.fullmatch(
        rf'ALGO {pin} (\d+) of (\d+) first_diff=(-?\d+) hash=([0-9a-f]{{16}}) name=(\S+)', lines[2]).groups()
    require(kernel == symbol and 1 <= int(count) <= int(width) == cell['N'], (name, arm, 'symbol/width'))
    uniform = int(mode == 2 or cell['cls'] == 'null')
    require((count == '1') == bool(uniform) and
            (first == '-1' if uniform else 0 < int(first) < int(width)), (name, arm, 'column clause'))
    dtype = cell['dtype'].replace('->', '/')
    summary = (f"SUMMARY mode=col dtype={dtype} layout=TN uso={mode} fill=wide M={cell['M']} K={cell['K']} "
               f"N={cell['N']} ran=1 uniform={uniform} nonuniform={1-uniform} refused=0 alpha=0.0009765625")
    require(lines[-1] == summary, (name, arm, 'gate dimensions or verdict'))
    return digest


def probes(root, plan, library, packet_only=False):
    raw = (root / (BASE + 'args.raw.log')).read_text()
    segments = re.split(r'(?m)^=== ', raw)
    rows = read(root / (BASE + 'args.csv'))
    require(segments.pop(0) == '' and len(segments) == len(rows) == 40, 'probe frame')
    names, digests = set(), {}
    for row, segment in zip(rows, segments, strict=True):
        name, arm = row['cell'], row['arm']
        cell = plan[name]
        require(arm in ORDER and (name, arm) not in names, 'probe order/alias')
        names.add((name, arm))
        header, text = segment.split('\n', 1)
        require(header == f'{name} si={request(cell)} {arm} ===', header)
        solution = library[pin_of(cell)]
        sizing = solution['sizeMapping']
        symbol = solution['kernelName']
        trace(text, cell, symbol)
        word = cell['word_' + ('off' if arm == 'OFFc' else arm.lower())]
        amount = (int(word, 0) >> 16) & 255
        require(amount == (cell['S_ship'] if arm == 'E1' and cell['cls'] == 'over' else 32), name)
        mode = 0 if arm in ('OFF', 'OFFc') else 2
        exact(row, kernel=symbol, internalArg0=word, StaggerU=amount, strideShift=sizing['staggerStrideShift'],
              StaggerUMapping=0 if mode == 2 else sizing['staggerUMapping'], solution_index=request(cell))
        expected = dict(solution, sizeMapping=dict(sizing, staggerU=amount))
        shape = tuple(cell[key] for key in 'MNK')
        _, off, column = packets(text, expected, shape, (mode,) * 3)
        require(int(word, 0) == (column if mode == 2 else off), 'wrong probe field')
        if arm != 'OFFc' and not packet_only:
            digests[name, arm] = gate(root, cell, arm, symbol)
    if packet_only:
        print('re-probe: 40/40 single-problem logs and 120 packets agree; not new bitwise gates')
        return None
    for name, cell in plan.items():
        hashes = {digests[name, arm] for arm in ORDER[:3]}
        require(len(hashes) == {'null': 1, 'under': 2, 'over': 3}[cell['cls']], (name, 'digest contrast'))
        if cell['cls'] == 'under':
            require(digests[name, 'E1'] == digests[name, 'COL'], name)
    print('40 probes, 120 packets, 30 gates x 3; uniform COL/E1 20/20, OFF 1/10')
    return digests


def timings(root, plan, library):
    csv_rows = read(root / (BASE + 'ab.csv'))
    sidecar = read(root / (BASE + 'ab.kernels.csv'))
    raw = (root / (BASE + 'ab.raw.log')).read_text()
    groups = re.split(r'(?m)^cell ', raw)
    require(groups.pop(0) == '' and len(groups) == 40 and len(csv_rows) == len(sidecar) == 320, 'frame size')
    attempts = (root / (BASE + 'ab.attempts')).read_text().splitlines()
    logs = iter(zip(csv_rows, sidecar, strict=True))
    frames = defaultdict(list)
    for attempt, group in zip(attempts, groups, strict=True):
        name, rep = attempt.split(',')
        cell = plan[name]
        require(int(rep) == len(frames[name]) + 1 <= 4, attempt)
        label, *runs = group.split('hipBLASLt version: ')
        require(label.strip() == f'cell {name} rep={rep}\n{LEAK}'.removeprefix('cell ') and len(runs) == 8,
                (attempt, 'slot frame'))
        pin = pin_of(cell)
        symbol = library[pin]['kernelName']
        block = []
        for pos, run in enumerate(runs):
            row, kernel = next(logs)
            for record in (row, kernel):
                exact(record, cell=name, rep=rep, slot=SLOTS[pos], arm=ARMS[pos], slot_pos=pos,
                      solution_index=request(cell))
            exact(kernel, uid=PANEL[pin][2], kernel=symbol)
            trace(run, cell, symbol, row)
            block.append(row)
        frames[name].append(block)
    require(frames.keys() == plan.keys(), 'missing named cell')
    print('320 host timing calls:', dict(Counter(row['status'] for row in csv_rows)))
    return frames


def reduce_blocks(blocks, metric):
    values = defaultdict(list)
    for block in blocks:
        slots = [float(row[metric]) for row in block]
        off, col, cap = [mean([slots[pos], slots[5-pos]]) for pos in range(3)]
        for name, value in dict(off=off, col_off=delta(col, off), cap_off=delta(cap, off),
                                cap_col=delta(cap, col), null=delta(slots[7], slots[6])).items():
            values[name].append(value)
    return values


def score(root, plan, frames, digests):
    records = read(root / (BASE + 'ab_summary.csv'))
    require(len(records) == 10 and {row['cell'] for row in records} == plan.keys(), 'summary frame')
    results = defaultdict(list)
    for entry in records:
        name = entry['cell']
        cell, blocks = plan[name], frames[name]
        strict = [block for block in blocks if all(row['status'] == 'converged' and float(row['cv']) <= .2
                                                  for row in block)]
        require(len(strict) >= 3, name)
        times, minima = [reduce_blocks(strict, metric) for metric in ('mean_us', 'min_us')]
        floor = median(map(abs, times['null']))
        tol = max(.3, floor)
        off, col, change = [median(times[key]) for key in ('cap_off', 'col_off', 'cap_col')]
        fields = dict(off_mean_us=median(times['off']), floor_pct=floor, tol_pct=tol,
                      col_vs_off_pct=col, e1_vs_off_pct=off, e1_vs_col_pct=change,
                      col_vs_off_min_pct=median(minima['col_off']), e1_vs_off_min_pct=median(minima['cap_off']))
        exact(entry, cls=cell['cls'], rule='STRICT', reps=len(strict), gate_col='1/1', gate_e1='1/1',
              **{key: round(value, 3) for key, value in fields.items()})
        for arm in ORDER[:3]:
            key = arm.lower()
            exact(entry, **{'digest_' + key: digests[name, arm], 'word_' + key: cell['word_' + key]})
        for key, label in [('cap_off', 'e1_vs_off'), ('col_off', 'col_vs_off'), ('cap_col', 'e1_vs_col')]:
            exact(entry, **{label + '_range': f'{min(times[key]):+.2f}..{max(times[key]):+.2f}'})
        target = cell['pred_e1_vs_col_pct']
        held = abs(off - (col if cell['cls'] == 'under' else 0)) <= tol
        if isinstance(target, list):
            second = abs(change - delta(100, 100 + col)) <= tol
            prior = abs(change - delta(100, 100 - target[0])) <= tol
            results['over numeric'].append((second, prior, abs(change - target[0]) <= tol))
        else:
            second = change > tol if cell['cls'] == 'over' else abs(change) <= tol
        exact(entry, verdict_e1_vs_off='HELD' if held else 'FALSIFIED',
              verdict_e1_vs_col='HELD' if second else 'FALSIFIED')
        all_slots = median(reduce_blocks(blocks, 'mean_us')['cap_off'])
        min_delta = median(minima['cap_off'])
        if name.startswith(('fp8-', 'h10132')):
            for key, value in [('COL/OFF', col), ('E1/OFF', off), ('E1/COL', change), ('SLOT', all_slots),
                               ('min', min_delta)]:
                results[key].append(value)
        print(f'{name:25s} {len(strict)}/4 floor {floor:5.2f} COL/OFF {col:+7.3f} E1/OFF {off:+7.3f}',
              f'min {min_delta:+7.3f} all {all_slots:+7.3f} E1/COL {change:+7.3f}')
    print('over numeric: condition, prior reciprocal, literal hits:',
          [sum(group) for group in zip(*results.pop('over numeric'), strict=True)])
    print('five active repair cells, GM of medians %:', {key: round(geo(items), 4) for key, items in results.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('archive', 'merged', 'e1'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--reprobe', type=Path)
    args = parser.parse_args()
    library = identities(args.merged, PANEL)
    require(library == identities(args.e1, PANEL), 'compiled library metadata changed')
    plan = planned()
    digests = probes(args.archive, plan, library)
    if args.reprobe:
        require((args.archive / (BASE + 'args.csv')).read_bytes() ==
                (args.reprobe / (BASE + 'args.csv')).read_bytes(), 'changed argument table')
        probes(args.reprobe, plan, library, packet_only=True)
    frames = timings(args.archive, plan, library)
    score(args.archive, plan, frames, digests)


if __name__ == '__main__':
    main()
