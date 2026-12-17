#!/usr/bin/env python3
"""Usage: codex_review_skplan4.py MAG_REV [--archive DIR] — projected M3 geometry, no packet or timing claim."""

import argparse
from collections import Counter
import json
from pathlib import Path

from codex_review_graphrows import exact
from codex_review_holdout4 import holdout
from codex_review_id4 import IDS, near, timeline
from codex_review_library import SNAPSHOTS, digest as directory_hash, encoded, read, unique
from codex_review_mag import digest, dimensions
from codex_review_phase3 import keyed
from codex_review_provenance4 import PREVIOUS, identities
from codex_review_pub4 import ancestor, published
from codex_review_queue import ceildiv, require
from codex_review_real3 import build
from codex_review_schedule4 import accounting, gate
from codex_review_support4 import collisions, keys


FREEZE = '3ad736bf4c1'
PLAN = 'data/graph_mag2_sk_idset_gfx942.csv'
PRICES = 'graph/eval/graph-mag2-sk-id-predictions.csv'
FROZEN = 'graph/edits/graph-mag2-sk-frozen.json'
LOCK = '54e8d0c82d3a422451dff3f01803c7e1400329c3d2ca4d52429868504209a640'
SIZES = {'bf16': 2, 'fp8': 1, 'f32': 4}


def stage(target):
    source = published('graph-mag-2', FREEZE)
    require(ancestor(source.rev, target.rev) and digest(target, FROZEN) == LOCK, 'wrong M3 freeze')
    timeline(target, ((FREEZE, (PLAN, PRICES, FROZEN)),))
    frozen = json.loads(source.text(FROZEN), object_pairs_hook=unique)
    for entry in frozen['inputs'].values():
        require(digest(source, entry['path']) == entry['sha256'], 'M3 source')
    design = {key: row for (key,), row in keyed(source.csv(PLAN).values(), 'cell').items()}
    require(list(design) == list(map(str, range(201, 211))) == [str(item['cell']) for item in frozen['cells']],
            'incomplete M3 design')
    _, held, _ = holdout(target)
    as_graph = {key: row | dict(arch='gfx942', solution='') for key, row in design.items()}
    require(not collisions(as_graph, {mid: keys(row) for mid, row in held.items()}), 'M3 vs E')
    return source, design, frozen


def compiled(folder, design):
    bindings = build(folder / 'r54/ids942.csv', 942)
    library = folder / 'r54/lib942'
    require(directory_hash(library) == SNAPSHOTS[942], 'unknown compiled snapshot')
    mapping = read(library / 'TensileLiteLibrary_lazy_gfx942_Mapping.dat.zlib')
    solution = {}
    for key, row in design.items():
        pin = int(row['sk3_index'])
        identities(bindings, int(row['src_cell']), row)
        require(not {row['inc_uid'], row['sk3_uid']}.intersection(IDS), 'peer ID reused')
        table = mapping[max(index for index in mapping if index <= pin)]
        entry, = [item for item in read(library / (table + '.dat.zlib'))['solutions'] if item['index'] == pin]
        require(encoded(entry['solutionUid']) == row['sk3_uid'] and '_SKFTR0_' in entry['kernelName'], 'wrong UID or fixup')
        problem, info = entry['problemType'], entry['sizeMapping']
        require(entry['internalArgsSupport']['perTileExtraIters'] and entry['customKernel']['generated']
                and info['workAssignment'] == 'StaticGrid' and not info['useSubtileImpl'] and not problem['useGradient']
                and not problem['sparse'] and info['clusterDim'] == [1, 1], 'unexpected selector')
        exact(row, MT0=info['macroTile'][0], MT1=info['macroTile'][1], DU=info['depthU'], GSU_inc=1,
              probe_complete=1, probe_why='', probe_final=row['grid'], probe_tiles=row['tiles'])
        solution[key] = entry
    return solution


def accounting_pair(row):
    tiles, steps, grid, packed = dimensions(row, ('tiles', 'iters', 'grid', 'probe_skTiles'))
    height, width, step = dimensions(row, ('MT0', 'MT1', 'DU'))
    require(tiles == ceildiv(int(row['M']), height) * ceildiv(int(row['N']), width)
            and steps == ceildiv(int(row['K']), step), 'wrong geometry')
    reduction = row['probe_reduction']
    require(int(row['probe_skSplit']) == (packed if reduction == 'parallel(DP)' else 1), 'packing')
    active = gate(tiles, steps, grid, reduction)
    args = tiles, steps, grid, packed, reduction, step * (height + width) * SIZES[row['dtype']], 4 * height * width
    return active, accounting(*args), accounting(*args, per_tile=active)


def audit(target, folder):
    _, design, frozen = stage(target)
    compiled(folder, design)
    counts = Counter()
    print('cell proxy-cuts/global/per-tile transfers(proxy/conditional) segments(proxy/peak) log-depth/serial-peers')
    for record in frozen['cells']:
        key = str(record['cell'])
        row = design[key]
        active, global_plan, conditional = accounting_pair(row)
        structure = record['structure']
        tiles, steps, grid = dimensions(row, ('tiles', 'iters', 'grid'))
        stride = ceildiv(tiles * steps, grid)
        proxy = sum(pos % steps != 0 for pos in range(stride, tiles * steps, stride))
        block_bytes = 8 * int(row['MT0']) * int(row['MT1'])
        near(structure, dict(tiles=tiles, iters=steps, grid_used=grid, n_inside=proxy,
                             fix_bytes=float(proxy * block_bytes), sk_path=conditional['raw']))
        exact(row, inc_valid=row['sk3_valid'], segs=structure['segs'])
        require(row['inc_valid'] in ('pass', 'skipped(size)'), 'validation')
        counts['mode_sensitive'] += int(active)
        counts['volume_mismatch'] += int(proxy != conditional['transfers'])
        counts['segment_mismatch'] += int(structure['segs'] != conditional['peak_segments'])
        counts['skipped'] += int(row['inc_valid'] != 'pass')
        print(key, f"{proxy}/{global_plan['cuts']}/{conditional['cuts']}", f"{proxy}/{conditional['transfers']}",
              f"{structure['segs']}/{conditional['peak_segments']}", f"{record['depth']}/{conditional['rounds']}")
    print('conditional on recorded host rule, not runtime packets', dict(counts))
    return design, frozen


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('--archive', type=Path, default=PREVIOUS)
    args = parser.parse_args()
    audit(published('graph-mag-2', args.revision), args.archive)
