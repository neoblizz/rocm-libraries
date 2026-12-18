#!/usr/bin/env python3
"""Usage: python3 -B tools/review11_census.py [steering-commit] (CPU only)."""

from collections import Counter
import json
from pathlib import Path
import re
import sys

import yaml

from review9_clock import blob, require, sha
from review10_census import audit


def reconcile(source, baseline, cover):
    raw = blob(cover, 'graph/cover11/census.json')
    report = json.loads(raw)
    receipt, = (row for row in map(json.loads, blob(cover, 'orchestration/ledger/ledger.jsonl').splitlines())
                if row.get('kind') == 'cover11-baseline')
    require(receipt['sha256'] == sha(raw) and report['files'].keys() == source['files'].keys(), 'census binding')
    for field in ('all', 'gfx942', 'by_first_reason', 'screened', 'tree'):
        require(receipt[field] == report[field], field)
    groups, strata = {}, Counter()
    for name, row in report['files'].items():
        old = source['files'][name]
        require(row['reason'] == old['reason'] and row['keys'] == sum(row['by_macro_size'].values())
                and row['solutions'] == sum(row['by_macro'].values()), name)
        if 'strata' in old:
            require(old['strata'] == row['by_macro_size'] and old['solutions'] == row['solutions'], name)
        if name in baseline:
            for cell, count in old['strata'].items():
                strata['/'.join((old['dtype'], old['layout'], cell))] += count
        for key in ('all', row['reason'], *(['gfx942'] if name.startswith('gfx942/') else [])):
            groups.setdefault(key, Counter()).update(files=1, solutions=row['solutions'], exact_keys=row['keys'],
                                                     file_cells=len(row['by_macro_size']))
    require(groups == dict(report['by_first_reason'], all=report['all'], gfx942=report['gfx942']) and
            strata == report['screened']['keys_by_stratum'], 'census reconciliation')
    print('ledger', sha(raw), len(strata), 'screened strata')


def check(revision='dfcad6a9bee', cover='f504201acb3'):
    baseline = audit('268675db651')
    source = json.loads(blob('268675db651', 'graph/eval10/l-census.json'))
    reconcile(source, baseline, cover)
    root = Path(__file__).resolve().parents[2] / source['base']
    table = json.loads(blob(revision, 'graph/steer11-abi-census.json'))
    expected = {tuple(row['group']): (row['files'], row['keys']) for row in table}
    require(len(expected) == len(table), 'duplicate group')
    counts, keys = Counter(), Counter()
    totals = Counter()
    for name, row in source['files'].items():
        reason = row['reason']
        if reason not in ('input_or_output_type', 'scale_aux_amax_or_gradient') and name not in baseline:
            continue
        raw = (root / name).read_bytes()
        header = re.search(rb'\nProblemType:\n(.*?)(?=\n[A-Za-z])', raw, re.S)[1]
        problem = yaml.load(header, Loader=yaml.CSafeLoader)
        types = ('f32', 'f64', 'c32', 'c64', 'f16', 'i8x4', 'i32', 'bf16', 'i8', 'i64', 'xf32',
                 'f8n', 'b8n', 'f8b8n', 'b8f8n')
        left, right = [problem.get('DataType' + axis, problem['DataType']) for axis in 'AB']
        output = problem['DestDataType']
        require('/'.join(types[index] for index in (left, right, output)) == row['dtype'], name)
        entries = raw.split(b'\nSolutions:\n', 1)[1].split(b'\nExactLogic:', 1)[0].count(b'\n- ') + 1
        require(entries == row['solutions'], (name, entries, row['solutions']))
        if name in baseline:
            tier = 'baseline'
        else:
            count = sum(index in range(11, 15) for index in (left, right))
            family = ('complex' if left in (2, 3) else f'{types[left]}/{types[output]}',
                      'fp8xf16-mixed', 'fp8xfp8')[count]
            scale = problem.get('UseScaleAB') or '-'
            cd = bool(problem.get('UseScaleCD'))
            amax = bool(problem.get('OutputAmaxD'))
            aux = bool(problem.get('Gradient') or problem.get('UseE'))
            full = all((problem.get('ActivationType') == 'hipblaslt_all', problem.get('Activation'),
                        problem.get('UseScaleAlphaVec'), problem.get('BiasSrc') == 'D', problem.get('UseBias') == 1))
            converted = problem['DataType'] != left
            kind = Path(name).parent.name
            group = (reason, family, f'scaleAB={scale}', f'scaleCD={cd}', f'amax={amax}', f'E/grad={aux}',
                     f'fullepi={full}', f'conv={converted}', kind)
            counts[group] += 1
            keys[group] += row['keys']
            if count != 2 or kind != 'GridBased' or converted or aux or amax or not full:
                continue
            tier = f'{scale}/CD={cd}'
        totals[tier, 'files'] += 1
        totals[tier, 'entries'] += entries
        totals[tier, 'keys'] += row['keys']
    require({group: (value, keys[group]) for group, value in counts.items()} == expected, 'ABI census')
    print(len(counts), 'groups', sum(counts.values()), 'files', sum(keys.values()), 'keys')
    for tier in sorted({name for name, _ in totals}):
        print(tier, *(totals[tier, field] for field in ('files', 'entries', 'keys')))


if __name__ == '__main__':
    check(*sys.argv[1:])
