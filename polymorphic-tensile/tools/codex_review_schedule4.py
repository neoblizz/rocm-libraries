#!/usr/bin/env python3
"""Usage: codex_review_schedule4.py [--compare] — static SK3 accounting, no fitting or launches."""

import argparse
from collections import Counter
from itertools import accumulate, pairwise
import math

from codex_review_graphrows import Snapshot, exact
from codex_review_mag import digest, dimensions
from codex_review_mag_guard import reader
from codex_review_phase3 import keyed
from codex_review_queue import ceildiv, require
from codex_review_support4 import archive


FREEZE = '76fd1895a6eb58269d5808aa473aef0280cfafc1'
PROGRAM = '10ae498b12414ffb3d91ca68e660f970c09cca7b56e01fb14645fed8b25cc106'
BYTES = {'0': 4, '7': 2, '11': 1}


def distribute(steps, groups):
    short, remainder = divmod(steps, groups)
    require(short > 0, 'empty worker')
    return [short + 1] * remainder + [short] * (groups - remainder)


def partition(tiles, steps, grid, packed, per_tile):
    require(0 < packed <= tiles and grid > 0 and (tiles - packed) % grid == 0, 'non-integral waves')
    if per_tile:
        require(grid % packed == 0, 'non-integral tile factor')
        lengths = distribute(steps, grid // packed) * packed
    else:
        lengths = distribute(steps * packed, grid)
    boundaries = list(accumulate(lengths, initial=0))
    require(len(boundaries) == grid + 1 and boundaries[-1] == packed * steps, 'coverage')
    return boundaries


def accounting(tiles, steps, grid, packed, reduction, panel, partial, per_tile=False):
    """Traverse each logical tile and charge its fragments to workers, in tile order."""
    require(min(tiles, steps, grid, packed, panel, partial) > 0, 'nonpositive launch')
    charge = partial / panel
    if reduction == 'parallel(DP)':
        require(grid == tiles * packed and packed > 1 and not per_tile, 'bad parallel fields')
        sizes = distribute(steps, packed)
        require(sum(sizes) == steps, 'parallel coverage')
        return dict(cuts=grid - tiles, transfers=grid, segments=grid, peak_segments=1,
                    rounds=0, raw=max(sizes), longest=max(sizes) + charge * (packed + 1),
                    parallel=1, fix_bytes=2 * partial * grid)
    require(reduction == 'tree', 'unsupported reduction')
    ends = partition(tiles, steps, grid, packed, per_tile)
    waves = (tiles - packed) // grid
    loads = [waves * steps] * grid
    counts = [waves] * grid
    ready = [0.] * grid
    worker = transfers = rounds = 0
    for tile in range(packed):
        start, stop = tile * steps, (tile + 1) * steps
        owner = worker
        arrivals = []
        while start < stop:
            amount = min(stop, ends[worker + 1]) - start
            require(amount > 0, 'nonpositive fragment')
            counts[worker] += 1
            loads[worker] += amount
            ready[worker] += amount
            if worker != owner:
                ready[worker] += charge
                arrivals.append(ready[worker])
            start += amount
            worker += int(start == ends[worker + 1])
        transfers += len(arrivals)
        rounds = max(rounds, len(arrivals))
        for release in arrivals:
            ready[owner] = max(ready[owner], release) + charge
    require(worker == grid and sum(loads) == tiles * steps and sum(counts) == tiles + transfers,
            'lost work or fragments')
    return dict(cuts=transfers, transfers=transfers, segments=sum(counts), peak_segments=max(counts),
                rounds=rounds, raw=max(loads), longest=waves * steps + max(ready), parallel=0,
                fix_bytes=2 * partial * transfers)


def gate(tiles, steps, grid, reduction):
    """Necessary arithmetic condition for the automatic non-USO tree path, not a launch claim."""
    return (reduction == 'tree' and tiles > 1 and grid > tiles and grid % tiles == 0
            and grid // tiles <= steps and steps % (grid // tiles) != 0)


def synthetic():
    for steps in (5, 6):
        paths = [partition(2, steps, 4, 2, local) for local in (False, True)]
        require(all(sum(stop - start for start, stop in pairwise(path)) == 2 * steps for path in paths), steps)
        global_work, local_work = [accounting(2, steps, 4, 2, 'tree', 2304, 4096, local) for local in (False, True)]
        delta = {key: local_work[key] - global_work[key] for key in ('cuts', 'fix_bytes', 'rounds', 'raw')}
        require(gate(2, steps, 4, 'tree') == (steps == 5) and delta['raw'] == 0, 'selector or span')
        if steps == 5:
            require(paths == [[0, 3, 6, 8, 10], [0, 3, 5, 8, 10]] and delta['cuts'] == -1
                    and delta['fix_bytes'] == -8192, 'uneven control')
        else:
            require(paths[0] == paths[1] and global_work == local_work, 'even control')
        print('synthetic', steps, paths, delta)


def plan(base):
    kernels = keyed(base.csv('data/feature_enable_p3_cells_gfx942.csv').values(), 'cell')
    rows = keyed(base.csv('data/graph_mag_sk_idset_gfx942.csv').values(), 'cell')
    require(set(rows) == {(str(number),) for number in range(101, 131)}, 'plan changed')
    for (label,), row in rows.items():
        source = kernels[row['src_cell'],]
        height, width, step = dimensions(source, ('mt0', 'mt1', 'depthu'))
        size = BYTES[source['pt_DataType']]
        exact(source, pt_DataTypeA=source['pt_DataType'], pt_DataTypeB=source['pt_DataType'], ws_bpe=4)
        lengths = dimensions(row, ('M', 'N', 'K'))
        rows_m, cols_n, depth = lengths
        tiles = ceildiv(rows_m, height) * ceildiv(cols_n, width)
        steps = ceildiv(depth, step)
        grid, packed, factor = dimensions(row, ('probe_final', 'probe_skTiles', 'probe_skSplit'))
        reduction = row['probe_reduction']
        exact(row, tiles=tiles, probe_tiles=tiles, iters=steps, grid=grid, probe_complete=1,
              MT0=height, MT1=width, DU=step, GSU_inc=1, sk3_valid=row['inc_valid'])
        require(row['inc_valid'] in ('pass', 'skipped(size)') and row['inc_uid'] and row['sk3_uid']
                and row['inc_uid'] != row['sk3_uid'] and grid <= 304, label)
        require(factor == (packed if reduction == 'parallel(DP)' else 1), label)
        mode = gate(tiles, steps, grid, reduction)
        work = accounting(tiles, steps, grid, packed, reduction, step * (height + width) * size,
                          4 * height * width, mode)
        args = (*lengths, height, width, step, size, size)
        yield label, row, args, (grid, packed, factor, reduction), work, mode


def historical(base):
    for stage, expected in [('p2', 34), ('p3', 13)]:
        rows = [row for row in base.csv(f'data/feature_enable_{stage}_measured_gfx942.csv').values()
                if row['arm'] == 'sk3']
        require(len(rows) == expected == len(keyed(rows, 'cell')), stage)
        status = Counter()
        for row in rows:
            if row['inc_valid'] != 'pass' or row['edit_valid'] != 'pass':
                status['not validated'] += 1
                continue
            tiles, steps, grid, packed = dimensions(row, ('edit_tiles', 'iters', 'edit_final', 'edit_skTiles'))
            require(row['reduction'] in ('tree', 'parallel'), row['cell'])
            status['auto gate candidate' if gate(tiles, steps, grid, row['reduction']) else row['reduction']] += 1
        print(stage, 'gate screen only, not scoring', dict(status))


def audit(compare):
    base = archive()
    synthetic()
    plans = list(plan(base))
    print('ID probes by path and validation', dict(Counter((row['probe_reduction'], row['inc_valid'])
                                                         for _, row, *_ in plans)))
    print('auto gate candidates', [label for label, *_, mode in plans if mode])
    print('cuts/transfers/bytes', [sum(work[key] for *_, work, mode in plans)
                                  for key in ('cuts', 'transfers', 'fix_bytes')])
    historical(base)
    if compare:
        source = Snapshot(FREEZE)
        require(digest(source, 'tools/codex_mech.py') == PROGRAM, 'untrusted program')
        with reader(source, ('codex_mech',), ()) as (model, _):
            for label, row, args, config, work, mode in plans:
                actual = model.stream_terms(model.Tile(*args), *config)
                for key, expected in work.items():
                    require(math.isclose(expected, actual[key], abs_tol=1e-10, rel_tol=1e-12), (label, key))
            control = model.Tile(16, 128, 80, 16, 64, 16, 1, 2)
            result = model.stream_terms(control, 4, 2, 1, 'tree')
            print('archived counts match; uneven synthetic, modeled cuts/bytes', result['cuts'], result['fix_bytes'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compare', action='store_true', help='also import the immutable independent design')
    audit(parser.parse_args().compare)
