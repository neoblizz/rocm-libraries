#!/usr/bin/env python3
"""Usage: codex_review_xcc.py R22 R48/xcc1 (CPU verification, synthetic 111 only)."""

import argparse
from collections import Counter
from itertools import accumulate
from pathlib import Path
import re

import yaml

from codex_review_evidence import groups
from codex_review_library import digest
from codex_review_panel3 import incumbent_code, inputs, read
from codex_review_queue import check_transfers, dist, require
from codex_review_records import IDS, call, problem


ARCHIVE = 'b7bca3955996cc8d29962cc78e4af238f12d09104189471e8655e0c96782bc9c'
FIELDS = ('Correlation_Id Dispatch_Id Agent_Id Queue_Id Process_Id Thread_Id Grid_Size Kernel_Id Kernel_Name '
          'Workgroup_Size LDS_Block_Size Scratch_Size VGPR_Count Accum_VGPR_Count SGPR_Count Counter_Name '
          'Counter_Value Start_Timestamp End_Timestamp').split()
NAMES = {f'PT_{kind}_X{part}' for kind in ('C', 'W') for part in range(8)}
GRIDS = (14, 15, 16, 304)


def schema(path):
    config = yaml.safe_load(path.read_text())['rocprofiler-sdk']
    require(config['counters-schema-version'] == 1 and len(config['counters']) == 16, 'counter schema')
    names = set(NAMES)
    for spec in config['counters']:
        name = spec['name']
        names.remove(name)
        event = 'SQ_INSTS_MFMA' if name[3] == 'C' else 'SQ_WAVES'
        expression = f'reduce(select({event},[DIMENSION_XCC=[{name[-1]}]]),sum)'
        require(spec['definitions'] == [{'architectures': ['gfx942'], 'expression': expression}], name)
    require(not names, 'missing XCC')


def counts(records):
    require(len(records) == 16 and {row['Counter_Name'] for row in records} == NAMES, 'counter coverage')
    for field in FIELDS:
        if field not in ('Counter_Name', 'Counter_Value'):
            require(len({row[field] for row in records}) == 1 and records[0][field], 'dispatch mismatch')
    require(int(records[0]['End_Timestamp']) > int(records[0]['Start_Timestamp']) > 0, 'time order')
    values = {}
    for row in records:
        value = row['Counter_Value']
        require(value == '0.00000000e+00' or re.fullmatch(r'\d+(?:\.0+)?', value), 'not an integer count')
        values[row['Counter_Name']] = int(value.split('.')[0])
    return tuple([values[f'PT_{tag}_X{part}'] for part in range(8)] for tag in ('C', 'W'))


