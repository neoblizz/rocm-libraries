#!/usr/bin/env python3
"""Usage: codex_review_guard.py [reviewed-commit] [--logs DIR ...]

Run the reviewed Stream-K driver and reducer on *synthetic* negative cases,
on CPU only. Optional saved log directories check the parser and names.
No real bench or remote host. Exit 1 for any unexpected guard decision.
"""

import argparse
from collections import Counter
from contextlib import redirect_stdout
import csv
from functools import partial
import importlib.util
from io import StringIO
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from codex_review_evidence import ROOT, table
from codex_review_remote import bench_row


REVIEW = '377577fe6a7c2a1965c827e77284dada4d211147'


def load(directory, revision, source):
    path = directory / Path(source).name
    path.write_bytes(subprocess.check_output(['git', 'show', f'{revision}:polymorphic-tensile/{source}'], cwd=ROOT))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def csv_rows(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def mock_bench(command, env=None, timeout=900):
    if '--print_kernel_info' in command:
        if 'all' in command:
            index, policy = 99, 'GSU1_TPSN_WASG'
        elif command[command.index('--solution_index') + 1] == '100':
            index, policy = 100, 'GSU0_TPSSK_WASG'
        else:
            return 2, '', '', 0
        name = f'Cijk_MT16x16x16_PGR2_{policy}'
        return 0, f'--Solution index: {index}\n--Solution name: {name}\n', '', 0
    if command[command.index('-i') + 1] == '20':
        return 0, '[0]:hipblaslt-Gflops,us\n1000,100\n', '', 0
    return 2, '', 'injected failure', 0


def driver_case(driver, root, no_time):
    cells = root / 'cells.txt'
    cells.write_text('11|-m 128 -n 128 -k 1024 --batch_count 1||Cijk_MT16x16x16_PGR1_GSU1_TPSN_WASG|MT16x16x16\n')
    out = root / ('validate' if no_time else 'measure')
    args = ['mock', '--cells', str(cells), '--bench', 'no-bench', '--out-dir', str(out)]
    if no_time:
        args.append('--no-time')
    with patch.object(sys, 'argv', args), patch.object(driver, 'run', side_effect=mock_bench), redirect_stdout(StringIO()):
        driver.main()
    record, = csv_rows(out / 'meta.csv')
    slots = csv_rows(out / 'timing.csv') if (out / 'timing.csv').exists() else []
    print(out.name, record['status'], 'accepted index', record.get('inc_index'),
          'validation', record.get('sk3_norm_error'), 'timed slots', len(slots))
    return record['status'] in ('measured', 'validated')


def reducer_case(reducer, root, revision):
    frozen = next(row for row in table(revision, 'data/feature_enable_p2_frozen_gfx942.csv') if row['cell'] == '6')
    frozen_path = root / 'frozen.csv'
    with frozen_path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=frozen)
        writer.writeheader()
        writer.writerow(frozen)
    timing = root / 'timing.csv'
    timing.write_text('cell,arm,block,pos,us,iters\n6,inc,0,0,100,600\n6,sk3,1,0,80,600\n')
    meta = root / 'meta.csv'
    meta.write_text('cell,status,sk3_dpOnly,inc_norm_error,sk3_norm_error,iters\n6,not run,yes,rc=2,rc=2,600\n')
    out = root / 'analyzed.csv'
    with redirect_stdout(StringIO()):
        reducer.cmd_analyze(SimpleNamespace(frozen=frozen_path, timing=timing, meta=meta, out=out, min_floor=.01))
    rows = csv_rows(out)
    for row in rows:
        print('reducer', row.get('status'), row.get('verdict'), row.get('guard'),
              'K iters before/after', frozen['iters'], row.get('iters'))
    return any(row.get('guard') == 'enable' for row in rows)


