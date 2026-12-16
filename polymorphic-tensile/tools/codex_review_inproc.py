#!/usr/bin/env python3
"""Usage: codex_review_inproc.py ARCHIVE GATES COL_GFX1201 E1_GFX1201 (saved logs, CPU only)."""

import argparse
from datetime import datetime
from functools import cache
from hashlib import sha256
from itertools import combinations, product
from math import ceil
from pathlib import Path
import re
from statistics import mean, median

from codex_review_colpins import identities, packets
from codex_review_e1raw import PANEL, dtypes, gate, pin_of, planned, read, request
from codex_review_evidence import geo
from codex_review_graphrows import delta, exact, positive
from codex_review_queue import require


PREFIX = 'uso_col_parity_inproc_'
ORDER = 'OFF ON COL NUL NUL COL ON OFF'.split()
LIBS = ('e1', 'col')
DIAG = 'h10132-kv2048'
HEURISTICS = {'pin10555-70b-gateup-512': 10658, 'pin10555-70b-q-512': 10658,
              'pin10555-8b-q-512': 10615, 'pin10614-kv512': 10430}


@cache
def object_hash(path):
    state = sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            state.update(block)
    return state.digest()


def source(path, cell, solution, lib, rep):
    pin = pin_of(cell)
    name = cell['cell']
    heuristic = HEURISTICS.get(name, pin)
    left, right, dest = [kind.removesuffix('_r') for kind in dtypes(cell)]
    header = (f"# cell={name} M={cell['M']} K={cell['K']} N={cell['N']} a={left} b={right} d={dest} "
              f'solution={request(cell)} rounds=15 lib={lib} ')
    lines = path.read_text().splitlines()
    require(lines[-1] == 'DONE' and lines.count('DONE') == 1 and not any(
        re.search(r'\b(?:ABORT|FAIL|ERROR|INVALID|FAILED)\b', line, re.I) for line in lines), path.name)
    suffix = f'rep={rep} phase=time' if rep else 'phase=probe'
    require(lines[0] == header + suffix, (path.name, 'header'))
    diag = path.with_suffix('.txt.err').read_text()
    require(re.fullmatch(r'Warning: Resource leak detected by SharedSignalPool, 10[3-8] Signals leaked\.\n', diag),
            (path.name, 'stderr'))
    start = 1 if rep else 2
    require(lines[start:start+5] == [f'HEUR off={heuristic} on={heuristic} same=1',
                                     f'HEUR2 uso=2 idx={heuristic} same_as_off=1',
                                     f"POLICY mt_n_min=16 N={cell['N']} pol=1", 'SUPPORTED off=0 on=0 pol=0 nul=0',
                                     f"PIN idx={pin} ws=0 name={solution['kernelName']}"], (path.name, 'binding'))
    valid = [line for line in lines if line.startswith('VALID')]
    require(len(valid) == 3, 'validation count')
    for mode, line in enumerate(valid):
        match = re.fullmatch(rf'VALID uso={mode} maxerr_rel=(\d\.\d{{3}}e-\d{{2}}) pass=1', line)
        require(match and 0 <= float(match[1]) <= 1.001e-4 + (2 ** (-9 if dest == 'f16' else -22)), line)
    return lines, valid


def check_probe(path, cell, solution, lib, folders):
    lines, valid = source(path, cell, solution, lib, None)
    objects = [Path(line.removeprefix('loaded code object ')) for line in lines if line.startswith('loaded ')]
    require(len(objects) == 2 and objects[0].name == 'Kernels.so-000-gfx1201.hsaco'
            and re.fullmatch(r'TensileLibrary_\w+_gfx1201\.co', objects[1].name), 'loaded objects')
    for obj in objects:
        require(obj.parent == folders[lib] and object_hash(folders['e1'] / obj.name) ==
                object_hash(folders['col'] / obj.name), 'object binding')
    markers = ['PROBE_OFF', 'PROBE_ON', 'PROBE_COL']
    relevant = [line.split(' ', 1)[0] for line in lines if line.startswith(('VALID', 'Kernel ', 'PROBE'))]
    require(relevant == ['Kernel', 'VALID'] * 3 + [part for name in markers for part in (name, 'Kernel')],
            'launch/validation order')
    raw = '\n'.join(lines)
    frames = re.split(r'(?m)^Kernel ', raw)
    running = f"Running kernel: {solution['kernelName']} [MatchingTag: ContractionSolution::MatchingTag::Others]"
    require(len(frames) == 7 and raw.count('] internalArgs:') == 6 and lines.count(running) == 6, 'launch count')
    shape = cell['M'], cell['N'], cell['K']
    config = solution['sizeMapping']
    for before, frame, mode in zip(frames[:-1], frames[1:], (0, 1, 2) * 2, strict=True):
        word = [int(cell['word_off'], 0), 1, int(cell['word_' + lib], 0)][mode]
        amount, mapping, shift = (word >> 16) & 255, word >> 29, (word >> 24) & 31
        expected = f'StaggerUMapping: {mapping}, StaggerU: {amount}, StaggerUStrideShift: {shift}'
        require(re.findall('(?m)^StaggerUMapping: .+$', before) == [expected] and
                before.splitlines().count(running) == 1, 'stagger metadata')
        require(frame.count('[64..67] alpha: 00 00 80 3a (0.000976562)') == 1 and
                frame.count('[68..71] beta: 00 00 00 00 (0)') == 1, 'alpha/beta')
        sized = dict(solution, sizeMapping=dict(config, staggerU=amount))
        _, off, col = packets('Kernel ' + frame, sized, shape, [mode])
        require(word == [off, 1, col][mode], 'packet word')
    return valid