def profile(rows, symbol, grid):
    dispatches = groups(rows, 'Dispatch_Id')
    require(list(dispatches) == [(str(num),) for num in range(1, 9)], 'dispatch set or order')
    prefixes = ['__amd_rocclr_fillBuffer'] * 4 + ['void fill_kernel<'] * 3
    for number, prefix in enumerate(prefixes, 1):
        records = dispatches[str(number),]
        require(records[0]['Kernel_Name'].startswith(prefix) and not any(counts(records)[0]), 'setup dispatch')
    records = dispatches['8',]
    info = records[0]
    require(info['Kernel_Name'] == symbol and info['Workgroup_Size'] == '256' and
            info['Grid_Size'] == str(256 * grid), 'profiled symbol or grid')
    work, waves = counts(records)
    require(sum(work) == 304 * 2048 and all(value % 2048 == 0 for value in work), 'tile units')
    require(waves == [4 * workers for workers in dist(grid)], 'physical wave counts')
    return [value // 2048 for value in work]


def aligned_victims(work, grid):
    prefix = list(accumulate((jobs - 38 for jobs in work), initial=0))
    require(prefix[-1] == 0, 'total work')
    stolen = [value - min(prefix) for value in prefix[:-1]]
    check_transfers(304, grid, stolen)
    require([38 - theft + stolen[(home + 1) % 8] for home, theft in enumerate(stolen)] == work, 'tile balance')
    return stolen


def bound(work, grid):
    if grid != 14:
        return 0
    require(work[:5] == [38] * 5 and work[5] > 38 and max(work[6:]) < 38, 'not the two-deficit case')
    return min(38 - max(work[6:]), sum(work[6:]) - 38)


def witness(work, grid):
    """One count assignment attaining the lower bound, not an observed timeline."""
    transfers = bound(work, grid)
    assigned = [[(part, 38 // size)] * size for part, size in enumerate(dist(grid))]
    if grid == 14:
        assigned[5:] = [[(5, 38 - work[6]), (6, 38 + transfers)], [(5, work[6])], [(7, 38 - transfers)]]
    elif grid == 15:
        assigned[7] = [(6, work[7])]
        assigned[6] = [(6, 38 - work[7]), (7, 38)]
        if work[4] == 40:
            assigned[6][1] = (4, 36)
            assigned[4] = [(4, 2), (7, 38)]
    elif grid == 16 and work[4] == 40:
        assigned[4:6] = [[(4, 20), (5, 20)], [(4, 18), (5, 18)]]
    require([len(group) for group in assigned] == dist(grid), 'physical degrees')
    require([sum(jobs for _, jobs in group) for group in assigned] == work, 'physical work')
    workers, loads = Counter(), Counter()
    for group in assigned:
        for home, jobs in group:
            require(jobs > 0, 'empty witness worker')
            workers[home] += 1
            loads[home] += jobs
    require([workers[home] for home in range(8)] == dist(grid), 'logical degrees')
    require([loads[home] for home in range(8)] == [38] * 6 + [38 + transfers, 38 - transfers], 'logical work')
    return transfers


def challenge(rows, symbol, grid):
    edits = [rows[:-1], [*rows, rows[-1]], rows[16:]]
    for field, value in [('Counter_Value', 'nan'), ('Counter_Value', '0'), ('Counter_Name', rows[-2]['Counter_Name']),
                         ('Kernel_Name', 'other'), ('Grid_Size', '0'), ('Dispatch_Id', '7'), ('Agent_Id', 'other')]:
        require(rows[-1][field] != value, 'unchanged control')
        edits.append([*rows[:-1], dict(rows[-1], **{field: value})])
    for mutation in edits:
        try:
            profile(mutation, symbol, grid)
        except ValueError:
            continue
        raise ValueError('unsafe XCC evidence accepted')
    print('counter controls rejected', len(edits))


def verify(root, archive):
    require(digest(archive) == ARCHIVE, 'changed archive')
    emitted, _, commands = inputs(root, 942)
    require(incumbent_code(root, 942, 11) == IDS[0], 'wrong incumbent')
    request = problem(commands[11].replace('-m 2 -n 512 -k 25600 ', '-m 304 -n 1024 -k 16384 '))
    for repeat in (1, 2, 3):
        folder = archive / f'fp_rep{repeat}'
        schema(folder / 'xcc_counters.yaml')
        for cap in GRIDS:
            for arm, offset in [('inc', 0), ('sk4', 2), ('sk4_ws', 3)]:
                item = emitted['11', arm]
                pin = dict(index=str(24 + offset), uid=IDS[offset], name=item['name'], kernel=item['symbol'])
                base = folder / f'G{cap}_{arm}'
                call(base.with_suffix('.log').read_text(), 942, pin, request)
                rows = read(base / 'run_counter_collection.csv', FIELDS)
                grid = 304 if arm == 'inc' else cap
                work = profile(rows, pin['kernel'], grid)
                if arm != 'sk4_ws':
                    require(work == [38] * 8, 'calibration failed')
                    continue
                victims = aligned_victims(work, grid)
                minimum = witness(work, grid)
                require(sum(victims) >= minimum, 'lower bound violated')
                print('rep', repeat, 'cap', cap, 'physical', work, 'lower bound', minimum,
                      'if aligned', victims, 'total', sum(victims))
                if (repeat, cap) == (1, 14):
                    challenge(rows, pin['kernel'], grid)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('archive', type=Path)
    args = parser.parse_args()
    verify(args.root, args.archive)
