#!/usr/bin/env python3
"""Usage: codex_review_fe3log.py R22 [--revision REV] [--library PINS942.csv] (recorded cell 11)."""

import argparse
from math import isclose
from pathlib import Path
import re
import shlex
from tempfile import TemporaryDirectory

import yaml

from codex_review_guard import csv_rows, load
from codex_review_phase3 import ARMS, check_snapshot, keyed
from codex_review_queue import require
from codex_review_sk4 import show, uid


REGULAR = 'N,T,0,1,2,512,25600,1,2,51200,0,512,13107200,2,1024,2,1024,' \
          'f8_fnuz_r,f8_fnuz_r,f8_fnuz_r,f8_fnuz_r,f32_r,0,0,0,0,0,0,0,none,0,f16_r,f8_fnuz_r,512,0,0'
FIELDS = 'transA transB grouped_gemm batch_count m n k alpha lda stride_a beta ldb stride_b ldc stride_c ldd stride_d ' \
         'a_type b_type c_type d_type compute_type scaleA scaleB scaleC scaleD amaxD swizzle_a swizzle_b ' \
         'activation_type bias_vector bias_type aux_type rotating_buffer flush use_gpu_timer hipblaslt-Gflops ' \
         'hipblaslt-GB/s us'
IDS = ('0uR2vpeV1pAp', '0ubQaPrdij83', '0ubQaPrfZ5jl', '0ubQaPrfUU9S')
PREFIX = 'TensileLite::StreamK LAUNCH SUMMARY'


def row_check(block, validation):
    header, body = re.findall(r'^\[0\]:(.*)\n    (.+)$', block, re.M)[0]
    expected = FIELDS + (' CPU-Gflops CPU-us norm_error atol rtol' if validation else '')
    require(header.split(',') == expected.split() and len(re.findall(r'^\[\d+\]:', block, re.M)) == 1, 'header')
    require(body.startswith(REGULAR + ',') and len(re.findall(r'^    [NTC],', block, re.M)) == 1, 'problem fields')
    fields = dict(zip(header.split(','), body.split(','), strict=True))
    for rate, timer in [('hipblaslt-Gflops', 'us')] + ([('CPU-Gflops', 'CPU-us')] if validation else []):
        require(float(fields[timer]) > 0 and isclose(float(fields[rate]) * float(fields[timer]), 52428.8,
                                                    rel_tol=2e-5), 'flops per microsecond')
    nominal = float(fields['hipblaslt-GB/s']) * float(fields['us']) * 2**30 / 1e6
    require(isclose(nominal, 13159424, rel_tol=2e-5), 'rotation bytes')
    if validation:
        require(float(fields['norm_error']) == 0 and float(fields['rtol']) == float(fields['atol']) == 1e-6,
                'unexpected validation')


def summary(block, arm, symbol):
    dynamic = arm.startswith('sk4')
    policy = 'DynamicWorkQueue' if dynamic else 'StaticGrid'
    require(block.count(PREFIX) == 1 and f"{PREFIX}  kernel='{symbol}'" in block, 'summary symbol')
    require(f'TileProcessingStrategy=StreamK WorkAssignment={policy} EffectiveWorkAssignment={policy}' in block,
            'dispatch')
    pairs = re.findall(r'^    ([\w()]+) += (.*)$', block.split(PREFIX)[1], re.M)
    yesno = 'yes' if dynamic else 'no'
    expected = dict(reduction='tree' if dynamic else 'parallel(DP)', isDynamic=yesno, selected='96', final='96',
                    changedBy='none', tiles='8', skTiles='8' if dynamic else '12', skSplit='12',
                    totalItems='96' if dynamic else '8', partials='yes', allocated='yes', dpOnly='no', source='none',
                    forceDPOnly='no', streamKDP='no', fixedGrid='no', workspaceDPFallback='no',
                    treeBoundsFallback='no', clusterDPMulticast='no')
    expected.update(dict.fromkeys(('given', 'ideal', 'required'), '393216 (384.00 KiB)'))
    if dynamic:
        expected.update({'numQueues(NUM_XCD)': '8', 'dynamicPartialsSlots': '96'})
    require(len(pairs) == len(expected) and dict(pairs) == expected, (arm, 'summary'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('snapshot', type=Path)
    parser.add_argument('--revision', default='468838684b5')
    parser.add_argument('--library', type=Path)
    args = parser.parse_args()
    report = args.snapshot / 'replay/report.csv'
    panel = args.snapshot / 'panel'
    check_snapshot(panel, report)
    expected = keyed(csv_rows(report), 'arch', 'cell', 'arm')
    source = keyed(csv_rows(panel / 'logic942/manifest.csv'), 'cell')['11',]
    states = yaml.load((panel / 'logic942' / source['out_file']).read_bytes(), Loader=yaml.CSafeLoader)['Solutions']
    require(states[int(source['inc_built_index'])]['SolutionUID'] == IDS[0], 'incumbent source UID')
    bindings = keyed(csv_rows(args.library), 'cell', 'arm') if args.library else None
    raw = show(args.revision, 'polymorphic-tensile/tools/fixtures/fe3_cell11_gfx942.log').decode()
    require(not re.search(r'(?i)\b(fail\w*|error|exception|nan|mismatch)\b', raw), 'failure text')
    stages = ['discover'] + [f'{action} {arm}' for action in ('summary', 'validate') for arm in ARMS]
    prefix, *blocks = raw.split('## ')
    require(not prefix and len(blocks) == len(stages), 'call count')
    for stage, block in zip(stages, blocks, strict=True):
        require(block.startswith(stage + ' rc=0\n'), (stage, 'exit or order'))
        arm = 'inc' if stage == 'discover' else stage.split()[1]
        pin = expected['942', '11', arm]
        fields = re.findall(r'^    --(Solution index|Solution UID|Solution name|kernel name): +([^\s]+)$', block, re.M)
        index, code = str(24 + ARMS.index(arm)), IDS[ARMS.index(arm)]
        uid(code)
        require(fields == [('Solution index', index), ('Solution UID', code), ('Solution name', pin['name']),
                           ('kernel name', pin['symbol'])], (stage, 'identity'))
        if bindings is not None:
            binding = bindings['11', arm]
            require((binding['index'], binding['uid'], binding['kernel']) == (index, code, pin['symbol']), 'library')
        row_check(block, stage.startswith('validate'))
        if stage.startswith('summary') and arm != 'inc':
            summary(block, arm, pin['symbol'])
        else:
            require(PREFIX not in block, 'stray launch summary')
    print('9 results, 4 identity pairs, 4 reference passes, 3 launch summaries, 0 transfer witnesses')
    line, = [line for line in (panel / 'cells942.txt').read_text().splitlines() if line.startswith('38|')]
    command = shlex.split(line.split('|')[1])
    require('--swizzleA' in command, 'cell 38 command')
    with TemporaryDirectory() as folder:
        runner = load(Path(folder), args.revision, 'bench/remote/fe2_run.py')
        actual = runner.problem_from_args(command)
        altered = runner.problem_from_args([token for token in command if token != '--swizzleA'])
        print('cell 38: expected problem changes on deleting --swizzleA:', actual != altered)


if __name__ == '__main__':
    main()
