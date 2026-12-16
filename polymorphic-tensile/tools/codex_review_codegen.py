#!/usr/bin/env python3
"""Usage: PYTHONPATH=<build>/tensilelite/rocisa codex_review_codegen.py [--runs DIR]

Re-emit the first measured MI300X pairs, CPU only. Needs ROCm LLVM on PATH.
By default rebuild scoped inputs in a temporary directory from the frozen
report and shipped YAML. --runs additionally checks saved discovery/launch
symbols in DIR/{run942,run942b,run942c,val942}, plus run942v4 and the repaired
run942c7 if present. --logic accepts an already pruned scoped set instead of
rebuilding. Never compiles or runs a benchmark.
"""

import argparse
from collections import Counter
from contextlib import redirect_stdout
import hashlib
from io import StringIO
import math
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from codex_review_guard import load, write_rows
from codex_review_remote import LOGIC, ROOT, keyed, read, require, table


REPORT = '1ce3b5689cfa08b1e0f4e4f9d3a967753b3dd440'


def load_gate(temp):
    for stem in ('logic_param_stats', 'streamk_corpus', 'feature_enable', 'feature_enable_p2'):
        gate = load(temp, REPORT, f'tools/{stem}.py')
    gate.fe.TL = ROOT / 'projects/hipblaslt/tensilelite'
    gate.fe.LOGIC_ROOT = LOGIC
    gate.fe._setup_generator_paths()
    return gate


def symbol_check(root, cell, symbols):
    count = 0
    retimed = (root / 'run942v4').is_dir()
    for name in ('run942', 'run942b', 'run942c', 'val942') + (('run942v4',) if retimed else ()):
        record = keyed(read(root / name / 'meta.csv'), 'cell').get((cell,))
        if not record or record['status'] not in ('measured', 'validated'):
            continue
        if name == 'run942' and cell == '20':
            continue
        log = (root / name / 'logs' / f'cell{cell}.log').read_text()
        inc = re.findall(rf"--Solution index:\s*{record['inc_index']}\s+--Solution UID:\s*\w+\s+"
                         r'--Solution name:\s*\w+\s+--kernel name:\s*(\w+)', log)
        edit, = re.findall(r"StreamK LAUNCH SUMMARY\s+kernel='([^']+)'", log)
        require(set(inc) == {symbols['inc']} and edit == symbols['sk3'], (name, cell, 'wrong symbol'))
        count += 1
    require(count == 2 + retimed, (cell, 'missing run, validation or retime'))


def link_check(temp, symbols, assembly):
    objects = {}
    for arm, text in assembly.items():
        source = temp / f'{arm}.s'
        source.write_text(text)
        obj = source.with_suffix('.o')
        subprocess.run(['amdclang++', '-x', 'assembler', '--target=amdgcn-amd-amdhsa',
                        '-mcode-object-version=4', '-c', '-mcpu=gfx942', '-mwavefrontsize64',
                        source, '-o', obj], check=True)
        raw = source.with_suffix('.text')
        subprocess.run(['llvm-objcopy', '--dump-section', f'.text={raw}', obj], check=True)
        body = raw.read_bytes()
        print(arm, len(body), hashlib.sha256(body).hexdigest())
        objects[arm] = obj
    require((temp / 'inc.text').read_bytes() != (temp / 'sk3.text').read_bytes(), 'identical bodies')
    require((temp / 'renamed.text').read_bytes() == (temp / 'sk3.text').read_bytes(), 'body changed')
    link = subprocess.run(['ld.lld', '-shared', objects['inc'], objects['sk3'], '-o', temp / 'both.co'],
                          capture_output=True, text=True)
    require(link.returncode != 0 and f"duplicate symbol: {symbols['inc']}" in link.stderr,
            'expected same-object link collision')
    subprocess.run(['ld.lld', '-shared', objects['inc'], objects['renamed'], '-o', temp / 'fixed.co'],
                   check=True)


def grid(feature, source, occupancy):
    tile_bytes = math.prod(int(source[key]) for key in ('mt0', 'mt1', 'ws_bpe'))
    return feature.sk_grid(int(source['tiles']), int(source['iters']), int(source['cu']),
                           occupancy, tile_bytes, 128 << 20, int(source['B']),
                           reduction_parallel=source['reduction'] == 'parallel')[0]


