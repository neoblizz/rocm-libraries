#!/usr/bin/env python3
"""Usage: codex_review_e1.py POPULATION_CSV (original E1 snapshot; CPU only)."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
from math import ceil
from pathlib import Path
import re

from codex_review_queue import require


SNAPSHOT = '4279ae282d4ab81fbd7e738cf4ddda54fce33b542dc04c85d8f369c8256fca81'


def count(driver, period, other):
    return tuple(other * ((driver + period - 1 - offset) // period) for offset in range(period))


def inspect(path):
    checksum = sha256()
    with path.open('rb') as stream:
        for part in iter(lambda: stream.read(1 << 20), b''):
            checksum.update(part)
    require(checksum.hexdigest() == SNAPSHOT, 'not the pre-timing rules snapshot')
    totals, blocked, examples, classes = Counter(), Counter(), {}, Counter()
    with path.open(newline='') as stream:
        for line, row in enumerate(csv.DictReader(stream), 2):
            height, width, depth, mask, shift, mapping, split, batch = (
                int(row[field]) for field in ('M', 'N', 'K', 'su', 'shift', 'mapping', 'gsu', 'batch'))
            tile_m, tile_n, step = map(int, row['mt'].split('x'))
            across, bands = ceil(height / tile_m), ceil(width / tile_n)
            tiles = across * bands * batch
            require(mapping in (0, 1) and mask & (mask - 1) == 0 and split >= 1, 'unsupported model')
            limit = depth // step // split >> shift
            effective = min(mask, 1 << (limit.bit_length() - 1)) if limit else 0
            starts = max(1, effective)
            shipped = min(starts, bands if mapping else across)
            column = min(starts, across)
            target = 1 << (shipped - 1).bit_length()
            predicted = mapping == 1 and shipped > 1 and target < column
            expected = dict(tiles0=across, tiles1=bands, grid=tiles, su_eff=effective, s_col=column, s_ship=shipped,
                            su_e1=target if predicted else mask, s_e1=target if predicted else column,
                            e1_fires=int(predicted), e1_changes_offsets=int(predicted))
            require(all(int(row[key]) == value for key, value in expected.items()), (line, 'model'))
            classes[row['cls']] += 1
            totals['rows'] += 1
            totals['missing-wgm'] += not bool(row['wgm'])
            if not predicted:
                continue
            require(row['cls'] == 'over' and target < 2 * shipped, 'ineffective cap')
            totals['static'] += 1
            source_split, = re.findall(r'_GSU(n?\d+)_', row['solution'])
            require(source_split in ('1', 'n1'), 'unexpected GSU token')
            if source_split == 'n1':
                totals['auto'] += 1
                require(tiles > 32, 'possible auto split on 64 CUs')
            totals['exact'] += target == shipped
            blocked[bool(depth % step), split > 1] += 1
            original = count(bands, starts, across)
            edited = count(across, target, bands)
            require(sum(original) == sum(edited) == across * bands, 'tile conservation')
            unequal = target == shipped and original[:target] != edited
            eligible = depth % step == 0 and split == 1
            totals['equal-count-unequal-histogram'] += unequal
            totals['eligible-unequal'] += eligible and unequal
            totals['eligible-exact'] += eligible and target == shipped
            if unequal and eligible:
                examples.setdefault('counts', (line, row['file'], row['pos'], height, width, depth,
                                                row['mt'], batch, original[:target], edited))
            if not eligible:
                examples.setdefault('excluded', (line, row['file'], row['pos'], height, width, depth,
                                                  row['mt'], batch, split))
    require(totals['rows'] == 250104 and totals['static'] == 2723 and totals['exact'] == 1245, 'inventory')
    print('classes', dict(classes))
    print('candidates', dict(totals))
    print('K tail, GSU>1', dict(blocked))
    for name, example in examples.items():
        print(name, *example)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('population', type=Path)
    inspect(parser.parse_args().population)