def write_rows(path, rows):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def exact_bench(command, env=None, timeout=900, *, scenario):
    incumbent = 'all' in command or command[command.index('--solution_index') + 1] == '99'
    timed = command[command.index('-i') + 1] not in ('1', '20')
    index = 99 if incumbent else 100
    name = 'mock_inc' if incumbent else 'mock_sk3_SU32_WGM8'
    kernel = 'mock_sk3_K1' if scenario == 'distinct kernel symbol' and not incumbent else name
    uid = f'uid{index}'
    if not incumbent:
        if scenario == 'wrong returned index' or (timed and scenario == 'wrong timed index'):
            index = 777
        if timed and scenario == 'wrong timed solution':
            name = 'other_sk3'
        if timed and scenario == 'wrong timed UID':
            uid = 'uid777'
    info = ''
    if '--print_kernel_info' in command:
        info = (f'--Solution index: {index}\n--Solution UID:   {uid}\n'
                f'--Solution name:  {name}\n--kernel name:    {kernel}\n')
    if '--verify_strict' in command:
        if scenario == 'failed validation' and not incumbent:
            return 2, '', 'injected verification failure', 0
        if scenario == 'empty validation' and not incumbent:
            return 0, '', '', 0
        return 0, '[0]:hipblaslt-Gflops,us,norm_error\n1000,100,0\n' + info, '', 0
    if env and not incumbent:
        if scenario == 'no summary':
            return 0, '', '', 0
        fallback = scenario == 'DP fallback'
        fields = dict(selected=96, final=8 if fallback else 96, tiles=8, skTiles=0 if fallback else 8,
                      skSplit=1 if fallback else 12, dpOnly='yes' if fallback else 'no',
                      source='workspaceDP(runtime)' if fallback else 'none', partials='no' if fallback else 'yes')
        if scenario == 'whole tile multiple':
            fields.update(selected=4, final=4, skTiles=4, skSplit=1, required=0)
        if scenario == 'zero final grid':
            fields['final'] = 0
        if scenario == 'wrong tile count':
            fields['tiles'] = 9
        if scenario == 'unknown DP status':
            del fields['dpOnly']
        if scenario == 'wrong launch':
            kernel = 'other_sk3'
        header = f"TensileLite::StreamK LAUNCH SUMMARY  kernel='{kernel}'\n"
        if scenario == 'no launch name':
            header = ''
        summary = header + '  EffectiveWorkAssignment=StaticGrid\n' + ''.join(
            f'    {key} = {value}\n' for key, value in fields.items())
        return 0, info, summary, 0
    if timed and scenario == 'timing failure' and not incumbent:
        return 2, '', 'injected timing failure', 0
    if timed and scenario == 'ambiguous timing' and not incumbent:
        extra = '[1]:hipblaslt-Gflops,us\n1000,110\n' + info.replace('mock_sk3', 'other_sk3')
        return 0, '[0]:hipblaslt-Gflops,us\n1000,80\n' + info + extra, '', 0
    return 0, f'[0]:hipblaslt-Gflops,us\n1000,{100 if incumbent else 80}\n' + info, '', 0