def timing(path, cell, solution, lib, rep, probe, seen):
    lines, valid = source(path, cell, solution, lib, rep)
    require(len(lines) == 131 and valid == probe == lines[6:9], (path.name, 'validation mismatch'))
    cal = re.fullmatch(r'CAL iters=(\d+) est_us=(\d+\.\d{3})', lines[9])
    require(cal is not None, 'calibration')
    per_launch = positive(cal[2])
    def iterations(estimate):
        return max(3, min(5000, ceil(10000 / max(.5, estimate))))
    require(iterations(per_launch + .0005) <= int(cal[1]) <= iterations(per_launch - .0005), 'calibration units')
    raw = lines[10:-1]
    signature = tuple(raw)
    require(signature not in seen, 'reused process')
    seen.add(signature)
    off_times, scores, hosts = [], [[], [], []], []
    for index in range(15):
        slots = []
        for pos, label in enumerate(ORDER):
            line = raw[index * len(ORDER) + pos]
            match = re.fullmatch(rf'BLK {index} {pos} {label} (\d+\.\d{{4}}) (\d+\.\d{{4}})', line)
            require(match, (path.name, line))
            gpu = positive(match[1])
            hosts.append(float(match[2]) / gpu)
            slots.append(gpu)
        off, *others = [mean((slots[pos], slots[7-pos])) for pos in range(4)]
        off_times.append(off)
        for values, matched in zip(scores, others, strict=True):
            values.append(delta(matched, off))
    require(max(hosts) < .8, 'host-bound')
    on, column, nul = map(median, scores)
    return dict(off_us=median(off_times), x_vs_off_pct=column, on_vs_off_pct=on, nul_vs_off_pct=nul,
                inproc_floor_pct=median(map(abs, scores[2])), host_ratio=max(hosts))


def acquire(directory, gates, plan, library, folders, seen, diagnostic=False):
    cells = read(directory / 'cells.csv')
    names = [row['name'] for row in cells]
    require(sorted(names) == ([DIAG] if diagnostic else sorted(plan)), 'cell roster')
    checked, result, dates = set(), {}, {'probe': [], 'initial': [], 'extra': []}
    for number, row in enumerate(cells):
        name = row['name']
        cell = plan[name]
        solution = library[pin_of(cell)]
        left, right, dest = dtypes(cell)
        exact(row, N_out=cell['M'], tokens=cell['N'], K=cell['K'], solution_index=request(cell),
              a_type=left, b_type=right, d_type=dest)
        hashes = [gate(gates, cell, arm, solution['kernelName']) for arm in ['OFF', 'COL', 'E1']]
        require(len(set(hashes)) == {'over': 3, 'under': 2, 'null': 1}[cell['cls']] and
                (cell['cls'] == 'over' or hashes[1] == hashes[2]), 'column hashes')
        probes = {}
        for lib in LIBS:
            path = directory / f'probe_{name}_{lib}.txt'
            probes[lib] = check_probe(path, cell, solution, lib, folders)
            checked.add(path)
            dates['probe'].append(path.stat().st_mtime)
        clock = max(dates['probe'])
        runs = {lib: [] for lib in LIBS}
        for rep in range(1, 10):
            for lib in LIBS if (number + rep) % 2 == 0 else LIBS[::-1]:
                path = directory / f'time_{name}_{lib}_r{rep}.txt'
                checked.add(path)
                stamp = path.stat().st_mtime
                require(clock < stamp, (path.name, 'not in runner order'))
                clock = stamp
                dates['initial' if rep <= 3 else 'extra'].append(stamp)
                runs[lib].append(timing(path, cell, solution, lib, rep, probes[lib], seen))
        result[name] = runs
    require(checked == set(directory.glob('*.txt')), 'unexpected input logs')
    for label, stamps in dates.items():
        print(label, len(stamps), *(datetime.fromtimestamp(fn(stamps)).isoformat(timespec='seconds')
                                   for fn in (min, max)))
    print('max host/GPU', round(max(row['host_ratio'] for cell in result.values() for group in cell.values()
                                    for row in group), 5))
    return result


def ratio(first, second):
    return delta(100 + first, 100 + second)


