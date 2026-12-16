#!/usr/bin/env python3
"""Usage: codex_review_fe2.py TRUSTED_REV RUN942V4/logs/cell11.log (CPU-only, synthetic bench responses)."""

import argparse
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from codex_review_guard import csv_rows, load, table, write_rows
from codex_review_queue import BASE, require


SUMMARY = 'TensileLite::StreamK LAUNCH SUMMARY'
CASES = {
    'summary': ['duplicate', 'skTiles', 'selected', 'split', 'effective', 'workspace', 'missing-grid', 'fallback'],
    'validate': ['wrong-index', 'wrong-uid', 'failed-allclose', 'over-limit', 'negative-norm', 'wrong-k',
                 'bad-status', 'explicit-error'],
    'time': ['missing-uid', 'wrong-kernel', 'wrong-m', 'transpose', 'negative-rate', 'zero-batch',
             'rate-units', 'nonzero-beta', 'wrong-type', 'duplicate-identity'],
    'saved': ['wrong-index', 'bad-rc', 'nonfinite', 'duplicate-position', 'missing-last', 'swapped-arms'],
}
FRAMING = {
    'summary': ['conflicting-grid', 'conflicting-path'],
    'validate': ['extra-uid', 'extra-name', 'extra-kernel', 'index-suffix'],
    'time': ['extra-uid', 'extra-name', 'extra-kernel', 'index-suffix', 'short-second', 'bare-header',
             'duplicate-unit'],
}
BINDINGS = {
    'incumbent': ['wrong-probe-uid', 'failed-probe'],
    'binding': ['blank-index', 'negative-index', 'colliding-index', 'colliding-uid', 'rebound-uid',
                'rebound-index', 'other-validation-uid', 'other-validation-index', 'conflicting-validation'],
    'noise': ['ordered', 'permuted'],
}


def replace_once(text, pattern, replacement):
    altered, count = re.subn(pattern, replacement, text, count=1)
    require(count == 1 and altered != text, pattern)
    return altered


def mutate_binding(directory, case):
    meta, = csv_rows(directory / 'meta.csv')
    slots = csv_rows(directory / 'timing.csv')
    if case in ('ordered', 'permuted'):
        require([slot['arm'] for slot in slots[:4]] == ['inc', 'sk3', 'sk3', 'inc'], 'first pair')
        slots[3]['us'] = '121'
        if case == 'permuted':
            slots[0], slots[3] = slots[3], slots[0]
        write_rows(directory / 'timing.csv', slots)
        return []
    if 'validation' in case:
        folders = []
        for number in range(2 if case == 'conflicting-validation' else 1):
            other = directory / f'validated-{number}'
            other.mkdir()
            updated = meta.copy()
            if case == 'other-validation-uid':
                updated['sk3_uid'] = '0uR2vpeV1pAx'
            elif case == 'other-validation-index':
                updated['sk3_index'] = '47'
            elif number == 0:
                updated['sk3_valid'] = 'FAIL'
            write_rows(other / 'meta.csv', [updated])
            write_rows(other / 'timing.csv', slots)
            folders.append(other)
        return folders
    field = 'uid' if case.endswith('-uid') else 'index'
    changed = {'blank-index': '', 'negative-index': '-1', 'colliding-index': meta['inc_index'],
               'colliding-uid': meta['inc_uid'], 'rebound-uid': '0uR2vpeV1pAx', 'rebound-index': '47'}[case]
    require(meta['sk3_' + field] != changed, case)
    meta['sk3_' + field] = changed
    for slot in slots:
        if slot['arm'] == 'sk3':
            slot[field] = changed
    write_rows(directory / 'meta.csv', [meta])
    write_rows(directory / 'timing.csv', slots)
    return []


