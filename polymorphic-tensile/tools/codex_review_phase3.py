#!/usr/bin/env python3
"""Usage: codex_review_phase3.py PANEL [--generator TENSILELITE --output NEW_DIR] (CPU only)."""

import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import shlex

import yaml

from codex_review_guard import csv_rows, table, write_rows
from codex_review_queue import BASE, require
from codex_review_sk4 import LOGIC, normalize, show, uid
import feature_enable_p2 as phase


CELLS = {942: (3, 6, 8, 11, 12, 14, 15, 19, 20, 22, 26, 38, 41, 42),
         950: (2, 5, 8, 9, 10, 11, 25, 26, 28, 30)}
ARMS = ('inc', 'sk3', 'sk4', 'sk4_ws')
PANEL = '91579631dcdce93173db16cfe6f5da49b16f80c4c66b8014b168345ea834d622'
REPORT = '006dbc34fdb22b432ede0937b9c6487ed3d6b7aeb9e99ab053097febd2bfeb78'


def check_snapshot(panel, report=None):
    hashes = sha256()
    for path in sorted(panel.rglob('*'), key=lambda path: path.as_posix()):
        if path.is_file():
            hashes.update(f'{sha256(path.read_bytes()).hexdigest()}  {path.relative_to(panel)}\n'.encode())
    require(hashes.hexdigest() == PANEL, 'not the round 22 snapshot')
    if report:
        require(sha256(report.read_bytes()).hexdigest() == REPORT, 'CPU report changed')


def keyed(rows, *fields):
    indexed = {tuple(row[field] for field in fields): row for row in rows}
    require(len(indexed) == len(rows), ('duplicate key', fields))
    return indexed


def expected(original, arm, local):
    state = dict(original, SolutionIndex=local)
    if arm != 'inc':
        for key in ('StreamK', 'StreamKForceDPOnly', '_PersistentLoop', 'SolutionUID'):
            state.pop(key, None)
        if isinstance(state.get('CustomKernel'), dict) and state['CustomKernel'].get('generated'):
            del state['CustomKernel']
        state.update(AssignedDerivedParameters=False, AssignedProblemIndependentDerivedParameters=False,
                     TileProcessingStrategy='StreamK', WorkAssignment='StaticGrid' if arm == 'sk3' else 'DynamicWorkQueue')
        if arm == 'sk4_ws':
            state['WorkQueueStealing'] = 1
    return state


def pins(panel, arch):
    logic = panel / f'logic{arch}'
    manifest = keyed(csv_rows(logic / 'manifest.csv'), 'cell')
    names = keyed(csv_rows(panel / f'names{arch}.csv'), 'file', 'index_in_file')
    gate = keyed(csv_rows(panel / f'gate{arch}.csv'), 'file', 'index_in_file')
    frozen = keyed(table(BASE, f'data/feature_enable_p2_frozen_gfx{arch}.csv'), 'cell')
    lines = (panel / f'cells{arch}.txt').read_text().splitlines()
    commands = {(line.split('|', 1)[0],): line.split('|')[1:] for line in lines}
    require(len(commands) == len(lines) and set(commands) == set(manifest)
            == {(str(cell),) for cell in CELLS[arch]}, 'scope changed')
    require(set(names) == set(gate) and len(gate) == 4 * len(commands), 'gate entries')
    for rows, field in ((gate, 'kernel'), (names, 'name')):
        require(len({row[field] for row in rows.values() if row[field]}) == len(gate), ('collision', field))
    require({file.name for file in logic.glob('*.yaml')} == {row['out_file'] for row in manifest.values()}, 'files')
    used = set()
    for key, binding in manifest.items():
        row = frozen[key]
        cell = row['cell']
        require([binding[field] for field in ('src_file', 'src_solution', 'group', 'arch')] ==
                [row[field] for field in ('file', 'solution', 'group', 'arch')], (arch, cell, 'source'))
        source = f"{LOGIC}/{row['arch']}/{row['group']}/{row['file']}"
        full = yaml.load(show(BASE, source), Loader=yaml.CSafeLoader)
        filename = binding['out_file']
        scoped = yaml.load((logic / filename).read_bytes(), Loader=yaml.CSafeLoader)
        require(all(full.get(field) == scoped.get(field) for field in ('ProblemType', 'DefaultSolution')),
                (arch, cell, 'problem or defaults'))
        original, = [item for item in full['Solutions'] if item['SolutionIndex'] == int(row['solution'])]
        uid(original['SolutionUID'])
        dims = [int(value) for value in binding['size'].split()]
        require(dims[:4] == [int(row[field]) for field in ('M', 'N', 'B', 'K')], 'shape')
        require(any(size == dims and score[0] == int(row['solution']) for size, score in full['ExactLogic']),
                (arch, cell, 'no shipped exact match'))
        require([score[0] for size, score in scoped['ExactLogic'] if size == dims] == [int(binding['inc_built_index'])],
                (arch, cell, 'scoped dispatch'))
        command, reason, inc, tile, sk3, hybrid, queue, steal = commands[key]
        args, error = phase.bench_args(row)
        require(not reason and not error and not hybrid and shlex.split(command) == args, (arch, cell, 'arguments'))
        require(tile == f"MT{row['mt0']}x{row['mt1']}x{row['depthu']}", (arch, cell, 'tile'))
        require(queue.startswith('sk4=') and steal.startswith('sk4_ws='), 'edit labels')
        for arm, wanted in zip(ARMS, (inc, sk3, queue[4:], steal[7:]), strict=True):
            tag = (arch, cell, arm)
            local = binding[arm + '_built_index']
            index = (filename, local)
            require(index not in used and binding['gate_' + arm] == 'ok', (tag, 'binding'))
            used.add(index)
            state = scoped['Solutions'][int(local)]
            require(state == expected(original, arm, int(local)), (tag, 'unexpected modifications'))
            require(names[index]['valid'] == 'True' and names[index]['name'] == wanted, (tag, 'name'))
            entry = gate[filename, binding[arm + '_index_in_file']]
            policy = ('None' if arm == 'inc' else 'StreamK', 'DynamicWorkQueue' if arm.startswith('sk4') else 'StaticGrid')
            require(entry['status'] == 'ok' and (entry['resolved_tps'], entry['resolved_wa']) == policy,
                    (tag, 'gate'))
            yield (tag, row, scoped['ProblemType'], state, entry, wanted, scoped.get('DefaultSolution') or {})
    require(used == set(names), 'unaccounted gate entries')


