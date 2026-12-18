#!/usr/bin/env python3
"""Usage: review_starts.py DEVICE_ROOT [steer8.wave1 --out JSON] (offline wave-1 audit)."""

from collections import Counter
import json
from math import prod
from pathlib import Path
import sys

from codex_review_library import encoded, read
from review_wave1 import AXES, ROOT, require


def catalog(root):
    solutions = {}
    for kind in ('GridBased', 'Equality'):
        directory = root / kind / 'Tensile/library/gfx942'
        for table in read(directory / 'TensileLiteLibrary_lazy_gfx942_Mapping.dat.zlib').values():
            for solution in read(directory / (table + '.dat.zlib'))['solutions']:
                key = kind, encoded(solution['solutionUid'])
                require(key not in solutions, key)
                solutions[key] = solution
    return solutions


def resolve(row, size):
    width, height, batch = size['macroTile']
    require(batch == 1, row['id'])
    tiles = (-(-row['M'] // width), -(-row['N'] // height))
    count = prod(tiles) * row.get('batch', 1)
    loops = row['K'] // size['depthU']
    split = size['globalSplitU']
    if split == -1:
        split = max(1, min(304 // count, loops // 3, 2**24 // count,
                           (2**32 - 1) // prod(size['workGroup']) // count))
        if size['globalAccumulation'] == 3 and size['synchronizerSizePerWG'] * count > 409600 * 16:
            split = 1
    require(split > 0, row['id'])
    mapping = size['staggerUMapping']
    require(mapping in (0, 1, 4), row['id'])
    stagger, stride = size['staggerU'], 1 << size['staggerStrideShift']
    require(not stagger & (stagger - 1), row['id'])
    starts = 1
    for lane in range(split):
        iterations = len(range(lane, loops, split))
        if size['PrefetchGlobalRead'] >= 3 and iterations < size['PrefetchGlobalRead']:
            continue
        possible = min(stagger, iterations // stride)
        if possible >= 2 and mapping in (0, 1):
            mask = (1 << (possible.bit_length() - 1)) - 1
            starts = max(starts, len({driver & mask for driver in range(min(tiles[mapping], stagger))}))
    return dict(gsu=split, starts=starts, preserved=AXES if starts == 1 else [AXES[1 - mapping]])


def main(root, other=None):
    solutions = catalog(Path(root))
    reference = {} if other is None else {item['id']: item['st'] for item in json.loads(Path(other).read_text())}
    counts, partial, splits = Counter(), Counter(), Counter()
    for line in (ROOT / 'ledger/libsample_mi300x_wave1.jsonl').read_text().splitlines():
        row = json.loads(line)
        key = row['id']
        if row['status'] == 'no_incumbent':
            continue
        solution = solutions[row['library'], row['uid']]
        require(solution['index'] == row['solution_index'] and solution['name'].startswith(row['kernel']), key)
        size = solution['sizeMapping']
        require((size['staggerU'], size['staggerUMapping']) == (row['su'], row['sum']), key)
        result = resolve(row, size)
        observed = row['observed']
        if row['status'] == 'invalid':
            axis = 'cols' if row['M'] == 1 else 'rows'
            partial[axis in result['preserved'], observed['su_on_' + axis], observed['uso1_' + axis]] += 1
            continue
        if other is not None:
            expected = reference.pop(key)
            require(all(expected[field] == value for field, value in result.items()), (key, result, expected))
        passes = [axis for axis in AXES if observed['su_on_' + axis] == 'pass']
        require(set(result['preserved']) <= set(passes), key)
        counts[result['starts'] == 1, result['preserved'] == passes] += 1
        splits[size['globalSplitU'], result['gsu'] > 1] += 1
    require(not reference, 'extra predictions')
    print('single start, exact:', counts)
    print('serialized GSU, resolved split:', splits)
    print('partial: protected, off, USO1:', partial)


if __name__ == '__main__':
    main(*sys.argv[1:])