def scenario(runner, analyzer, root, log, frozen, names, test):
    source, case = test
    blocks = dict(part.split(' rc=0\n', 1) for part in log.split('## ')[1:])
    stderr = SUMMARY + blocks['summary sk3'].split(SUMMARY)[1]
    kernels = [re.search(r'--kernel name:\s*(\w+)', log)[1], re.search(r"kernel='(\w+)'", stderr)[1]]
    changed = False

    def bench(command, env=None, timeout=900):
        nonlocal changed
        index = 37 if 'all' in command else int(command[command.index('--solution_index') + 1])
        edit = index == 38
        if index not in (37, 38):
            return 1, '', 'unavailable mock index', 0
        count = int(command[command.index('-i') + 1])
        phase = 'validate' if '--verify_strict' in command else 'summary' if env else 'time' if count not in (1, 20) else 'bind'
        arm = 'sk3' if edit else 'inc'
        key = ('validate' if phase == 'validate' else 'summary') + ' ' + arm
        stdout = blocks[key].split(SUMMARY)[0].strip() + '\n'
        error = stderr if edit and phase == 'summary' else ''
        uid = '0uR2vpeV1pAq' if edit else '0uR2vpeV1pAp'
        identity = (f'    --Solution index: {index}\n    --Solution UID:   {uid}\n'
                    f'    --Solution name:  {names[edit]}\n    --kernel name:    {kernels[edit]}\n')
        if '--print_kernel_info' in command or phase == 'validate':
            stdout += identity
        lines = stdout.splitlines()
        header, = [pos for pos, line in enumerate(lines) if line.startswith('[0]:transA')]
        keys = lines[header][4:].split(',')
        row = dict(zip(keys, lines[header + 1].strip().split(','), strict=True))
        if phase == 'time' or count == 20:
            latency = 80 if edit else 100
            traffic = float(row['hipblaslt-GB/s']) * float(row['us'])
            row.update({'hipblaslt-Gflops': str(52428.8 / latency), 'hipblaslt-GB/s': str(traffic / latency),
                        'us': str(latency)})
        status = 0
        if source == 'incumbent' and not edit and phase == 'summary' and not changed:
            changed = True
            if case == 'failed-probe':
                status = 2
            else:
                lines = replace_once('\n'.join(lines), uid, '0u1').splitlines()
        if edit and phase == source and not changed:
            changed = True
            if phase == 'summary':
                if case == 'duplicate':
                    error += error
                elif case == 'conflicting-grid':
                    error += '    final = 0\n'
                elif case == 'conflicting-path':
                    error += '    EffectiveWorkAssignment=DynamicWorkQueue\n'
                else:
                    pattern, replacement = {
                        'skTiles': (r'skTiles\s+= 12', 'skTiles = 0'),
                        'selected': (r'selected\s+= 96', 'selected = 77'),
                        'split': (r'skSplit\s+= 12', 'skSplit = 7'),
                        'effective': ('EffectiveWorkAssignment=StaticGrid', 'EffectiveWorkAssignment=DynamicWorkQueue'),
                        'workspace': (r'given\s+= 393216 \(384.00 KiB\)', 'given = 0 (0 B)'),
                        'missing-grid': (r'final\s+= 96', ''),
                        'fallback': (r'workspaceDPFallback\s+= no', 'workspaceDPFallback = yes'),
                    }[case]
                    error = replace_once(error, pattern, replacement)
            elif case == 'bad-status':
                status = 2
            elif case == 'explicit-error':
                error = 'norm check failed for D of gemm 0\n'
            elif case == 'duplicate-identity':
                lines.extend(identity.replace('index: 38', 'index: 9').splitlines())
            elif case in ('extra-uid', 'extra-name', 'extra-kernel'):
                lines.append('    --' + {'extra-uid': 'Solution UID:   0u1', 'extra-name': 'Solution name:  stale',
                                         'extra-kernel': 'kernel name:    stale'}[case])
            elif case == 'index-suffix':
                lines = replace_once('\n'.join(lines), 'index: 38', 'index: 38.5').splitlines()
            elif case in ('short-second', 'bare-header'):
                lines.append(lines[header].replace('[0]', '[1]'))
                if case == 'short-second':
                    lines.append('    N,T,broken')
            elif case == 'duplicate-unit':
                lines[header] = lines[header].replace('hipblaslt-GB/s', 'us')
                row['hipblaslt-GB/s'] = '-1'
            elif case in ('wrong-index', 'wrong-uid', 'missing-uid', 'wrong-kernel'):
                pattern, replacement = {'wrong-index': ('index: 38', 'index: 9'), 'wrong-uid': (uid, '0u1'),
                                        'missing-uid': (r'    --Solution UID:.*\n', ''),
                                        'wrong-kernel': (r'--kernel name:    \w+', '--kernel name:    stale')}[case]
                lines = replace_once('\n'.join(lines), pattern, replacement).splitlines()
            else:
                field, value = {'failed-allclose': ('atol', 'failed'), 'over-limit': ('norm_error', '0.5'),
                                'negative-norm': ('norm_error', '-1'), 'wrong-k': ('k', '1'), 'wrong-m': ('m', '4'),
                                'transpose': ('transA', 'T'), 'negative-rate': ('hipblaslt-Gflops', '-1'),
                                'zero-batch': ('batch_count', '0'), 'rate-units': ('hipblaslt-Gflops', '0.65536'),
                                'nonzero-beta': ('beta', '1'), 'wrong-type': ('a_type', 'f16_r')}[case]
                require(row[field] != value, case)
                row[field] = value
        lines[header + 1] = '    ' + ','.join(row.values())
        return status, '\n'.join(lines) + '\n', error, 0

    out = root / f'{source}-{case}'
    args = ['test', '--bench', 'CPU-mock', '--cells', str(root / 'cells.txt'), '--out-dir', str(out)]
    with (patch.object(sys, 'argv', args), patch.object(runner, 'run', side_effect=bench),
          patch.object(runner.time, 'sleep'), redirect_stdout(StringIO())):
        runner.main()
    if source == 'saved':
        changed = True
        meta, = csv_rows(out / 'meta.csv')
        slots = csv_rows(out / 'timing.csv')
        if case in ('wrong-index', 'bad-rc'):
            meta['sk3_index' if case == 'wrong-index' else 'sk3_rc'] = '9' if case == 'wrong-index' else '2'
            write_rows(out / 'meta.csv', [meta])
        else:
            if case == 'missing-last':
                slots.pop()
            elif case == 'nonfinite':
                slots[1]['us'] = 'nan'
            elif case == 'duplicate-position':
                slots[1]['pos'] = '0'
            elif case == 'swapped-arms':
                slots[0]['arm'], slots[1]['arm'] = slots[1]['arm'], slots[0]['arm']
            write_rows(out / 'timing.csv', slots)
    validations = []
    if source in ('binding', 'noise'):
        validations = mutate_binding(out, case)
        changed = True
    require(changed or source == 'positive', ('fault not exercised', test))
    analysis = SimpleNamespace(frozen=root / 'frozen.csv', names=root / 'names.csv', logic_dir=root,
                               run=[out], validate=validations, min_floor=.01, min_blocks=4, out=out / 'report.csv')
    with redirect_stdout(StringIO()):
        analyzer.cmd_analyze(analysis)
    result, = csv_rows(analysis.out)
    if source == 'positive':
        require(result['guard'] == 'enable' and result['iters'] == frozen['iters'], 'positive control refused')
        require(float(result['inc_mean_us']) == 100 and float(result['edit_mean_us']) == 80, 'wrong timing source')
    if source == 'noise':
        print(case, 'floor', result.get('floor_used'), 'guard', result.get('guard', result.get('verdict')))
    require(result.get('guard') or result.get('verdict'), ('no decision', test))
    return result.get('guard') == 'enable'