def emit(record, assembler, isa, folder):
    from emit_test_helpers import emit_asm
    from tensilelite.LibraryIO import fillSolutionDefaults

    tag, row, problem, raw, gate, name, defaults = record
    arch, cell, arm = tag
    state = fillSolutionDefaults(dict(raw), dict(defaults))
    solution, assembly = emit_asm(isa, assembler, phase.fe.edited_params(state, problem, None))
    require(solution['Valid'] and assembly, (tag, 'generation'))
    require(not phase._assemble(assembly, 'gfx' + str(arch)), (tag, 'assembly'))
    symbol, = re.findall(r'^\.globl (\w+)$', assembly, re.M)
    require(symbol == gate['kernel'], (tag, 'symbol'))
    require(solution['WorkQueueStealing'] == int(arm == 'sk4_ws'), (tag, 'stealing flag'))
    require(int(gate['gsu_out']) == solution['GlobalSplitU'] == (int(row['gsu']) if arm == 'inc' else 0),
            (tag, 'GSU'))
    require([solution[key] for key in ('MacroTile0', 'MacroTile1', 'DepthU')] ==
            [int(row[key]) for key in ('mt0', 'mt1', 'depthu')], (tag, 'tile'))
    counts = phase.fe.kernel_cost(assembly)
    fields = {'instructions': 'asm_lines', 'sgpr': 'sgpr', 'vgpr': 'vgpr', 'lds': 'lds'}
    require(all(counts[key] == int(gate[value]) for key, value in fields.items()), (tag, 'resources'))
    fetches = re.findall(r'^s_atomic_inc\s+[^/\n]+// Fetch (next|stolen) work item index$', assembly, re.M)
    claims = fetches.count('stolen')
    home = fetches.count('next')
    dynamic = arm.startswith('sk4')
    require(home == int(dynamic) and claims == int(arm == 'sk4_ws'), (tag, 'queue sites', home, claims))
    if dynamic:
        support = solution['InternalSupportParams']
        require(support['SupportStreamKArrivalFixup'] and support['SupportStreamKDynamicUnevenParts']
                and not support.get('SupportStreamKDynamicParallel'), (tag, 'dynamic support'))
        require(re.search(r'^s_atomic_inc\s+[^/\n]+// arrive: ticket', assembly, re.M), (tag, 'arrival site'))
    (folder / f'{arch}_{cell}_{arm}.s').write_text(assembly)
    return dict(arch=arch, cell=cell, arm=arm, occupancy=solution['CUOccupancy'], threads=solution['NumThreads'],
                **counts, home=home, claims=claims, symbol=symbol, name=name,
                sha256=sha256(normalize(assembly).encode()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel', type=Path)
    parser.add_argument('--generator', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    require(bool(args.generator) == bool(args.output), 'pass both --generator and --output')
    check_snapshot(args.panel)
    records = [entry for arch in CELLS for entry in pins(args.panel, arch)]
    print('source pins, states, names and gate', Counter(tag[0] for tag, *_ in records), flush=True)
    if not args.generator:
        return
    phase.fe.TL = args.generator.resolve(strict=True)
    phase.fe._setup_generator_paths()
    import tensilelite
    from toolchain_test_helpers import shared_assembler, shared_full_isa_info_map

    require(phase.fe.TL in Path(tensilelite.__file__).resolve().parents, 'wrong generator')
    assembler, isa = shared_assembler(), shared_full_isa_info_map()
    args.output.mkdir()
    all_rows = []
    for record in records:
        result = emit(record, assembler, isa, args.output)
        all_rows.append(result)
        if result['arm'] == 'sk4_ws':
            print(result['arch'], result['cell'], 'occupancy', [row['occupancy'] for row in all_rows[-4:]],
                  'S-Q instructions', result['instructions'] - all_rows[-2]['instructions'], flush=True)
    write_rows(args.output / 'report.csv', all_rows)
    check_snapshot(args.panel, args.output / 'report.csv')


if __name__ == '__main__':
    main()
