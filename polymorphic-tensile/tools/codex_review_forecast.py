#!/usr/bin/env python3
"""Usage: codex_review_forecast.py R22 [--host] [--overlap SAMPLES_JSONL] [--historical] (CPU only)."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from codex_review_phase3 import ARMS, CELLS, check_snapshot, csv_rows, keyed, table
from codex_review_queue import BASE, ceildiv, dist, require
from codex_review_ws_panel import SAMPLES


FREEZE = '445f17d9415'
BYTES = {0: 4, 1: 8, 3: 16, 4: 2, 6: 4, 7: 2, 8: 1, 11: 1, 13: 1, 14: 1, 15: 1}
STREAMING = {(942, 3): 1240, (942, 20): 304, (942, 22): 304, (942, 26): 299, (950, 2): 1330}


def play(items, grid, stealing, reverse=False):
    remaining = dist(items)
    misses = [0] * 8
    stolen = [0] * 8
    live = [(rank % 8, False) for rank in range(grid)]
    if reverse:
        live.reverse()
    rounds = 0
    while live:
        following = []
        for home, sticky in live:
            if not sticky:
                if remaining[home]:
                    remaining[home] -= 1
                    following.append((home, False))
                    continue
                misses[home] += 1
            if stealing:
                victim = (home + 1) % 8
                if remaining[victim]:
                    stolen[victim] += 1
                    remaining[victim] -= 1
                    following.append((home, True))
                else:
                    misses[victim] += 1
        live = following
        rounds += bool(live)
    homes = dist(grid)
    expected = [count + (homes[queue - 1] if stealing else 0) for queue, count in enumerate(homes)]
    require(misses == expected and not any(remaining) and 0 in stolen, 'queue coverage')
    return rounds, stolen, ''.join(map(str, misses))


def fingerprints():
    published = table(FREEZE, 'data/feature_enable_p3_fingerprint_pred.csv')
    for grid, row in zip((14, 15, 16), published, strict=True):
        require(int(row['items']) == 304 and int(row['grid']) == grid, 'fingerprint scope')
        base, none, miss_base = play(304, grid, False)
        work, stolen, misses = play(304, grid, True)
        alt, alternate, miss_alt = play(304, grid, True, True)
        require(not any(none) and (base, work) == (float(row['rounds_wqs0']), float(row['rounds_wqs1'])), 'rounds')
        require(stolen == list(map(int, row['stolen_by_victim'].split('-')))
                and sum(stolen) == int(row['stolen_items']), 'victim totals')
        require(miss_base == row['misses_by_victim_wqs0'] and misses == miss_alt == row['misses_by_victim_wqs1'],
                'miss totals')
        require(round(work / base, 4) == float(row['ratio_wqs1_wqs0']), 'fingerprint ratio')
        print('cap', grid, 'Q/S', base, work, 'stolen', stolen, 'reversed S', alt, alternate, 'misses', misses)


def bounds(row, arm, lower, upper):
    decision = 'candidate' if min(lower, upper) < -.015 else 'keep'
    for key, expected in [('delta_best', min(lower, upper)), ('delta_worst', max(lower, upper)),
                          ('predicted_delta', (lower + upper) / 2)]:
        require(float(row[key + '_' + arm]) == round(expected, 4), (arm, row['cell'], key, expected))
    require(row['decision_' + arm] == decision, (arm, 'decision'))
    return decision


def geometry(row, tag):
    tile_m, tile_n, depth = (int(row[key]) for key in ('mt0', 'mt1', 'depthu'))
    tiles = ceildiv(int(row['M']), tile_m) * ceildiv(int(row['N']), tile_n) * int(row['B'])
    iters = ceildiv(int(row['K']), depth)
    units, gsu = int(row['cu']), int(row['gsu'])
    require(units == {942: 304, 950: 256}[tag[0]] and int(row['B']) == 1, tag)
    require(tiles == int(row['tiles']) and iters == int(row['iters']) and iters >= 2, 'tile/iteration units')
    if gsu == -1:
        gsu = max(1, min(units // tiles, int(row['K']) // (3 * depth)))
    require(gsu == int(row['gsu_eff']), 'incumbent split')
    partial = tile_m * tile_n * BYTES[int(row['pt_ComputeDataType'])]
    require(partial == tile_m * tile_n * int(row['ws_bpe']), 'workspace width')
    grid = tiles
    if tiles > units:
        grid = STREAMING[tag]
        require(grid <= tiles, 'unexpected K split')
    elif tiles < units:
        limit = min(units // tiles, iters // 8)
        grid = tiles * max(value for value in (1, 2, 3, 4, 6, 8, 12, 16) if value <= max(limit, 1))
    factor = max(1, grid // tiles)
    require((factor == 1 or grid % tiles == 0) and tiles * iters < 2**22 and iters < 65536, 'tree bounds')
    if factor > 1:
        require(grid <= 1792 and partial * grid <= 2**27, 'flag or partial budget')
    return units, tiles, iters, gsu, partial, grid, factor


def audit(row, tag, emitted, packets, stats):
    units, tiles, iters, gsu, partial, grid, factor = geometry(row, tag)
    frozen_occ = max(1, int(row['occupancy']))
    occupancy, = {int(emitted[str(tag[0]), str(tag[1]), arm]['occupancy']) for arm in ARMS}
    items = tiles * factor
    workers, actual = (min(items, units * count) for count in (frozen_occ, occupancy))
    if frozen_occ != occupancy:
        stats['occupancy mismatch'] += 1
        print(*tag, 'occ', frozen_occ, '->', occupancy, 'grid', workers, '->', actual)
    dp = ceildiv(tiles * gsu, units * frozen_occ) * ceildiv(iters, gsu)
    require(dp == int(row['dp_path']) and row['sk4_arrival_fixup'] == 'True', 'incumbent or arrival')
    tile_m, tile_n, depth = (int(row[key]) for key in ('mt0', 'mt1', 'depthu'))
    width, width_a, width_b = [BYTES[int(row[key] or row['pt_DataType'])]
                               for key in ('pt_DataType', 'pt_DataTypeA', 'pt_DataTypeB')]
    static_grid = int(row['sk_grid'])
    require(static_grid == (tiles * min(units // tiles, iters // 8) if row['reduction'] == 'parallel' else grid), tag)
    static_cost = dp if static_grid == tiles else ceildiv(tiles * iters, static_grid)
    static_term = 2 * partial / ((tile_m + tile_n) * depth * width) if static_grid != tiles else 0
    static_fix = static_term if tiles % static_grid else 0
    static_upper = static_fix * (max(2, static_grid / tiles) + 1) / dp
    require(static_cost == int(row['sk_path']) and round(static_term, 4) == float(row['c_fix']), (tag, 'static path'))
    stats['sk3 ' + bounds(row, 'sk3', (static_cost + static_fix) / dp - 1, static_upper)] += 1
    max_span = ceildiv(iters, factor)
    wire = factor if factor > 1 else 2
    split_tiles = tiles if factor > 1 else 0
    packet = [iters, items, split_tiles, wire, iters // wire, actual]
    packets[tag] = (tiles, grid, units * occupancy, partial, *packet)
    stats['cost != wire base'] += int(max_span != iters // wire)
    for arm in ('sk4', 'sk4_ws'):
        rounds, transferred, _ = play(items, workers, arm == 'sk4_ws')
        require(not any(transferred), 'default useful transfers predicted')
        expected = dict(static_grid=grid, sk_tiles=split_tiles, split=wire, items=items, grid=workers,
                        iters_per_item=max_span, resident=units * frozen_occ, rounds=rounds, stolen=0,
                        path=rounds * max_span)
        require(all(float(row[arm + '_dyn_' + key]) == value for key, value in expected.items()), (tag, arm, 'decomp'))
        require(row[arm + '_dyn_whole'] == str(factor == 1) and row[arm + '_dyn_tree_fallback'] == 'False'
                and int(row[arm + '_dp_path']) == dp, 'fallback')
        fix = 2 * partial / ((tile_m + tile_n) * depth * width_a) if split_tiles else 0
        lower = (rounds * max_span + fix) / dp - 1
        upper = (rounds * max_span + fix * (factor + 1)) / dp - 1
        stats[arm + ' ' + bounds(row, arm, lower, upper)] += 1
    adjusted, transferred, _ = play(items, actual, True)
    require(not any(transferred), 'generated occupancy transfer')
    adjusted_dp = ceildiv(tiles * gsu, units * occupancy) * ceildiv(iters, gsu)
    if workers != actual:
        stats['grid mismatch'] += 1
        print(*tag, 'rounds', rounds, '->', adjusted, 'DP', dp, '->', adjusted_dp, 'wire', packet)
    if width_a != width_b:
        cost = 2 * partial / (depth * (tile_m * width_a + tile_n * width_b))
        levels = [100 * ((adjusted * max_span + cost * coeff) / adjusted_dp - 1)
                  for coeff in (1, 1 + factor / 2, 1 + factor)]
        print(*tag, 'nominal c_fix', round(cost, 6), 'bounds incl mid %', *[round(point, 4) for point in levels])
    else:
        require((adjusted * max_span + fix) * dp == (rounds * max_span + fix) * adjusted_dp, 'changed bound')


def overlap(packets, path):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == SAMPLES, 'unreviewed panel')
    counts = Counter()
    for record in map(json.loads, raw.splitlines()):
        cell, arm = record['slot'][:2]
        if cell in ('3', '8', '12') and arm in ('Q', 'S'):
            trace = record['trace']
            packet = list(packets[942, int(cell)][4:])
            require(packet == trace['packet'] and trace['launch'][0] == packet[-1] * trace['launch'][3], 'packet')
            counts[cell, arm] += 1
    require(counts == {(cell, arm): count for cell in ('3', '8', '12') for arm, count in [('Q', 13), ('S', 14)]},
            'overlap counts')
    print('other panel only:', sum(counts.values()), 'packet matches')


def historical():
    counts = Counter()
    for arch, cells in [(942, (6, 11, 12, 15)), (950, (11, 25, 26))]:
        frozen = keyed(table(BASE, f'data/feature_enable_p2_frozen_gfx{arch}.csv'), 'cell')
        measured = keyed(table(BASE, f'data/feature_enable_p2_measured_gfx{arch}.csv'), 'cell', 'arm')
        for cell in cells:
            source, result = frozen[str(cell),], measured[str(cell), 'sk3']
            require(result['guard'] == 'enable' and result['edit_effective'] == 'StaticGrid', 'static only')
            tile_m, tile_n, depth, width, tiles, grid, iters, dp = (int(source[key]) for key in
                ('mt0', 'mt1', 'depthu', 'ws_bpe', 'tiles', 'sk_grid', 'iters', 'dp_path'))
            require(grid > tiles and grid % tiles == 0 and int(result['edit_final']) == grid, 'split mismatch')
            factor = grid // tiles
            first, second = [BYTES[int(source[key] or source['pt_DataType'])] for key in ('pt_DataTypeA', 'pt_DataTypeB')]
            fix = 2 * tile_m * tile_n * width / (depth * (tile_m * first + tile_n * second))
            low, high = (ceildiv(iters, factor) + fix) / dp - 1, (factor + 1) * fix / dp
            measured_mean = float(result['meas_delta_mean'])
            counts['original negative'] += float(source['predicted_delta']) < 0
            counts['adjusted negative'] += low + high < 0
            counts['nominal inside'] += low <= measured_mean <= high
            print('static', arch, cell, 'nominal low/mid/high, archived mean %',
                  *[round(value * 100, 4) for value in [low, (low + high) / 2, high, measured_mean]])
    print('static sensitivity', dict(counts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--host', action='store_true')
    parser.add_argument('--overlap', type=Path)
    parser.add_argument('--historical', action='store_true')
    args = parser.parse_args()
    report = args.root / 'replay/report.csv'
    check_snapshot(args.root / 'panel', report)
    emitted = keyed(csv_rows(report), 'arch', 'cell', 'arm')
    packets, stats = {}, Counter()
    for arch, cells in CELLS.items():
        original = keyed(table(BASE, f'data/feature_enable_p2_frozen_gfx{arch}.csv'), 'cell')
        fixed = keyed(table(FREEZE, f'data/feature_enable_p3_cells_gfx{arch}.csv'), 'cell')
        forecast = keyed(table(FREEZE, f'data/feature_enable_p3_frozen_gfx{arch}.csv'), 'cell')
        require(fixed.keys() == forecast.keys() == {(str(cell),) for cell in cells}, 'scope')
        for key, row in forecast.items():
            require(original[key] == fixed[key] and fixed[key].items() <= row.items(), 'frozen pin')
            audit(row, (arch, int(row['cell'])), emitted, packets, stats)
    print('cells', len(packets), dict(stats))
    fingerprints()
    if args.overlap:
        overlap(packets, args.overlap)
    if args.historical:
        historical()
    if args.host:
        for cap in (14, 15, 16):
            tiles, _, _, partial, *words = packets[942, 8]
            packets[942, f'cap{cap}'] = (tiles, cap, cap, partial, *words[:-1], cap)
        command = [Path(__file__).with_name('codex_review_static.sh'), '--packets']
        frame = ''.join(' '.join(map(str, fields)) + '\n' for fields in packets.values())
        subprocess.run(command, input=frame, text=True, check=True)


if __name__ == '__main__':
    main()
