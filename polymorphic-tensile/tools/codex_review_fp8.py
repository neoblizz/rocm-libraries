#!/usr/bin/env python3
"""Usage: codex_review_fp8.py [--raw ~/pt-data/uso-fp8-r2/raw]

Recount the committed round-2 boundary experiment. Optionally reconstruct
every entry from the original logs without loading the submitted scorer.
"""

import argparse
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import re

from codex_review_evidence import table


REV = '607cc92172929fe05a43038d2ce6e8f6b5c64d1f'


def require(condition, context):
    if not condition:
        raise ValueError(context)


def read_run(root, key, mode):
    left, right, output, axis, extent = key
    path = root / f'rule_{axis}_{left}_{right}_{output}_E{extent}_uso{mode}.txt'
    lines = path.read_text().splitlines()
    require(lines and lines[-1].startswith('SUMMARY '), path.name)
    summary = dict(field.split('=', 1) for field in lines[-1].split()[1:])
    rows, cols = (extent, 4096) if axis == 'row' else (4096, extent)
    requested = dict(mode=axis, dtype=f'{left}/{right}/{output}', layout='TN', uso=mode,
                     fill='wide', M=rows, N=cols, K=4096)
    require(all(summary[field] == str(value) for field, value in requested.items()), path.name)
    kernels, refused, broken, possible, widths = {}, {}, set(), set(), []
    for number, line in enumerate(lines[:-1], 1):
        where = f'{path.name}:{number}'
        kind, index, *data = line.split()
        index = int(index)
        require(index not in kernels and index not in refused, where)
        if kind == 'ALGO_REFUSED':
            refused[index], = data
            continue
        require(kind == 'ALGO' and data[1:3] == ['of', str(extent)], where)
        result = dict(token.split('=', 1) for token in data[3:])
        distinct, first = int(data[0]), int(result['first_diff'])
        require(1 <= distinct <= extent and (first == -1 if distinct == 1 else 0 < first < extent), where)
        require(re.fullmatch('[0-9a-f]{16}', result['hash']), where)
        kernels[index] = result['name']
        tile = re.search(r'_MT(\d+)x(\d+)x\d+_', kernels[index])
        require(tile, where)
        width = int(tile[1 if axis == 'row' else 2])
        widths.append(width)
        if extent > width:
            possible.add(index)
        if distinct > 1:
            broken.add(index)
            require(first % width == 0, where)
    observed = (len(kernels), len(kernels) - len(broken), len(broken), len(refused))
    require(observed == tuple(int(summary[field]) for field in
                              ('ran', 'uniform', 'nonuniform', 'refused')), path.name)
    require(widths, path.name)
    return kernels, refused, broken, possible, min(widths)


def boundaries(raw):
    rows = table(REV, 'data/uso_r2_rule_gfx1201.csv')
    expected = {(left, right, output, axis, extent)
                for left, right, output, axis in product(('f8', 'bf8'), ('f8', 'bf8'),
                                                        ('f32', 'bf16'), ('col', 'row'))
                for extent in ((16, 17, 32, 33) if output == 'f32' else (17, 33))}
    totals, ids, statuses = defaultdict(Counter), defaultdict(set), Counter()
    for row in rows:
        output, axis, extent = row['d'], row['axis'], int(row['extent'])
        key = row['a'], row['b'], output, axis, extent
        expected.remove(key)
        admitted, refused, width, possible, breaks, misses, false_pos, violations = (
            int(row[field]) for field in ('admitted', 'refused', 'mt_min_axis', 'pred_possible',
                                          'broke_off', 'misses', 'false_pos', 'policy_violations'))
        broken_ids = {int(index) for index in row['broke_ids'].split()}
        off = extent <= width
        require(len(broken_ids) == breaks and possible - false_pos == breaks - misses, key)
        require((row['policy'] == 'OFF') == off and violations == (breaks if off else 0), key)
        paired = output == 'f32'
        if paired:
            require(row['admit_refuse_sets_identical'] == '1' and int(row['on_admitted']) == admitted, key)
        else:
            require(not any(row[field] for field in ('on_admitted', 'on_nonuniform', 'admit_refuse_sets_identical')), key)
        if raw:
            algo, reject, bad, potential, minimum = read_run(raw, key, 0)
            require((len(algo), len(reject), bad, len(potential), minimum, len(bad - potential)) ==
                    (admitted, refused, broken_ids, possible, width, misses), key)
            ids[output].update(algo)
            statuses.update(reject.values())
            if paired:
                on, denied, failed, _, _ = read_run(raw, key, 1)
                require((on, denied, len(failed)) == (algo, reject, int(row['on_nonuniform'])), key)
        totals[output, axis].update(cells=1, pairs=paired, admitted=admitted, refused=refused,
                                    possible=possible, breaks=breaks, misses=misses, false_pos=false_pos,
                                    negative=admitted - possible, off_cells=off, off_admitted=off * admitted,
                                    violations=violations, no_break_on=not off and not breaks,
                                    failed_on=int(row['on_nonuniform'] or 0))
    require(not expected, expected)
    for label, counts in sorted(totals.items()):
        print(*label, dict(counts))
    if raw:
        print('distinct indices', {key: len(value) for key, value in ids.items()}, 'off refusals', dict(statuses))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--raw', type=Path)
    boundaries(parser.parse_args().raw)
