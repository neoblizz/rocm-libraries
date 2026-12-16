#!/usr/bin/env python3
"""Usage: codex_review_prof3.py TRUSTED_REV R22 R48 (CPU mock; 1 if any damaged frame succeeds)."""

import argparse
from contextlib import redirect_stderr, redirect_stdout
import csv
from io import StringIO
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from codex_review_guard import load, write_rows
from codex_review_panel3 import CAPS_V5, inputs, read
from codex_review_xcc import ARCHIVE, digest, require


COMMON = ['bad-grid', 'altered-symbol', 'missing-pin', 'wrong-uid', 'process-failure', 'failed-validation',
          'wrong-shape']
TESTS = {'xcc': COMMON + ['missing-counter', 'duplicate-counter', 'nonfinite-counter', 'extra-gemm'],
         'devtime': COMMON + ['missing-hot', 'extra-hot', 'negative-duration', 'duplicate-dispatch', 'bad-host']}
BOUNDARIES = {'xcc': ['unrelated-gemm', 'wrong-wg-total', 'mixed-queue', 'mixed-agent'],
              'devtime': ['unrelated-gemm', 'wrong-wg-total', 'wrong-grid-xyz', 'wrong-wg-xyz', 'mixed-queue',
                          'mixed-agent', 'blank-dispatch']}


