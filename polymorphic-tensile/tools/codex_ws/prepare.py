#!/usr/bin/env python3
"""Usage: prepare.py NEW_DIR  (CPU; put built rocisa on PYTHONPATH and amdclang++ on PATH)."""

import argparse
import csv
import difflib
import hashlib
import importlib
import json
import math
import re
import sys
from pathlib import Path

import yaml

TOOLS = Path(__file__).resolve().parents[1]
DATA = TOOLS.parent / 'data'
sys.path.insert(0, str(TOOLS))
prior = importlib.import_module('feature_enable_p2')

prior.fe._setup_generator_paths()

CELLS = {3: (1, 1, 1, 1), 8: (1, 2, 2, 2), 12: (4, 1, 2, 1), 24: (1, 1, 1, 2)}
ARMS = ('A', 'Q', 'S')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def rows(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def select(root):
    """Keep the prior file disambiguation but check the exact source entry independently."""
    checks = rows(DATA / 'feature_enable_checks_gfx942.csv')
    frozen = rows(DATA / 'feature_enable_p2_frozen_gfx942.csv')
    selection = {}
    for cell in CELLS:
        row = frozen[cell - 2]
        keys = 'arch group M N B K solution mt0 mt1 depthu gsu tiles iters'.split()
        require(int(row['cell']) == cell and row['gsu_eff'] == '1' and not row['duplicate_of']
                and all(row[key] == checks[cell - 2][key] for key in keys), (cell, 'source mismatch'))
        source = prior.fe.LOGIC_ROOT / row['arch'] / row['group'] / row['file']
        shape = [int(row[key]) for key in ('M', 'N', 'B', 'K')]
        entries = prior.skc.parse_file(str(source))['entries']
        require(any(size[:4] == shape and index == int(row['solution']) for size, index in entries),
                (cell, 'not a shipped entry'))
        selection[cell] = row
    path = root / 'cells.csv'
    with path.open('x', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=frozen[0].keys())
        writer.writeheader()
        writer.writerows(selection.values())
    prior.cmd_mklogic(argparse.Namespace(frozen=path, out_dir=root / 'logic', variant=['sk4', 'sk4_ws']))
    return selection


def identify(path):
    """Give research variants different, repeatable stored UIDs within this scoped library."""
    from tensilelite.SolutionIdGen import encode_solution_uid

    with path.open() as stream:
        document = yaml.load(stream, Loader=yaml.CSafeLoader)
    base, queue, steal = document['Solutions']
    for arm, solution in [('Q', queue), ('S', steal)]:
        require('SolutionUID' not in solution, 'edit inherited UID')
        key = f"codex-ws/{base['SolutionUID']}/{arm}"
        solution['SolutionUID'] = encode_solution_uid(int(hashlib.sha256(key.encode()).hexdigest()[:16], 16))
    with path.open('w') as stream:
        yaml.dump(document, stream, Dumper=yaml.CSafeDumper, default_flow_style=None,
                  sort_keys=False, width=1 << 20)


def normalized(assembly):
    labels = {}
    return re.sub(r'label_[A-Za-z0-9_]+', lambda match: labels.setdefault(match[0], f'LBL{len(labels)}'),
                  assembly)


def compare(root, cell, left, right):
    paths = [root / arm / f'{cell}.s' for arm in (left, right)]
    first, second = (normalized(path.read_text()) for path in paths)
    require((first == second) == (right == 'repeat'), (cell, left, right, 'unexpected equality'))
    with (root / f'{cell}-{left}-{right}.diff').open('x') as stream:
        stream.writelines(difflib.unified_diff(first.splitlines(True), second.splitlines(True), left, right))


def emit(root, cell, arm, state, problem, isa, assembler):
    from emit_test_helpers import emit_asm
    from tensilelite.SolutionIdGen import decode_solution_uid

    params = prior.fe.edited_params(state, problem, None)
    solution, assembly = emit_asm(isa, assembler, params)
    require(assembly and assembly.strip() and solution['Valid'], (cell, arm, solution.get('RejectReason')))
    (root / arm / f'{cell}.s').write_text(assembly)
    error = prior._assemble(assembly, 'gfx942')
    require(not error, (cell, arm, error))
    policy = tuple(solution[key] for key in ('TileProcessingStrategy', 'WorkAssignment', 'WorkQueueStealing'))
    dynamic = arm in ('Q', 'S')
    expected = ('StreamK', 'DynamicWorkQueue', int(arm == 'S')) if dynamic else ('None', 'StaticGrid', 0)
    require(policy == expected, (cell, arm, policy))
    if dynamic:
        require(not any(solution[key] for key in ('GlobalSplitU', 'StreamKAtomic', 'DebugStreamK',
                                                  'PrefetchAcrossPersistent')), (cell, arm, 'invalid closure'))
    symbol, = re.findall(r'^\s*\.globl\s+(\S+)', assembly, re.M)
    uid = state['SolutionUID']
    require(decode_solution_uid(uid) > 0, (cell, arm, 'bad UID'))
    record = dict(uid=uid, kernel=symbol, occupancy=solution['CUOccupancy'],
                  threads=solution['NumThreads'], **prior.fe.kernel_cost(assembly))
    print(cell, arm, policy, {key: value for key, value in record.items() if key != 'kernel'}, flush=True)
    return solution, record


def predict(cell, row, variants):
    parts, bytes_a, bytes_b, bytes_d = CELLS[cell]
    tile_m, tile_n, depth, tiles, iters = (int(row[key]) for key in ('mt0', 'mt1', 'depthu', 'tiles', 'iters'))
    panel = depth * (tile_m * bytes_a + tile_n * bytes_b) / 128
    store = tile_m * tile_n * bytes_d / 128
    partial = tile_m * tile_n * 4
    costs = {}
    for arm, variant in variants.items():
        split = 1 if arm == 'A' else parts
        items = tiles * split
        resident = min(items, 304 * max(variant['occupancy'], 1))
        rounds = math.ceil(items / resident)
        service = rounds * (panel * math.ceil(iters / split) + store +
                            (partial / 128 * (split + 1) if split > 1 else 0))
        if arm != 'A':
            require(resident % 8 == 0 and items % 8 == 0, 'unbalanced queues outside frozen set')
            service += (items + resident * (2 if arm == 'S' else 1)) // 8
        costs[arm] = service
        variant.update(grid=tiles if arm == 'A' else resident, items=items, tiles=tiles,
                       iters=iters, parts=split, workspace=partial * items if split > 1 else 0)
    require(variants['Q']['grid'] == variants['S']['grid'], 'unmatched grid')
    return {pair: round(100 * (costs[pair[0]] / costs[pair[1]] - 1), 5) for pair in ('QA', 'SA', 'SQ')}


def prepare(root):
    from toolchain_test_helpers import shared_assembler, shared_full_isa_info_map

    root.mkdir(parents=True)
    for arm in (*ARMS, 'repeat'):
        (root / arm).mkdir()
    selected = select(root)
    isa, assembler = shared_full_isa_info_map(), shared_assembler()
    results = {}
    for item in rows(root / 'logic/manifest.csv'):
        cell = int(item['cell'])
        row = selected[cell]
        path = root / 'logic' / item['out_file']
        identify(path)
        problem, arch, states = prior.fe.load_states(path)
        require('gfx942' in arch and len(states) == 3, 'unexpected logic')
        variants = {}
        for arm, state in zip((*ARMS, 'repeat'), [*states, states[0]], strict=True):
            solution, record = emit(root, cell, arm, state, problem, isa, assembler)
            keys = ('MacroTile0', 'MacroTile1', 'DepthU', 'WorkGroup', 'ThreadTile', 'MatrixInstruction',
                    'GlobalReadVectorWidthA', 'GlobalReadVectorWidthB', 'PrefetchGlobalRead',
                    'ScheduleIterAlg', 'LdsPadA', 'LdsPadB', 'MIWaveTile')
            invariant = tuple(solution[key] for key in keys)
            if arm == 'A':
                original = invariant
                require(original[:3] == tuple(int(row[key]) for key in ('mt0', 'mt1', 'depthu')),
                        (cell, 'wrong shape'))
            require(invariant == original, (cell, arm, 'not incumbent geometry'))
            if arm != 'repeat':
                variants[arm] = record
        for left, right in [('A', 'repeat'), ('A', 'Q'), ('Q', 'S')]:
            compare(root, cell, left, right)
        args, error = prior.bench_args(row)
        require(args and not error, (cell, error))
        results[cell] = dict(args=args, arms=variants, prediction=predict(cell, row, variants))
    require(set(results) == set(CELLS), 'missing cells')
    for key in ('kernel', 'uid'):
        require(len({variant[key] for result in results.values() for variant in result['arms'].values()})
                == len(CELLS) * len(ARMS), f'duplicate {key}')
    (root / 'plan.json').write_text(json.dumps(results, indent=2, sort_keys=True) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    prepare(parser.parse_args().out)
