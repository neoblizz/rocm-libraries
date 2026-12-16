#!/usr/bin/env python3
"""Usage: codex_review_dynamic.py TRUSTED_REV R22 RUN942V4/logs/cell11.log [--design|--protocol] (synthetic only)."""

import argparse
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import re
from statistics import mean, pstdev
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from codex_review_fe2 import SUMMARY, replace_once
from codex_review_forecast import FREEZE
from codex_review_guard import csv_rows, load, table, write_rows
from codex_review_phase3 import ARMS, CELLS, check_snapshot, keyed
from codex_review_queue import require


FIELDS = {'selected': '16', 'final': '7', 'changedBy': 'workspaceDPFallback', 'tiles': '7',
          'skTiles': '0', 'skSplit': '2', 'totalItems': '16', 'partials': 'no', 'allocated': 'no',
          'given': '0 (0 B)', 'required': '0 (0 B)', 'dpOnly': 'yes', 'numQueues(NUM_XCD)': '1',
          'dynamicPartialsSlots': '0', 'workspaceDPFallback': 'yes', 'treeBoundsFallback': 'yes',
          'isDynamic': 'no', 'reduction': 'parallel(DP)'}
OTHERS = ('requested', 'effective', 'conflict', 'summary-kernel', 'time-kernel', 'time-name', 'time-uid',
          'time-index', 'validate-kernel', 'validate-uid', 'time-summary', 'no-queue')
DESIGNS = ('flat', 'linear', 'quadratic', 'shifted', 'outlier')
REPLACEMENTS = {'tolerance': ('atol', '.055'), 'loose': ('rtol', '.5'), 'zero-tol': ('atol', '0'),
                'bad-cpu': ('CPU-us', '-1'), 'cpu-units': ('CPU-Gflops', '1e-9'), 'stride': ('lda', '1'),
                'swizzle': ('swizzle_a', '1'), 'rotating': ('rotating_buffer', '0'), 'timer': ('use_gpu_timer', '1'),
                'bytes': ('hipblaslt-GB/s', '1e-9')}
PROTOCOL = (*REPLACEMENTS, 'zero-uid', 'overflow-uid', 'collision', 'coherent-grid', 'inconsistent-slots',
            'error-status', 'time-kernel', 'validate-uid')


def scope(panel, rows, driver, reducer):
    for arch, cells in CELLS.items():
        names = reducer._expected_names(panel / f'logic{arch}', panel / f'names{arch}.csv')
        lines = (panel / f'cells{arch}.txt').read_text().splitlines()
        require(names.keys() == set(cells) and len(lines) == len(cells), 'manifest')
        for line in lines:
            cell, args, reason, inc, _, edits, invalid = driver.parse_cell_line(line)
            require(args and not reason and not invalid and {'inc': inc, **dict(edits)} == names.pop(cell), 'arms')
            require(tuple(arm for arm, _ in edits) == ARMS[1:], 'order')
            for arm, name in [('inc', inc), *edits]:
                row = rows[str(arch), str(cell), arm]
                normalized = reducer._kernel_ident(name)
                if arm == 'inc':
                    normalized, count = re.subn(r'_GSUn?\d+(?=_)', '', normalized)
                    require(count == 1, 'GSU token')
                require(row['name'] == name and normalized == reducer._kernel_ident(row['symbol']), 'symbol')
    print('verified handoff: 24 command lines, 72 edited names and symbols, 24 additional incumbent GSU tokens')


def set_field(text, key, value):
    return replace_once(text, rf'(?m)^(\s+{re.escape(key)}\s*=\s*).+$', rf'\g<1>{value}')


def synthetic_us(case, index):
    block, pos = divmod(index, 8)
    if case == 'linear':
        return 100 + pos
    if case in ('quadratic', 'shifted'):
        return 100 + (pos - 3.5) ** 2 + (4 if case == 'shifted' and block % 2 else 0)
    return 80 if case == 'outlier' and index == 3 else 100


def check_design(case, output, rows):
    slots = csv_rows(output / 'timing.csv')
    require(len(slots) == 32, 'design length')
    samples = {arm: [] for arm in ARMS}
    for index, row in enumerate(slots):
        block, pos = divmod(index, 8)
        order = (0, 1, 2, 3, 3, 2, 1, 0) if not block % 2 else (1, 2, 3, 0, 0, 3, 2, 1)
        require((int(row['block']), int(row['pos']), row['arm']) == (block, pos, ARMS[order[pos]]), 'design')
        require(float(row['us']) == synthetic_us(case, index), 'mock time')
        samples[row['arm']].append(float(row['us']))
    edited = samples['sk4_ws']
    for label in ('inc', 'sk4'):
        reference = samples[label]
        delta = mean(edited) / mean(reference) - 1
        minimum = min(edited) / min(reference) - 1
        pairs = [sum(edited[pos:pos + 2]) / sum(reference[pos:pos + 2]) - 1 for pos in range(0, 8, 2)]
        nulls = [max(abs(series[pos + 1] / series[pos] - 1) for pos in range(0, 8, 2))
                 for series in (reference, edited)]
        verdict = 'not gated'
        if label == 'inc':
            result = rows['sk4_ws',]
            verdict = result['guard']
            require(all(float(result[key]) == round(expected, 4) for key, expected in
                        [('meas_delta_mean', delta), ('meas_delta_mincall', minimum),
                         ('block_ratio_sd', pstdev(pairs)), ('floor_used', max(.01, nulls[0]))]), 'reduction')
        print(case, 'S/' + label, 'mean/min/pair mean/ref null/S null (%)',
              *[round(100 * value, 3) for value in [delta, minimum, mean(pairs), *nulls]],
              'blocks', [round(100 * value, 3) for value in pairs], verdict)