def exact_cases(driver, reducer, root, revision):
    """One real frozen S1 key, synthetic names and controlled driver responses."""
    frozen = next(row for row in table(revision, 'data/feature_enable_p2_frozen_gfx942.csv') if row['cell'] == '11')
    write_rows(root / 'frozen.csv', [frozen])
    write_rows(root / 'manifest.csv', [dict(cell=11, out_file='mock.yaml', inc_built_index=0, sk3_built_index=1)])
    write_rows(root / 'names.csv', [dict(file='mock.yaml', index_in_file=index, name=name)
                                    for index, name in enumerate(['mock_inc', 'mock_sk3_SU32_WGM8'])])
    arguments, reason = reducer.bench_args(frozen)
    if reason:
        raise ValueError(reason)
    tile = 'MT{mt0}x{mt1}x{depthu}'.format(**frozen)
    cells = root / 'cells.txt'
    cells.write_text(f"11|{' '.join(arguments)}||mock_inc|{tile}|mock_sk3_SU32_WGM8|\n")
    scenarios = ['positive control', 'failed validation', 'timing failure', 'no summary',
                 'wrong returned index', 'DP fallback', 'duplicate positions']
    if hasattr(driver, 'parse_rows'):
        scenarios.extend(['distinct kernel symbol', 'wrong timed index', 'wrong timed solution',
                          'wrong timed UID', 'wrong launch', 'no launch name', 'empty validation',
                          'whole tile multiple', 'truncated blocks', 'unequal iters',
                          'zero final grid', 'wrong tile count', 'unknown DP status', 'ambiguous timing',
                          'zero iters', 'negative block', 'contradictory counts'])
    for scenario in scenarios + ['missing identity']:
        out = root / scenario
        args = ['mock', '--cells', str(cells), '--bench', 'no-bench', '--out-dir', str(out)]
        runner = partial(exact_bench, scenario=scenario)
        with (patch.object(sys, 'argv', args), patch.object(driver, 'run', side_effect=runner),
              patch.object(driver.time, 'sleep'), redirect_stdout(StringIO())):
            driver.main()
        record, = csv_rows(out / 'meta.csv')
        slots = csv_rows(out / 'timing.csv')
        if scenario == 'duplicate positions':
            write_rows(out / 'timing.csv', [dict(row, pos=0) for row in slots])
        if scenario == 'truncated blocks':
            write_rows(out / 'meta.csv', [dict(record, n_timings=24, n_timings_expected=24, repeats=6)])
        if scenario == 'unequal iters':
            write_rows(out / 'timing.csv', [dict(row, iters=1) if row['arm'] == 'sk3' else row for row in slots])
        if scenario == 'zero iters':
            write_rows(out / 'timing.csv', [dict(row, iters=0) for row in slots])
        if scenario == 'negative block':
            write_rows(out / 'timing.csv', [dict(slots[1], block=-1, us=10000), *slots])
        if scenario == 'contradictory counts':
            write_rows(out / 'meta.csv', [dict(record, n_timings=8, n_timings_expected=16)])
        if scenario == 'missing identity':
            write_rows(root / 'manifest.csv', [dict(cell=12, out_file='mock.yaml', inc_built_index=0, sk3_built_index=1)])
            write_rows(out / 'meta.csv', [{key: value for key, value in record.items() if not key.endswith('_kernel')}])
        analysis = SimpleNamespace(frozen=root / 'frozen.csv', names=root / 'names.csv', logic_dir=root,
                                   run=[out], validate=[], min_floor=.01, min_blocks=4, out=out / 'result.csv')
        with redirect_stdout(StringIO()):
            reducer.cmd_analyze(analysis)
        result, = csv_rows(analysis.out)
        enabled = result.get('guard') == 'enable'
        expected = scenario in ('positive control', 'distinct kernel symbol')
        print(scenario, record['status'], len(slots), result['verdict'], result.get('guard', ''),
              'UNEXPECTED' if expected != enabled else '')
        if scenario == 'positive control':
            if not enabled or result['iters'] != frozen['iters']:
                raise ValueError('positive control failed; inspect mock interface and edited-loop count')
        else:
            yield enabled != expected


def log_checks(driver, folder):
    counts = Counter()
    for record in csv_rows(folder / 'meta.csv'):
        if record['status'] not in ('measured', 'validated'):
            continue
        path = folder / 'logs' / f"cell{record['cell']}.log"
        for entry in path.read_text().split('## ')[1:]:
            heading, section = entry.split('\n', 1)
            if not heading.startswith(('summary ', 'validate ')):
                continue
            if heading.startswith('summary sk'):
                arm = heading.split()[1]
                kernel, = re.findall(r"LAUNCH SUMMARY\s+kernel='([^']+)'", section)
                counts['launch probes'] += 1
                counts['symbol equals solution'] += driver.ident(kernel) == driver.ident(record[arm + '_kernel'])
            if '[0]:' in section:
                result, _ = bench_row(section)
                counts['results'] += 1
                counts['complex'] += result['a_type'].endswith('_c')
                counts['us matched'] += driver.parse_us(section) == [float(result['us'])]
    print(folder.name, dict(counts))
    if not counts['results'] or not counts['launch probes']:
        raise ValueError('missing logged probes')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', nargs='?', default=REVIEW)
    parser.add_argument('--logs', nargs='+', type=Path, default=[])
    args = parser.parse_args()
    revision = args.revision
    with TemporaryDirectory() as directory:
        root = Path(directory)
        driver = load(root, revision, 'bench/remote/fe2_run.py')
        for folder in args.logs:
            log_checks(driver, folder)
        results = [driver_case(driver, root, no_time) for no_time in (True, False)]
        for dependency in ['logic_param_stats', 'streamk_corpus', 'feature_enable', 'feature_enable_p2']:
            reducer = load(root, revision, f'tools/{dependency}.py')
        if hasattr(reducer, '_expected_names'):
            results.extend(exact_cases(driver, reducer, root, revision))
        else:
            results.append(reducer_case(reducer, root, revision))
        print('unexpected decisions', sum(results), '/', len(results))
        return int(any(results))


if __name__ == '__main__':
    sys.exit(main())
