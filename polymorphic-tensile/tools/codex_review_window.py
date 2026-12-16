#!/usr/bin/env python3
"""Usage: codex_review_window.py TRUSTED_CORE_REV. Fixed launch-window witnesses, CPU only."""

import argparse
from collections import defaultdict
from math import ceil

from codex_review_coreclosure import GATE, assignments
from codex_review_corefolds import cell_of, load
from codex_review_graphrows import Snapshot
from codex_review_queue import require


def remap(horizontal, vertical, across, down, mapping):
    if mapping == 0:
        return horizontal, vertical
    if mapping < 0:
        second, first = remap(vertical, horizontal, down, across, -mapping)
        return first, second
    start = vertical // mapping * mapping
    width = min(down - start, mapping)
    row, column = divmod((vertical - start) * across + horizontal, width)
    return row, column + start


def packets(cell, rr=False):
    across, down = ceil(cell['M'] / cell['MT0']), ceil(cell['N'] / cell['MT1'])
    splits, loops = cell['GSU'], cell['K'] // cell['DU']
    require(cell['K'] % cell['DU'] == 0 and loops % splits == 0, 'need exact mainloop')
    count, shift = cell['SU'], cell['shift']
    while count << shift > loops // splits:
        count //= 2
    if cell['PGR'] >= 3 and loops // splits < cell['PGR']:
        count = 0
    for physical in range(down * splits):
        if rr:
            split, logical = divmod(physical, down)
        else:
            logical, split = divmod(physical, splits)
        for column in range(across):
            row, band = remap(column, logical, across, down, cell['WGM'])
            phase = ((row, band)[cell['mapping']] % max(1, count)) << shift
            iteration = split * (loops // splits) + phase if cell.get('GSUC') else split + splits * phase
            yield row, band, iteration * cell['DU']


def exact_window(cell, frame):
    require(cell['transA'] + cell['transB'] == 'TN' and cell['batch'] == 1, 'only dense TN')
    width = 1 if cell['dtype'] in ('fp8', 'bf8') else 2
    totals, ideal, coverage = 0, 0, []
    for axis, extent in enumerate((cell['MT0'], cell['MT1'])):
        groups = defaultdict(set)
        for item in frame:
            groups[item[axis]].add(item[2])
        totals += sum(map(len, groups.values())) * extent
        ideal += len(groups) * extent
        require(cell['K'] * width % 4096 == 0, 'aligned test cases only')
        residues = {location % 16 for _, _, start in frame
                    for location in range(start * width // 256, (start * width + cell['DU'] * width - 1) // 256 + 1)}
        coverage.append(len(residues))
    return len(set(item[2] for item in frame)), *coverage, round(totals / ideal - 1, 8)


def core(model, cell):
    record = model.mechanism_state(cell)
    return record['S'], record['D_g'], record['D_g_B'], round(record['reuse_excess'], 8)


def parity(snapshot, model):
    counts = defaultdict(int)
    for row in snapshot.csv('graph/measurements.csv').values():
        if row['edit_id'] not in ('ccp_band_FA', 'ucp_E1', 'ucp_E1_identity'):
            continue
        cell = cell_of(row, False)
        cell.setdefault('GSU', 1)
        for entry in (cell, assignments(model, cell, row['edit'])):
            launch = list(packets(entry))
            windows = [exact_window(entry, launch[first:first + 64]) for first in range(0, len(launch), 64)]
            require(core(model, entry) == windows[0], (row['mid'], entry, core(model, entry), windows[0]))
            counts['first matches'] += 1
            counts['later full differs'] += any(item != windows[0] for item in windows[1:len(launch) // 64])
            counts['partial differs'] += len(launch) > 64 and len(launch) % 64 != 0 and windows[-1] != windows[0]
    require(counts['first matches'] == 38, 'E1 plus square fixed frame')
    print('E1 and square', dict(counts))


def audit(snapshot, model):
    for sign in (8, -8):
        reference = [remap(serial % 10, serial // 10, 10, 10, sign) for serial in range(100)]
        require(len(set(reference)) == 100 and model.resident_tiles(10, 10, sign, 100) == reference, 'partial band')
    print('10x10 full + short bands, both WGM signs agree')
    parity(snapshot, model)
    failures = 0
    split = dict(GATE, GSU=4, GSUC=0, occupancy=1)
    cases = {'split only': dict(split, SU=0), 'combined': split,
             'all fit interleaved': dict(split, M=512), 'all fit contiguous': dict(split, M=512, GSUC=1)}
    print('name | WG count | unique tiles | model vs exact: K offsets, A/B residues, panel excess')
    for label, cell in cases.items():
        issued = list(packets(cell))[:64]
        exact = exact_window(cell, issued)
        require(exact == exact_window(cell, list(packets(cell, True))[:64]), 'not RR-independent')
        observed = core(model, cell)
        print(label, len(issued), len({item[:2] for item in issued}), 'resident tiles',
              model.mechanism_state(cell)['n_resident'], observed, 'vs', exact)
        failures += observed[:3] != exact[:3]
    return int(bool(failures))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    target = Snapshot(parser.parse_args().revision)
    with load(target) as exported:
        raise SystemExit(audit(target, exported))