def run_case(root, panel, driver, reducer, blocks, pins, case):
    applied = False
    position = 0
    indices = {arm: 37 + pos for pos, arm in enumerate(ARMS)}
    identifiers = {arm: '0uR2vpeV1pA' + digit for arm, digit in zip(ARMS, 'pqrs', strict=True)}
    if case in ('zero-uid', 'overflow-uid', 'collision'):
        identifiers['sk4_ws'] = {'zero-uid': '0u0', 'overflow-uid': '0uzzzzzzzzzzz',
                                 'collision': identifiers['sk4']}[case]

    def bench(command, env=None, timeout=900):
        nonlocal applied, position
        index = 37 if 'all' in command else int(command[command.index('--solution_index') + 1])
        if index in (41, 42):
            require(command[0] == 'mock' and command[command.index('-i') + 1] == '1'
                    and '--print_kernel_info' in command, 'not a bounded identity probe')
            return 1, '', 'index not present in scoped fixture', 0
        require(37 <= index <= 40 and command[0] == 'mock', 'not a bound mock call')
        arm = ARMS[index - 37]
        if arm == 'sk4_ws' and case in ('zero-uid', 'overflow-uid', 'collision'):
            applied = True
        count = int(command[command.index('-i') + 1])
        stage = ('validate' if '--verify_strict' in command else 'summary' if env and 'TENSILE_DB' in env
                 else 'time' if count > 20 else 'bind')
        key = ('validate' if stage == 'validate' else 'summary') + (' inc' if arm == 'inc' else ' sk3')
        result = blocks[key].split(SUMMARY)[0].strip() + '\n'
        listing = (f"    --Solution index: {index}\n    --Solution UID:   {identifiers[arm]}\n"
                   f"    --Solution name:  {pins[arm]['name']}\n    --kernel name:    {pins[arm]['symbol']}\n")
        error = ''
        if arm != 'inc' and stage == 'summary':
            error = SUMMARY + blocks['summary sk3'].split(SUMMARY)[1]
            error = re.sub(r"kernel='\w+'", f"kernel='{pins[arm]['symbol']}'", error)
            if arm.startswith('sk4'):
                error = error.replace('StaticGrid', 'DynamicWorkQueue').replace('parallel(DP)', 'tree')
                for key, value in [('isDynamic', 'yes'), ('skTiles', 8), ('totalItems', 96)]:
                    error = set_field(error, key, value)
                error = error.replace('NA (work-queues not used)',
                                      'numQueues(NUM_XCD)   = 8\n    dynamicPartialsSlots = 96')
        if count >= 20:
            latency = {'inc': 100, 'sk3': 85, 'sk4': 60, 'sk4_ws': 80}[arm]
            if case in DESIGNS and stage == 'time':
                latency = synthetic_us(case, position)
                position += 1
                applied = True
            lines = result.splitlines()
            header, = [pos for pos, line in enumerate(lines) if line.startswith('[0]:transA')]
            row = dict(zip(lines[header][4:].split(','), lines[header + 1].strip().split(','), strict=True))
            traffic = float(row['hipblaslt-GB/s']) * float(row['us'])
            row.update({'hipblaslt-Gflops': str(52428.8 / latency), 'hipblaslt-GB/s': str(traffic / latency),
                        'us': str(latency)})
            lines[header + 1] = '    ' + ','.join(row.values())
            result = '\n'.join(lines) + '\n'
        if arm == 'sk4_ws' and stage == 'summary' and not applied:
            before = error
            if case in FIELDS:
                error = set_field(error, case, FIELDS[case])
            elif case == 'requested':
                error = replace_once(error, ' WorkAssignment=DynamicWorkQueue', ' WorkAssignment=StaticGrid')
            elif case == 'effective':
                error = replace_once(error, 'EffectiveWorkAssignment=DynamicWorkQueue',
                                     'EffectiveWorkAssignment=StaticGrid')
            elif case == 'conflict':
                error += '    final = 0\n    isDynamic = no\n'
            elif case == 'no-queue':
                error = replace_once(error, r'numQueues\(NUM_XCD\).+\n    dynamicPartialsSlots.+',
                                     'NA (work-queues not used)')
            elif case == 'summary-kernel':
                error = error.replace(pins[arm]['symbol'], pins['sk4']['symbol'])
            elif case == 'coherent-grid':
                for key in ('selected', 'final'):
                    error = set_field(error, key, 192)
            elif case == 'inconsistent-slots':
                for key, value in [('skSplit', 6), ('dynamicPartialsSlots', 48), ('totalItems', 48),
                                   ('selected', 48), ('final', 48)]:
                    error = set_field(error, key, value)
            applied = before != error
        if arm == 'sk4_ws' and stage == 'validate' and not applied:
            if case in REPLACEMENTS:
                lines = result.splitlines()
                header, = [pos for pos, line in enumerate(lines) if line.startswith('[0]:transA')]
                fields = dict(zip(lines[header][4:].split(','), lines[header + 1].strip().split(','), strict=True))
                key, value = REPLACEMENTS[case]
                require(fields[key] != value, case)
                fields[key] = value
                lines[header + 1] = '    ' + ','.join(fields.values())
                result = '\n'.join(lines) + '\n'
                applied = True
            elif case == 'error-status':
                error = 'allclose check failed\n'
                applied = True
        if arm == 'sk4_ws' and stage in ('time', 'validate') and case.startswith(stage + '-') and not applied:
            field = case.split('-')[1]
            if field == 'summary':
                error = SUMMARY + blocks['summary sk3'].split(SUMMARY)[1]
                applied = True
            else:
                mapping = {'kernel': (pins[arm]['symbol'], pins['sk4']['symbol']),
                           'name': (pins[arm]['name'], pins['sk4']['name']),
                           'uid': (identifiers[arm], identifiers['sk4']),
                           'index': (f'index: {index}', f"index: {indices['sk4']}")}
                old, new = mapping[field]
                listing = replace_once(listing, re.escape(old), new)
                applied = True
        return 0, result + listing, error, 0

    output = root / case
    argv = ['driver', '--bench', 'mock', '--cells', str(panel / 'cells942.txt'), '--only', '11',
            '--out-dir', str(output)]
    with (redirect_stdout(StringIO()), patch.object(sys, 'argv', argv), patch.object(driver, 'run', side_effect=bench),
          patch.object(driver.time, 'sleep')):
        driver.main()
        args = SimpleNamespace(frozen=root / 'frozen.csv', run=[output], validate=[], out=output / 'report.csv',
                               names=panel / 'names942.csv', logic_dir=panel / 'logic942', min_floor=.01, min_blocks=4)
        reducer.cmd_analyze(args)
    require(applied == (case != 'positive'), ('not exercised', case))
    results = csv_rows(args.out)
    rows = keyed(results, 'arm') if 'arm' in results[0] else {}
    if case == 'positive':
        require({key[0] for key in rows} == set(ARMS[1:]) and len(csv_rows(output / 'timing.csv')) == 32, 'frame')
        require(all(row.get('guard') == 'enable' for row in rows.values()), 'positive control refused')
        require([float(rows[arm,]['edit_mean_us']) for arm in ARMS[1:]] == [85, 60, 80], 'timing')
        print('positive accepted: A/static/Q/S = 100/85/60/80 us; S loses to Q')
    if case in DESIGNS:
        check_design(case, output, rows)
    return rows.get(('sk4_ws',), {}).get('guard') == 'enable'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('r22', type=Path)
    parser.add_argument('log', type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--design', action='store_true')
    modes.add_argument('--protocol', action='store_true')
    args = parser.parse_args()
    panel, report = args.r22 / 'panel', args.r22 / 'replay/report.csv'
    check_snapshot(panel, report)
    blocks = dict(part.split(' rc=0\n', 1) for part in args.log.read_text().split('## ')[1:])
    rows = keyed(csv_rows(report), 'arch', 'cell', 'arm')
    pins = {arm: rows['942', '11', arm] for arm in ARMS}
    frozen, = [row for row in table(FREEZE, 'data/feature_enable_p3_frozen_gfx942.csv') if row['cell'] == '11']
    with TemporaryDirectory() as folder:
        root = Path(folder)
        driver = load(root, args.revision, 'bench/remote/fe2_run.py')
        for dependency in ('logic_param_stats', 'streamk_corpus', 'feature_enable', 'feature_enable_p2'):
            reducer = load(root, args.revision, f'tools/{dependency}.py')
        scope(panel, rows, driver, reducer)
        write_rows(root / 'frozen.csv', [frozen])
        run_case(root, panel, driver, reducer, blocks, pins, 'positive')
        if args.design:
            for case in DESIGNS:
                run_case(root, panel, driver, reducer, blocks, pins, case)
            return 0
        cases = PROTOCOL if args.protocol else [*FIELDS, *OTHERS]
        failures = [case for case in cases if run_case(root, panel, driver, reducer, blocks, pins, case)]
        print('unsafe enables', len(failures), 'of', len(cases), failures)
        print('rejected', sorted(set(cases) - set(failures)))
        return int(bool(failures))


if __name__ == '__main__':
    sys.exit(main())