def exercise(root, revision, log, cases=CASES):
    runner = load(root, revision, 'bench/remote/fe2_run.py')
    for dependency in ('logic_param_stats', 'streamk_corpus', 'feature_enable', 'feature_enable_p2'):
        analyzer = load(root, revision, f'tools/{dependency}.py')
    frozen, = [row for row in table(BASE, 'data/feature_enable_p2_frozen_gfx942.csv') if row['cell'] == '11']
    measured, = [row for row in table(BASE, 'data/feature_enable_p2_measured_gfx942.csv') if row['cell'] == '11']
    names = [measured[key] for key in ('inc_kernel', 'edit_kernel')]
    write_rows(root / 'frozen.csv', [frozen])
    write_rows(root / 'manifest.csv', [dict(cell=11, out_file='mock.yaml', inc_built_index=0, sk3_built_index=1)])
    write_rows(root / 'names.csv', [dict(file='mock.yaml', index_in_file=index, name=name)
                                    for index, name in enumerate(names)])
    args, error = analyzer.bench_args(frozen)
    require(not error and args, error)
    (root / 'cells.txt').write_text(f"11|{' '.join(args)}||{names[0]}|MT16x64x256|{names[1]}|\n")
    scenario(runner, analyzer, root, log, frozen, names, ('positive', 'pass'))
    failures = 0
    for source, tests in cases.items():
        enabled = [case for case in tests if scenario(runner, analyzer, root, log, frozen, names, (source, case))]
        print(source, f'{len(enabled)}/{len(tests)} unsafe enables:', ', '.join(enabled) or 'none')
        failures += len(enabled)
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('log', type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--framing', action='store_true', help='Test contradictory fields within a single listing')
    group.add_argument('--bindings', action='store_true', help='Test saved identities and A/A order invariance')
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        cases = BINDINGS if args.bindings else FRAMING if args.framing else CASES
        return exercise(Path(folder), args.revision, args.log.read_text(), cases)


if __name__ == '__main__':
    sys.exit(main())
