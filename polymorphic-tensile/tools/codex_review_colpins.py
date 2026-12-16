#!/usr/bin/env python3
"""Usage: codex_review_colpins.py GFX1201_LIBRARY USO_FP8_R2 USO_COLUMN_MODE (saved evidence only)."""

import argparse
from hashlib import sha256
from math import prod
from pathlib import Path
import re
import subprocess

from codex_review_column import KEY, SHAPES_COL, gate_log, read
from codex_review_evidence import ROOT, groups, table
from codex_review_fp8 import filename, read_probe, require
from codex_review_library import encoded, read as unpack
from codex_review_policy import axis_gate, parse, reduce_cell


BASE = 'b8d9dffca67'
LOGIC = 'projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/gfx1201'
PINS = {
    1514: ('B8SS', 13, '0uakN7Q9zbWR', 'bb5c56f54b50e0f5', 'BFloat8', 'BFloat8'),
    7886: ('F8B8SS', 13, '0uakN06SgrtX', '07c7bdc7cc8549fe', 'Float8', 'BFloat8'),
    9468: ('F8SS', 13, '0uakN1xR9Que', '9da55dc095a93497', 'Float8', 'Float8'),
    10132: ('HHS', 248, '0uR2wNKS4ZAd', 'f54a9d29e400c286', 'Half', 'Half'),
    10475: ('HHS', 591, '0uR2wNK8IT1a', 'c5473801e0016719', 'Half', 'Half'),
    10555: ('HHS', 671, '0uR2wNK3i2jU', 'ab463087cc2ddf1e', 'Half', 'Half'),
}
REPAIRS = {(1514, 512), (7886, 512), (9468, 512), (10132, 2048), (10132, 8192)}


def identities(folder, pins=PINS):
    bundles = unpack(folder / 'TensileLiteLibrary_lazy_gfx1201_Mapping.dat.zlib')
    uids = unpack(folder / 'TensileLiteLibrary_lazy_gfx1201_UidMapping.dat.zlib')
    result, sources, records = {}, {}, {}
    for pin, (kind, index, code, hash_prefix, left, right) in pins.items():
        family = 'GridBased' if kind == 'HHS' else 'Origami'
        source = f'{LOGIC}/{family}/gfx1201_Cijk_Alik_Bljk_{kind}_BH_Bias_SHB_HA_S_SAB_SCD_SAV_UserArgs.yaml'
        if source not in sources:
            text = subprocess.check_output(['git', 'show', f'{BASE}:{source}'], cwd=ROOT, text=True)
            sources[source] = re.split(r'(?m)^  - (?=[\w])', text)
        state, = [entry for entry in sources[source] if f'\n    SolutionUID: {code}\n' in entry]
        require(re.findall(r'(?m)^ *SolutionIndex: (\d+)$', state) == [str(index)], (pin, 'source index'))
        bundle = bundles[max(start for start in bundles if start <= pin)]
        if bundle not in records:
            records[bundle] = unpack(folder / f'{bundle}.dat.zlib')['solutions']
        solution, = [entry for entry in records[bundle] if entry['index'] == pin]
        require(encoded(solution['solutionUid']) == code and uids[solution['solutionUid']] == pin, (pin, 'UID'))
        require(sha256(solution['kernelName'].encode()).hexdigest().startswith(hash_prefix), (pin, 'symbol'))
        output = 'Half' if kind == 'HHS' else 'Float'
        expected = dict(operationIdentifier='Contraction_l_Alik_Bljk_Cijk_Dijk', transA=True, transB=False,
                        aType=left, bType=right, cType=output, dType=output)
        require(expected.items() <= solution['problemType'].items(), (pin, 'TN or types'))
        mapping = solution['sizeMapping']
        expected = dict(globalSplitU=1 if kind == 'HHS' else -1, staggerU=32, staggerUMapping=int(pin != 10475),
                        workGroupMapping=8, DirectToVgprA=False, DirectToVgprB=True, CUOccupancy=2)
        require(expected.items() <= mapping.items(), (pin, 'metadata'))
        flags = dict(DepthU=mapping['depthU'], StaggerU=32, WorkGroupMapping=8,
                     StaggerUMapping=mapping['staggerUMapping'], GlobalSplitU=mapping['globalSplitU'])
        for key, value in flags.items():
            inherited = kind != 'HHS' and key in ('StaggerU', 'WorkGroupMapping')
            require(re.findall(rf'(?m)^ *{key}: (.*)$', state) == ([] if inherited else [str(value)]), (pin, key))
        result[pin] = solution
    return result


def packets(text, solution, shape, modes):
    rows, columns, depth = shape
    sizing = solution['sizeMapping']
    height, width, batch = sizing['macroTile']
    require(batch == 1 and rows % height == columns % width == depth % sizing['depthU'] == 0, 'not full tiles')
    grid = rows // height * (columns // width)
    threads = prod(sizing['workGroup'])
    launch = f' l({threads}, 1, 1) x g({grid}, 1, 1) = ({threads * grid}, 1, 1)'
    prefix, *frames = re.split(r'(?m)^Kernel ', text)
    require(len(frames) == len(modes) and 'internalArgs:' not in prefix, 'missing/extra launches')
    column = 1 | sizing['staggerU'] << 16 | sizing['staggerStrideShift'] << 24
    words = {0: column | sizing['staggerUMapping'] << 29, 1: 1, 2: column}
    for frame, mode in zip(frames, modes, strict=True):
        require(frame.splitlines()[:2] == [solution['kernelName'], launch], 'symbol/grid')
        checks = dict(gemm_count=1, internalArgs=words[mode], internalArgs1=0x08010008, numWorkGroups=grid,
                      size_0=rows, size_1=columns, size_2=1, size_3=depth,
                      strideA1=depth, strideB1=depth, strideC1=rows, strideD1=rows)
        offsets = (0, 4, 8, 12, 16, 20, 24, 28, 48, 56, 96, 88)
        for (field, expected), start in zip(checks.items(), offsets, strict=True):
            line = f'[{start}..{start + 3}] {field}: {expected.to_bytes(4, "little").hex(" ")} ({expected})'
            require([text for text in frame.splitlines() if '] ' + field + ': ' in text] == [line], field)
    return grid, words[0], words[2]