def check(temp, args):
    gate = load_gate(temp)
    from emit_test_helpers import emit_asm
    from toolchain_test_helpers import shared_assembler, shared_full_isa_info_map

    frozen = table(REPORT, 'data/feature_enable_p2_frozen_gfx942.csv')
    published = keyed(table(REPORT, 'data/feature_enable_p2_measured_gfx942.csv'), 'cell')
    logic = args.logic or temp / 'logic'
    if not args.logic:
        scoped = SimpleNamespace(frozen=temp / 'frozen.csv', variant=['sk3'], out_dir=logic)
        write_rows(scoped.frozen, frozen)
        with redirect_stdout(StringIO()):
            gate.cmd_mklogic(scoped)
    manifest = keyed(read(logic / 'manifest.csv'), 'cell')
    assembler, isa = shared_assembler(), shared_full_isa_info_map()
    counts = Counter()
    for source in frozen:
        cell = source['cell']
        result = published[cell,]
        if not result['blocks']:
            continue
        entry = manifest[cell,]
        problem, arch, states = gate.fe.load_states(logic / entry['out_file'])
        require(arch == 'gfx942' and entry['src_solution'] == source['solution'], cell)
        symbols, assembly, occupancy = {}, {}, {}
        for arm in ('inc', 'sk3'):
            index = int(entry.get(arm + '_built_index', entry[arm + '_index_in_file']))
            params = gate.fe.edited_params(states[index], problem, None)
            solution, text = emit_asm(isa, assembler, params)
            require(text and solution.get('Valid'), (cell, arm))
            require([solution[key] for key in ('MacroTile0', 'MacroTile1', 'DepthU')] ==
                    [int(source[key]) for key in ('mt0', 'mt1', 'depthu')], (cell, arm, 'geometry'))
            symbols[arm], = re.findall(r'^\.globl (\w+)$', text, re.M)
            assembly[arm] = text
            occupancy[arm] = solution['CUOccupancy']
        if args.runs:
            symbol_check(args.runs, cell, symbols)
        collision = symbols['inc'] == symbols['sk3']
        if collision:
            print('duplicate symbol', cell, len(symbols['inc']), 'TPSN' in symbols['inc'])
            fresh = gate.fe.edited_params(states[index], problem, None)
            require(fresh.pop('CustomKernel')['generated'] is True, 'not a cached generated name')
            _, assembly['renamed'] = emit_asm(isa, assembler, fresh)
            symbol, = re.findall(r'^\.globl (\w+)$', assembly['renamed'], re.M)
            require('_TPSSK_' in symbol and assembly['renamed'] == assembly['sk3'].replace(symbols['sk3'], symbol),
                    'differences beyond symbol')
            if args.runs and (args.runs / 'run942c7').is_dir():
                log = (args.runs / 'run942c7/logs' / f'cell{cell}.log').read_text()
                launched, = re.findall(r"StreamK LAUNCH SUMMARY\s+kernel='([^']+)'", log)
                require(launched == symbol, 'repaired launch differs from CPU control')
                print('repaired launch matches regenerated symbol', cell, len(symbol))
            link_check(temp, symbols, assembly)
        frozen_grid = grid(gate.fe, source, max(1, int(source['occupancy'])))
        observed = int(result['edit_final'])
        rebuilt = grid(gate.fe, source, occupancy['sk3'])
        require(frozen_grid == int(source['sk_grid']), (cell, 'frozen grid', frozen_grid))
        if args.detail or frozen_grid != observed or rebuilt != observed or collision:
            print(cell, 'occ YAML/inc/edit', source['occupancy'], *occupancy.values(),
                  'grids frozen/rebuilt/observed', frozen_grid, rebuilt, observed)
        counts['pairs'] += 1
        counts['duplicate symbols'] += collision
        counts['different arm occupancy'] += occupancy['inc'] != occupancy['sk3']
        counts['frozen grid matched'] += frozen_grid == observed
        counts['rebuilt grid matched'] += rebuilt == observed
    print(dict(counts))
    require(counts['pairs'] == 34, 'incomplete sample')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--logic', type=Path)
    parser.add_argument('--runs', type=Path)
    parser.add_argument('--detail', action='store_true')
    with TemporaryDirectory() as directory:
        check(Path(directory), parser.parse_args())


if __name__ == '__main__':
    main()