def fake_trace(rows, mutation):
    result = []
    for index, duration in enumerate([7000, 1000, 2000, 3000]):
        start = 100000 + index * 20000
        item = {key: value for key, value in rows[-1].items() if not key.startswith('Counter_')}
        result.append(dict(item, Dispatch_Id=str(index + 1), Start_Timestamp=str(start),
                           End_Timestamp=str(start + duration)))
    if mutation == 'missing-hot':
        result.pop()
    if mutation == 'extra-hot':
        result.append(dict(result[-1], Dispatch_Id='5', Start_Timestamp='180000', End_Timestamp='184000'))
    if mutation == 'negative-duration':
        result[-1]['End_Timestamp'] = '3'
    if mutation == 'duplicate-dispatch':
        result[-1] = result[-2].copy()
    if mutation == 'blank-dispatch':
        result[-1]['Dispatch_Id'] = ''
    if mutation == 'unrelated-gemm':
        result.append(dict(result[-1], Dispatch_Id='5', Kernel_Name='Cijk_unexpected',
                           Start_Timestamp='180000', End_Timestamp='184000'))
    if mutation in ('mixed-agent', 'mixed-queue'):
        result[0]['Agent_Id' if mutation == 'mixed-agent' else 'Queue_Id'] = '999'
    if mutation in ('wrong-grid-xyz', 'wrong-wg-xyz'):
        for item in result:
            for field in ('Grid_Size', 'Workgroup_Size'):
                total = int(item.pop(field))
                second = 2 if field == 'Grid_Size' or mutation == 'wrong-wg-xyz' else 1
                item[field + '_X'] = str(total // second)
                item[field + '_Y'] = str(second)
                item[field + '_Z'] = '1'
    return result


def simulate(command, profile, archive, scenario, **options):
    require('mock-bench' in command and command[0].endswith('/rocprofv3'), 'unrecognized mock invocation')
    index = command[command.index('--solution_index') + 1]
    arm = {'24': 'inc', '27': 'sk4_ws'}[index]
    mutation = scenario if arm == 'sk4_ws' else 'positive'
    folder = Path(command[command.index('-d') + 1])
    folder.mkdir()
    prefix = 'G14' if profile == 'xcc' or options['env'].get('TENSILE_PERSISTENT_MAX_CUS') == '14' else 'G304'
    sample = archive / 'xcc1/fp_rep1' / f'{prefix}_{arm}'
    body = sample.with_suffix('.log').read_text()
    rows = read(sample / 'run_counter_collection.csv')
    if mutation == 'bad-grid':
        for item in rows[-16:]:
            item['Grid_Size'] = '256'
    if mutation == 'altered-symbol':
        body = body.replace(rows[-1]['Kernel_Name'], 'other_kernel')
        for item in rows[-16:]:
            item['Kernel_Name'] = 'other_kernel'
    if mutation == 'wrong-uid':
        body = re.sub(r'(--Solution UID: +)\S+', r'\g<1>0u1234', body)
    if mutation == 'failed-validation':
        body += '\nvalidation FAILED\n'
    if mutation == 'wrong-shape':
        body = body.replace('N,T,0,1,304,1024,16384', 'N,T,0,1,304,1024,16383')
    if mutation == 'bad-host':
        body = re.sub(r'(?m)^(    N,T,.*),[^,\n]+$', r'\1,nan', body)
    if mutation == 'missing-counter':
        rows.pop()
    if mutation == 'duplicate-counter':
        rows.append(dict(rows[-1], Counter_Value='42'))
    if mutation == 'nonfinite-counter':
        rows[-1]['Counter_Value'] = 'nan'
    if mutation == 'extra-gemm':
        rows.extend(dict(item, Dispatch_Id='9') for item in rows[-16:])
    if mutation == 'wrong-wg-total':
        for item in rows[-16:]:
            for column in ('Grid_Size', 'Workgroup_Size'):
                item[column] = str(int(item[column]) * 2)
            if item['Counter_Name'].startswith('PT_W_X'):
                item['Counter_Value'] = str(2 * int(float(item['Counter_Value'])))
    if profile == 'xcc':
        if mutation == 'unrelated-gemm':
            rows.extend(dict(item, Dispatch_Id='999', Kernel_Name='Cijk_unexpected') for item in rows[-16:])
        if mutation in ('mixed-agent', 'mixed-queue'):
            rows[-1]['Agent_Id' if mutation == 'mixed-agent' else 'Queue_Id'] = '999'
        require(options['env']['TENSILE_PERSISTENT_MAX_CUS'] == '14', 'cap not applied')
        write_rows(folder / 'run_counter_collection.csv', rows)
    else:
        write_rows(folder / 'run_kernel_trace.csv', fake_trace(rows, mutation))
    return SimpleNamespace(stdout=body, stderr='', returncode=2 if mutation == 'process-failure' else 0)


def run(driver, profile, directory, archive, request, scenario):
    meta, = read(archive / 'caps/fp14v5/meta.csv')
    if scenario == 'missing-pin':
        meta['sk4_ws_uid'] = ''
    args = [profile, '--bench', 'mock-bench', '--out-dir', str(directory / (profile + scenario))]
    write_rows(directory / 'meta.csv', [meta])
    if profile == 'xcc':
        args += ['--args', request, '--cap', '14', '--counter', 'SQ_INSTS_MFMA']
        if hasattr(driver, 'load_meta'):
            args += ['--meta', str(directory / 'meta.csv'), '--cell', '111']
        for arm in ('inc', 'sk4_ws'):
            args += ['--arm', f"{arm}:{meta[arm + '_index']}:{meta[arm + '_uid']}"]
    else:
        (directory / 'cells.txt').write_text('111|' + request + '|\n')
        args += ['--meta', str(directory / 'meta.csv'), '--cells', str(directory / 'cells.txt'), '--only', '111',
                 '--arms', 'inc,sk4_ws', '--cold', '1', '--hot', '3', '--rounds', '1']
    output, errors = StringIO(), StringIO()

    def mocked(command, **options):
        return simulate(command, profile, archive, scenario, **options)

    with patch.object(driver.subprocess, 'run', mocked), patch.object(sys, 'argv', args), \
            redirect_stdout(output), redirect_stderr(errors):
        try:
            status = driver.main()
        except SystemExit as error:
            status = error.code
    rows = list(csv.DictReader(StringIO(output.getvalue())))
    if scenario == 'positive':
        require(status == 0 and [row['arm'] for row in rows] == (
            ['inc', 'sk4_ws'] if profile == 'xcc' else ['inc', 'sk4_ws', 'sk4_ws', 'inc']),
                (profile, 'positive frame', errors.getvalue()[:260]))
        if profile == 'xcc':
            require(all(sum(float(row[f'PT_C_X{part}']) for part in range(8)) == 622592 for row in rows), 'units')
        else:
            require(all([float(row[key]) for key in ('n_gemm', 'n_hot', 'dev_mean_us', 'dev_median_us',
                                                      'dev_min_us')] == [4, 3, 2, 2, 1] for row in rows), 'units')
    return status, any(row['arm'] == 'sk4_ws' for row in rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('root', type=Path)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--boundaries', action='store_true', help='additional physical-grid and identity tests')
    args = parser.parse_args()
    require(digest(args.archive / 'xcc1') == ARCHIVE and digest(args.archive / 'caps') == CAPS_V5, 'archive changed')
    request = inputs(args.root, 942)[2][11].replace('-m 2 -n 512 -k 25600 ', '-m 304 -n 1024 -k 16384 ')
    failures = 0
    with TemporaryDirectory() as temporary:
        folder = Path(temporary)
        for key, tests in (BOUNDARIES if args.boundaries else TESTS).items():
            driver = load(folder, args.revision, f'bench/remote/fe3_{key}.py')
            params = driver, key, folder, args.archive, request
            run(*params, 'positive')
            accepted, dropped = [], []
            for test in tests:
                status, survived = run(*params, test)
                if not status:
                    (accepted if survived else dropped).append(test)
            failures += len(accepted) + len(dropped)
            print(key, 'positive OK;', len(accepted), 'damaged rows:', accepted, '; partial success:', dropped)
    return int(failures > 0)


if __name__ == '__main__':
    sys.exit(main())