def reduce_runs(groups):
    e1, col = groups
    all_rows = e1 + col
    left, right = [[row['x_vs_off_pct'] for row in values] for values in groups]
    pairs = [ratio(first, second) for first, second in zip(left, right, strict=True)]
    cross = median(ratio(first, second) for first, second in product(left, right))
    same = median(abs(ratio(first, second)) for values in (left, right) for first, second in combinations(values, 2))
    baseline = median(abs(ratio(first['on_vs_off_pct'], second['on_vs_off_pct'])) for first, second in product(e1, col))
    within = median(row['inproc_floor_pct'] for row in all_rows)
    return (dict(off_us=median(row['off_us'] for row in all_rows), f_in_pct=within, f_rep_pct=same, f_x_pct=baseline,
                 tol_pct=max(.3, within, same, baseline), col_vs_off_pct=median(right), e1_vs_off_pct=median(left),
                 e1_vs_col_pct=cross, on_vs_off_pct=median(row['on_vs_off_pct'] for row in all_rows)), pairs)


def rounded(values):
    return {key: round(value, 3) for key, value in values.items()}


def verify(summary, fields, cell, groups):
    count = len(groups[0])
    tolerance = fields['tol_pct']
    target, control, effect = [fields[key + '_pct'] for key in ('e1_vs_off', 'col_vs_off', 'e1_vs_col')]
    kind = cell['cls']
    first = abs(target - (control if kind == 'under' else 0)) <= tolerance
    if kind == 'over' and isinstance(cell['pred_e1_vs_col_pct'], list):
        second = abs(effect - ratio(0, control)) <= tolerance
    else:
        second = effect > tolerance if kind == 'over' else abs(effect) <= tolerance
    exact(summary, cell=cell['cell'], cls=kind, solution=pin_of(cell), runs_e1=count, runs_col=count,
          verdict_e1_vs_off='HELD' if first else 'FALSIFIED', verdict_e1_vs_col='HELD' if second else 'FALSIFIED',
          **rounded(fields), **{key: cell[key] for key in ('word_off', 'word_col', 'word_e1', 'pred_e1_vs_off')})
    for lib, rows in zip(LIBS, groups, strict=True):
        require(summary[lib + '_vs_off_reps'] == ' '.join(f"{row['x_vs_off_pct']:+.2f}" for row in rows), lib)


def interval(values):
    require(len(values) == 9, 'rank interval only for n=9')
    ordered = sorted(values)
    return f'[{ordered[1]:+.3f},{ordered[7]:+.3f}]'


def score(directory, plan, result, count, diagnostic=False):
    if not diagnostic:
        suffix = '_n9.csv' if count == 9 else '.csv'
        runs = read(directory / (PREFIX + 'runs' + suffix))
        summary = read(directory / (PREFIX + 'summary' + suffix))
        require(len(runs) == count * 20 and len(summary) == 10, 'report sizes')
        rows = iter(runs)
    estimates = []
    print('n', count, 'cell, tol, COL/OFF, E1/OFF, E1/COL, paired, E1-only interval, paired interval,',
          'E1-first/second paired, incremental E1/OFF %')
    for number, (name, records) in enumerate(result.items()):
        groups = [records[lib][:count] for lib in LIBS]
        fields, pairs = reduce_runs(groups)
        if not diagnostic:
            for lib, group in zip(LIBS, groups, strict=True):
                for rep, row in enumerate(group, 1):
                    exact(next(rows), cell=name, lib=lib, rep=rep, rounds=15, **rounded(row))
            verify(summary[number], fields, plan[name], groups)
        if name.startswith(('fp8-', 'h10132')):
            estimates.append(fields)
        values = [row['x_vs_off_pct'] for row in groups[0]]
        stats = [fields[key + '_pct'] for key in ('tol', 'col_vs_off', 'e1_vs_off', 'e1_vs_col')]
        line = f'{name:25s}' + ''.join(f' {value:+7.3f}' for value in stats + [median(pairs)])
        if count == 9:
            first = (number + 1) % 2
            print(line, interval(values), interval(pairs),
                  *(f'{median(group):+.3f}' for group in [pairs[first::2], pairs[1-first::2], values[3:]]))
        else:
            print(line)
    if not diagnostic:
        require(len(estimates) == 5, 'repair roster')
        print('repair GM %', {key: round(geo([row[key] for row in estimates]), 4)
                              for key in ('col_vs_off_pct', 'e1_vs_off_pct', 'e1_vs_col_pct')})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('archive', 'gates', 'col', 'e1'):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    folders = {lib: getattr(args, lib).absolute() for lib in LIBS}
    library = identities(folders['col'], PANEL)
    require(library == identities(folders['e1'], PANEL), 'changed device metadata')
    plan = planned()
    seen = set()
    for diagnostic in (False, True):
        directory = args.archive / ('inproc_diag_kv2048' if diagnostic else 'inproc')
        data = acquire(directory, args.gates, plan, library, folders, seen, diagnostic)
        for count in ([9] if diagnostic else [3, 9]):
            score(directory, plan, data, count, diagnostic)
    require(len(seen) == 198, 'timed process count')
    print('198 unique timed processes; 23760 event blocks; 22 separate probes, 132 packet launches')


if __name__ == '__main__':
    main()
