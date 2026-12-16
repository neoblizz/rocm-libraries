#!/usr/bin/env python3
"""Usage: codex_review_dev950.py REV R22 IDS950.csv DEV950. CPU trace replay; never dispatches."""

import argparse
from collections import Counter, defaultdict
from math import prod
from pathlib import Path
import re
from statistics import mean, median

from codex_review_evidence import table
from codex_review_graphrows import exact
from codex_review_panel3 import inputs, read
from codex_review_phase3 import ARMS, CELLS, keyed
from codex_review_queue import require
from codex_review_real3 import build
from codex_review_records import call, problem


def log_time(path, pin, request):
    text = path.read_text()
    info = []
    for line in text.splitlines():
        if re.match(r'^[IWEF]\d{8} ', line):
            require(line[0] in 'IW' or re.search(r'output_stream.cpp:\d+\] Opened result file: ', line),
                    'unrecognized profiler error')
            require(not re.search(r'(?i)failed|invalid|error|aborted|exception', line), 'profiler failure')
        else:
            info.append(line)
    fields = call('\n'.join(info) + '\n', 950, pin, request)
    return float(fields['us'])


def dimensions(row, prefix):
    return tuple(int(row[f'{prefix}_Size_{axis}']) for axis in 'XYZ')


def span(records, kernel, grid):
    group, = re.findall(r'_WG(\d+_\d+_\d+)_', kernel)
    threads = prod(map(int, group.split('_')))
    require(len(records) == 550 and len({row['Dispatch_Id'] for row in records}) == 550, 'cold/hot count')
    for key in ('Queue_Id', 'Agent_Id', 'Stream_Id', 'Kernel_Id'):
        require(len({row[key] for row in records}) == 1, key)
    intervals = []
    for row in records:
        exact(row, Kind='KERNEL_DISPATCH', Kernel_Name=kernel)
        require(dimensions(row, 'Workgroup') == (threads, 1, 1), 'wrong workgroup shape')
        require(dimensions(row, 'Grid') == (grid * threads, 1, 1), 'wrong number or shape of workgroups')
        start, end = (int(row[name + '_Timestamp']) for name in ('Start', 'End'))
        require(0 < start < end, 'duration')
        intervals.append((start, end, int(row['Dispatch_Id'])))
    intervals.sort()
    overlaps = []
    for (first, last, index), (next_start, next_end, next_id) in zip(intervals, intervals[1:]):
        require(next_id > index and next_start > first and next_end > last, 'out of order or duplicate')
        require(2 * (last - next_start) < min(last - first, next_end - next_start), 'overlap')
        if last > next_start:
            overlaps.append(last - next_start)
    hot = [end - start for start, end, _ in intervals[50:]]
    return hot, overlaps, (intervals[-1][1] - intervals[50][0]) / 500000


def verify(root, item, pin, request, grid):
    stem = 'c{cell}_{arm}_r{round}_p{pos}'.format(**item)
    exact(item, frame='dev950', index=pin['index'], uid=pin['uid'], n_gemm=550, n_hot=500, wgs=grid)
    host = log_time(root / (stem + '.log'), pin, request)
    files = list((root / stem).glob('**/*kernel_trace.csv'))
    require(len(files) == 1, stem)
    rows = read(files[0])
    require(len({row['Dispatch_Id'] for row in rows}) == len(rows), 'duplicate dispatch')
    standard, other = [], Counter()
    for row in rows:
        if row['Kernel_Name'] == pin['kernel']:
            standard.append(row)
        else:
            name = row['Kernel_Name'].split('(')[0].strip()[:60]
            if name.startswith('Cijk'):
                require('PostGSU' in name, (stem, 'unaccounted contraction'))
            other[name] += 1
    duration, overlaps, elapsed = span(standard, pin['kernel'], grid)
    stats = {
        'dev_mean_us': mean(duration) / 1000, 'dev_min_us': min(duration) / 1000,
        'dev_median_us': median(duration) / 1000, 'host_us': host,
    }
    for key, value in stats.items():
        require(abs(float(item[key]) - value) <= 5.0001e-5, (stem, key))
    exact(item, overlap_pairs=len(overlaps), overlap_max_ns=max(overlaps, default=0),
          other_kernels=';'.join(f'{name}x{count}' for name, count in sorted(other.items())))
    secondary = [name for name in other if name.startswith('Cijk')]
    require(len(secondary) <= 1 and all(other[name] == 550 for name in secondary), stem)
    return stats['dev_mean_us'], host, elapsed, bool(secondary), len(overlaps), max(overlaps, default=0)


def replay(args):
    _, frozen, commands = inputs(args.root, 950)
    library = build(args.ids, 950)
    rows = table(args.revision, 'data/feature_enable_p3_devtime_gfx950.csv')
    keyed(rows, 'cell', 'arm', 'round', 'pos')
    order = ARMS + ARMS[::-1], ARMS[::-1] + ARMS
    schedule = [(str(cell), arm, str(rnd), str(pos)) for cell in CELLS[950]
                for rnd, block in enumerate(order) for pos, arm in enumerate(block)]
    require(len(schedule) == len(rows) == len(list(args.archive.glob('c*_r*_p*.log'))) == 160, 'frame')
    verified = defaultdict(list)
    for record, (key, arm, rnd, pos) in zip(rows, schedule, strict=True):
        exact(record, cell=key, arm=arm, round=rnd, pos=pos)
        cell = int(key)
        pin = library[cell][arm]
        frame = frozen[key,]
        if arm == 'inc':
            grid = int(frame['tiles']) * int(frame['gsu_eff'])
        elif arm == 'sk3':
            grid = int(frame['sk_grid'])
        else:
            grid = int(frame[arm + '_dyn_grid'])
        verified[cell, arm].append(verify(args.archive, record, pin, problem(commands[cell]), grid))
    print('160 records, 88,000 pinned dispatches, 80,000 hot, overlaps and max ns:',
          sum(item[4] for frame in verified.values() for item in frame),
          max(item[5] for frame in verified.values() for item in frame))
    print('cell arm, profiler Δdevice μs, Δhost μs, Δgap μs, Δspan/500 μs, postGSU calls inc/edit')
    for cell in CELLS[950]:
        base = verified[cell, 'inc']
        for arm in ('sk3', 'sk4_ws'):
            edited = verified[cell, arm]
            require(len(base) == len(edited) == 4, 'missing mirror')
            device, host, elapsed = [mean(item[pos] for item in edited) - mean(item[pos] for item in base)
                                     for pos in (0, 1, 2)]
            print(cell, arm, *(f'{value:+.4f}' for value in (device, host, host - device, elapsed)),
                  sum(item[3] for item in base), sum(item[3] for item in edited))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    for name in ('root', 'ids', 'archive'):
        parser.add_argument(name, type=Path)
    replay(parser.parse_args())


if __name__ == '__main__':
    main()
