#!/usr/bin/env python3
"""Usage: codex_review_r2pins.py 33466f469a0 R2_ARCHIVE BASE_GFX1201 E1_GFX1201 (CPU replay)."""

import argparse
from collections import Counter, defaultdict
from math import isfinite
from pathlib import Path
import re
from unittest.mock import patch

from codex_review_corefolds import cell_of, load
from codex_review_fp8 import filename, read_probe
from codex_review_graphrows import Snapshot, exact
from codex_review_library import read as unpack
from codex_review_phase3 import keyed
from codex_review_queue import require
from codex_review_window import remap, repeats


def metadata(folder, pins):
    lookup = unpack(folder / 'TensileLiteLibrary_lazy_gfx1201_Mapping.dat.zlib')
    inverse = unpack(folder / 'TensileLiteLibrary_lazy_gfx1201_UidMapping.dat.zlib')
    needed = defaultdict(set)
    for pin in pins:
        needed[lookup[max(index for index in lookup if index <= pin)]].add(pin)
    selected = {}
    for table, group in needed.items():
        for entry in unpack(folder / f'{table}.dat.zlib')['solutions']:
            index = entry['index']
            if index not in group:
                continue
            require(index not in selected and inverse[entry['solutionUid']] == index, index)
            selected[index] = entry
    require(pins == selected.keys(), 'incomplete compiled identity map')
    return selected


def packet(folder, geo, record, column):
    path = folder / filename(geo, 'probe')
    require(read_probe(folder, geo, column=column) == record['kernelName'], path.name)
    mapping = record['sizeMapping']
    tiles = mapping['macroTile']
    exact(geo, mt=f"{tiles[0]}x{tiles[1]}x{mapping['depthU']}", su_OFF=mapping['staggerU'],
          shift_OFF=mapping['staggerStrideShift'], map_OFF=mapping['staggerUMapping'], gsu=1)
    types = {'Half': 'f16', 'Float8': 'f8', 'BFloat8': 'bf8', 'Float': 'f32'}
    problem = record['problemType']
    operands = [types[problem[operand + 'Type']] for operand in ('a', 'b', 'd')]
    require(operands == re.split('/|->', geo['stratum']), (path.name, operands))
    require(problem['transA'] and not problem['transB'], path.name)
    text = path.read_text()
    words = re.findall(r'internalArgs1: (.*?) \((\d+)\)', text)
    require(len(words) == (6 if column else 4) and len(set(words)) == 1, path.name)
    payload, number = words[0]
    value = int.from_bytes(bytes.fromhex(payload), 'little')
    require(value == int(number) and value >> 16 == 0x0801, path.name)
    wgm = value & 65535
    require(wgm in (1, 8), path.name)
    prefetch, = re.findall(r'_PGR(\d+)', record['kernelName'])
    return wgm, int(prefetch), mapping['CUOccupancy']


def adjacent(geo, wgm, column):
    across, down = int(geo['tiles_m']), int(geo['tiles_n'])
    axis, count = int(geo['map_OFF']), int(geo['su_eff'])
    coords = [remap(horizontal, vertical, across, down, wgm) for vertical in range(down) for horizontal in range(across)]
    before = [item[axis] % count for item in coords]
    after = [item[0] % count for item in coords] if column else [0] * len(coords)
    shift = repeats(after) - repeats(before)
    return 'identity' if before == after else 'more' if shift > 0 else 'less' if shift < 0 else 'equal'