def challenge(text, solution, shape, modes):
    marker = next(line for line in text.splitlines() if '] internalArgs:' in line)
    changed = [text.replace(marker, '', 1), text.replace(marker, marker + '\n' + marker, 1),
               text.replace(' x g(128,', ' x g(127,', 1), text.replace('Kernel Cijk', 'Kernel other', 1),
               text.replace('01 00 20 21', '02 00 20 21', 1), text.replace('(4096)', '(8192)', 1),
               text.rsplit('\nKernel ', 1)[0]]
    for damaged in changed:
        require(damaged != text, 'no-op control')
        try:
            packets(damaged, solution, shape, modes)
        except ValueError:
            continue
        raise ValueError('malformed packet accepted')
    print('rejected', len(changed), 'damaged packet controls')


def repair(root, panel):
    predictors = table(BASE, 'data/uso_r2_predictions_gfx1201.csv')
    saved = groups(table(BASE, 'data/uso_r2_colmode_cells_gfx1201.csv'), 'stratum', 'shape', 'tokens')
    remaining = set(REPAIRS)
    for row in predictors:
        if row['axis_at_risk'] != 'col' or int(row['s_now']) < 2:
            continue
        pin, tokens = int(row['pin']), int(row['tokens'])
        remaining.remove((pin, tokens))
        require(row['shape'] == 'llama3-8b-kv' and row['N_out'] == '1024' and row['K'] == '4096', 'repair request')
        kernel = panel[pin]['kernelName']
        baseline, column = root / 'timing', root / 'colmode'
        require(read_probe(baseline, row) == read_probe(column, row, column=True) == kernel, 'probe binding')
        case = (column / filename(row, 'probe')).read_text(), panel[pin], (1024, tokens, 4096), [0, 1, 2] * 2
        values = packets(*case)
        if pin == 1514:
            challenge(*case)
        base = axis_gate(root / 'gatepins', row, kernel, 'col', 0, 2)
        uniform = axis_gate(column, row, kernel, 'col', 2, 3)
        require(1 < base.distinct <= 1 + tokens - base.first and base.first == panel[pin]['sizeMapping']['macroTile'][1]
                and uniform.distinct == 1 and uniform.first == -1, 'column signatures')
        record = reduce_cell(row, *parse(column, row, baseline))
        measured, = saved[row['stratum'], row['shape'], row['tokens']]
        require(record['kept'] and all(round(record[key], 3) == float(measured[key])
                                       for key in ('floor', 'delta_pol', 'null')), 'paired reduction')
        print(pin, tokens, 'grid, OFF/COL', values[0], *map(hex, values[1:]), 'distinct/first→1', base.distinct,
              base.first, 'median %, median |null| %', measured['delta_pol'], measured['floor'])
    require(not remaining, 'missing incumbent repair')


def stress(root, panel):
    for label, pin, requested, tokens, names in [
        ('heur', 10475, '-1', '128', ['llama3-8b-gateup']),
        ('pin', 10555, '10555', '512', ['llama3-8b-q', 'llama3-8b-gateup', 'llama3-8b-down',
                                        'llama3-70b-q', 'llama3-70b-gateup']),
    ]:
        gates = groups(read(root / f'uso_col_gate_{label}.csv'), *KEY, 'arm', 'clause')
        text = (root / f'uso_col_args_{label}.raw.log').read_text()
        for name in names:
            key = name, tokens, requested
            rows, depth = SHAPES_COL[name]
            observed = []
            for arm, mode in [('base', 0), ('col', 2)]:
                head = f'=== {name} t={tokens} si={requested} {arm} ===\n'
                require(text.count(head) == 1, 'probe')
                payload = text.split(head)[1].split('\n=== ')[0]
                values = packets(payload, panel[pin], (rows, int(tokens), depth), [mode] * 3)
                gate = gate_log(root, key, arm, 'col', gates[(*key, arm, 'col')])
                require(gate['algo'] == str(pin) and gate['kernel'] == panel[pin]['kernelName'], 'gate identity')
                observed.append(gate)
            before, after = observed
            require(after['distinct'] == '1' and ((before['distinct'] == '1') == (pin == 10475)), 'column gate')
            if pin == 10475:
                require(values[1] == values[2] and before['hash'] == after['hash'], 'identity control')
            print(pin, name, 'grid, OFF/COL', values[0], *map(hex, values[1:]), 'distinct/first→1',
                  before['distinct'], before['first_diff'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('library', 'fp8', 'column'):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    panel = identities(args.library)
    repair(args.fp8, panel)
    stress(args.column, panel)


if __name__ == '__main__':
    main()
