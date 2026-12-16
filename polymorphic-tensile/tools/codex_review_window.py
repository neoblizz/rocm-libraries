#!/usr/bin/env python3
"""Usage: codex_review_window.py TRUSTED_CORE_REV [--order | --panel-order]. CPU only."""

import argparse
from collections import Counter, defaultdict
from itertools import pairwise
from math import ceil

from codex_review_coreclosure import GATE, assignments
from codex_review_corefolds import cell_of, load
from codex_review_graphrows import Snapshot, exact
from codex_review_phase3 import keyed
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
            split = item[2] // (cell['K'] // cell['GSU']) if cell.get('GSUC') else item[2] // cell['DU'] % cell['GSU']
            groups[item[axis], split].add(item[2])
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


def ordered_frame(cell):
    require(cell['GSU'] == 1 and cell['batch'] == 1 and cell['transA'] + cell['transB'] == 'TN', 'dense TN')
    frame = list(packets(cell))
    scale = 1 if cell['dtype'] in ('fp8', 'bf8') else 2
    starts = [offset for _, _, offset in frame]
    adjacent = [sum(first == second for first, second in pairwise(starts))]
    coverage = []
    for axis, extent in enumerate((cell['MT0'], cell['MT1'])):
        first_bytes = [(item[axis] * extent * cell['K'] + item[2]) * scale for item in frame]
        first_bins = [location // 256 % 16 for location in first_bytes]
        adjacent.append(sum(first == second for first, second in pairwise(first_bins)))
        limit = min(extent, cell['N'] if axis else cell['M'])
        need = cell['DU'] * scale
        rows = {index * cell['K'] * scale % 4096 for index in range(limit)}
        windows = []
        for begin in range(0, len(frame), 64):
            residues = {location % 4096 for location in first_bytes[begin:begin + 64]}
            hits = {address % 16 for start in residues for offset in rows for address in
                    range((start + offset) // 256, (start + offset + need - 1) // 256 + 1)}
            windows.append(len(hits))
        coverage.append(tuple(windows))
    return len(frame), len(set(starts)), adjacent, tuple(coverage)


def order(snapshot, model):
    ids = 'mb42db966d8 ma94537bc1b m53192cf079 mc58fa823be m6360e4a338 m227f8e5fac meb7ffcdc17 mebc9ad09e5'
    controls = {'m8aeb547056', 'm58ef794166'}
    roster = set(ids.split()) | controls
    for row in snapshot.csv('graph/measurements.csv').values():
        label = row['mid']
        if label not in roster:
            continue
        roster.remove(label)
        base = dict(GSU=1, PGR=1, WGM=8)
        base.update(cell_of(row, False))
        changed, _, failed = model.apply_edit(base, model.parse_edit(row['edit']))
        require(not failed, label)
        if label in controls:
            base = dict(base, mapping=0)
        count, original, prior, before = ordered_frame(base)
        total, final, after, revised = ordered_frame(changed)
        require(count == total and (before != revised) == (label in controls), label)
        require((prior == after) == (label in controls), label)
        print(label, count, 'starts', original, final, 'adjacent K,A,B', prior, after,
              'all cohort coverage', [sorted(set(values)) for values in before],
              'to', [sorted(set(values)) for values in revised])
    require(not roster, ('missing witnesses', roster))


def repeats(starts):
    return sum(first == second for first, second in pairwise(starts))


def panel_order(snapshot):
    labels = ['shape', 'stratum', 'tokens']
    predictions = keyed(snapshot.csv('data/uso_r2_predictions_gfx1201.csv').values(), *labels)
    require(len(predictions) == 168, 'R2 geometry')
    for panel, field in [('cells', 'delta_on'), ('colmode_cells', 'delta_on'), ('colmode_cells', 'delta_pol')]:
        counts = Counter()
        entries = snapshot.csv('data/uso_r2_' + panel + '_gfx1201.csv')
        require(len(keyed(entries.values(), *labels)) == (168 if panel == 'cells' else 23), panel)
        for line, row in entries.items():
            entry = predictions[tuple(row[key] for key in labels)]
            exact(entry, **{key: row[key] for key in ('K', 'N_out', 'pin', 'map_OFF', 's_now')})
            exact(entry, gsu=1, su_ON=0, args_only_stagger_differs=1)
            across, down = int(entry['tiles_m']), int(entry['tiles_n'])
            axis, count = int(entry['map_OFF']), int(entry['su_eff'])
            require(axis in (0, 1) and count > 0 and count & (count - 1) == 0, line)
            coords = [remap(column, band, across, down, 8) for band in range(down) for column in range(across)]
            before = [tile[axis] % count for tile in coords]
            after = [0] * len(coords) if field == 'delta_on' else [tile[0] % count for tile in coords]
            require(len(set(before)) == int(row['s_now']), line)
            change = repeats(after) - repeats(before)
            category = 'identity' if before == after else 'more' if change > 0 else 'less' if change < 0 else 'equal'
            measured = float(row[field])
            tolerance = max(1, 3 * float(row['floor']))
            outcome = 'loss' if measured > tolerance else 'gain' if measured < -tolerance else 'within'
            counts[category, outcome] += 1
        print(panel, field, sum(counts.values()), dict(counts))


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
        failures += observed != exact
    return int(bool(failures))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--order', action='store_true')
    modes.add_argument('--panel-order', action='store_true')
    args = parser.parse_args()
    target = Snapshot(args.revision)
    if args.panel_order:
        raise SystemExit(panel_order(target))
    with load(target) as exported:
        raise SystemExit((order if args.order else audit)(target, exported))