def wgp_price(graph, cell, edit, constants):
    resident = graph.resident_tiles
    require(cell['arch'] == 'gfx1201' and cell['GSU'] == 1, cell)
    expected = 64 * cell['occupancy']

    def halve(across, down, wgm, slots):
        require(slots == expected and wgm == cell['WGM'], (slots, expected, wgm))
        return resident(across, down, wgm, slots // 2)

    with patch.object(graph, '_STATE_MEMO', {}), patch.object(graph, 'resident_tiles', side_effect=halve) as visits:
        result = graph.predict(cell, edit, constants)
        require(visits.call_count and not result['refusals'] and isfinite(result['delta_pct']), result)
        return result['delta_pct']


def audit(core, archive, original, repair, wgp):
    dims = ('shape', 'stratum', 'tokens')
    probes = keyed(core.csv('data/uso_r2_predictions_gfx1201.csv').values(), *dims)
    pins = {int(row['pin']) for row in probes.values()}
    require(len(probes) == 168 and len(pins) == 37, 'R2 identity roster')
    baseline = metadata(original, pins)
    require(baseline == metadata(repair, pins), 'compiled records differ')
    print(len(pins), 'joined records; both libraries agree')
    ledger = keyed([item for item in core.csv('graph/measurements.csv').values()
                    if item['edit_id'] in ('uso1', 'uso2_col') and item['source'].startswith('data/uso_r2_')],
                   'source', 'edit_id')
    require(len(ledger) == 214, 'R2 contrast roster')
    with load(core) as graph:
        constants = graph.load_constants(None)
        for stem, folder in [('cells', 'timing'), ('colmode_cells', 'colmode')]:
            source = 'data/uso_r2_' + stem + '_gfx1201.csv'
            traces, outcomes, effects = Counter(), Counter(), defaultdict(list)
            for line, result in core.csv(source).items():
                geo = probes[tuple(result[key] for key in dims)]
                exact(result, pin=geo['pin'], K=geo['K'], N_out=geo['N_out'])
                record = baseline[int(geo['pin'])]
                wgm, pgr, occupancy = packet(archive / folder, geo, record, folder == 'colmode')
                traces[wgm, record['sizeMapping']['workGroupMapping'], occupancy] += 1
                for arm in (['uso1', 'uso2_col'] if folder == 'colmode' else ['uso1']):
                    row = ledger.pop((f'{source}:{line}', arm))
                    exact(row, solution=geo['pin'], M=geo['N_out'], N=geo['tokens'], K=geo['K'])
                    cell = cell_of(row, False)
                    confirmed = dict(cell, WGM=wgm, PGR=pgr, GSU=1)
                    sensitivity = dict(confirmed, occupancy=occupancy)
                    prices = []
                    for specimen in [cell, confirmed, sensitivity]:
                        price = graph.predict(specimen, graph.parse_edit(row['edit']), constants)
                        require(not price['refusals'] and isfinite(price['delta_pct']), row['mid'])
                        prices.append(price['delta_pct'])
                    effects[arm, 'packet'].append(abs(prices[1] - prices[0]))
                    effects[arm, 'occupancy'].append(abs(prices[2] - prices[1]))
                    if wgp:
                        revised = wgp_price(graph, sensitivity, graph.parse_edit(row['edit']), constants)
                        effects[arm, 'wgp vs 64xmetadata'].append(abs(revised - prices[2]))
                        effects[arm, 'wgp vs default'].append(abs(revised - prices[0]))
                    measured = float(row['meas_pct'])
                    tolerance = max(1, 3 * float(result['floor']))
                    sign = 'loss' if measured > tolerance else 'gain' if measured < -tolerance else 'within'
                    outcomes[arm, adjacent(geo, wgm, arm == 'uso2_col'), sign] += 1
            print(stem, 'observed, stored WGM, metadata occupancy:', dict(traces))
            print('ordered starts', dict(outcomes))
            for label, gaps in effects.items():
                print(label, 'changed, over 1 pp, max', sum(gap > 1e-8 for gap in gaps),
                      sum(gap > 1 for gap in gaps), round(max(gaps), 5))
    require(not ledger, 'unmatched R2 evidence')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('core')
    for name in ('archive', 'baseline', 'repair'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--wgp', action='store_true', help='isolate the 32 WGP window sensitivity')
    args = parser.parse_args()
    audit(Snapshot(args.core), args.archive, args.baseline, args.repair, args.wgp)
