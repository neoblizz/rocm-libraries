#!/usr/bin/env python3
"""Usage: python3 -B tools/review9_inline.py (offline synthetic GA3 freeze audit)."""

from collections import Counter
import json
from math import ceil, isclose
from statistics import median
from struct import unpack_from

from review9_dp import DATA, blob, load, packets, require, sha
from review9_forecast import load_c


FREEZE = '6c87faa0066'


def exposed():
    frames = {}
    for prefix, commit, decoder in [('', 'ca39d019f5b', load), ('c-', '50ee0fae9f2', load_c)]:
        frame, prices, work = decoder(commit)
        images = packets(DATA / (prefix + 'packed.tsv'), prices, work)
        for row in frame['rows']:
            if row['ga'] != 3:
                continue
            key = row['id']
            require(key not in frames, key)
            for arm, split in [('S', row['natural']), ('T', row['parts'])]:
                packet = images[key, arm, 0]
                require((key, arm, 1) not in images and unpack_from('<I', packet[-1], 4)[0] == 0xc000 + split
                        and packet[3] == row['tiles'] * split and packet[5] == row['symbol'], key)
            frames[key] = row, work['jobs'][key]['tranche'], images[key, 'S', 0][4]
    return frames


def main():
    path = 'graph/busyrate9/inline.json'
    raw = blob(FREEZE, path)
    pin = json.loads(blob(FREEZE, 'orchestration/ledger/frozen.json'))['polymorphic-tensile/' + path]
    require(sha(raw) == pin['sha256'], 'freeze registry')
    manifest = json.loads(raw)
    for filename, checksum in manifest['staged'].items():
        require(sha(blob(FREEZE, filename)) == checksum, filename)
    require(sha(blob(FREEZE, 'tools/busyrate9/inline.cpp')) == manifest['files']['inline.cpp'], 'probe')
    frames = exposed()
    shapes = manifest['design']['shapes']
    commands = Counter(arg for jobs in manifest['shards'].values() for job in jobs for arg in job['argv'])
    require(len(shapes) == len(frames) == len(commands) == 883, 'frame')
    variants = {'fixed2': (2, 1), 'elect2': (2, 0), 'elect4': (4, 0), 'elect8': (8, 0)}
    for index, shape in enumerate(shapes):
        key = shape['case']
        row, panel, width = frames.pop(key)
        cell = row['cell']
        require([shape[name] for name in ('index', 'uid', 'panel', 'rows', 'cols', 'mt0', 'mt1', 'out', 'width',
                                         'tiles', 'split', 'split_arm')] ==
                [index, row['uid'], panel, cell['M'], cell['N'], cell['MT0'], cell['MT1'], row['out'], width,
                 row['tiles'], max(row['natural'], row['parts']), 'T' if row['natural'] == 1 else 'S'], key)
        dtype = ['f32', 'f16', 'bf16'].index(row['out'])
        args = [index, cell['M'], cell['N'], cell['MT0'], cell['MT1'], width, dtype]
        require(commands.pop(':'.join(map(str, args))) == 1, key)
        tiles = ceil(cell['M']/cell['MT0']) * ceil(cell['N']/cell['MT1'])
        waves = ceil(tiles/304)
        traffic = cell['M'] * cell['N'] / ((6000000 / .820512) * min(1, .015 * tiles))
        require(tiles == row['tiles'] and shape['predicted_us'].keys() == variants.keys(), key)
        for name, (parts, kept) in variants.items():
            read = 4 * traffic * (parts - kept)
            add = waves * ceil(cell['MT0'] * cell['MT1'] / width) * 4 * (parts - 1) / 2100
            sync, store = waves * 2135 / 2100, (2 if dtype else 4) * traffic
            expected = dict(sync=sync, read=read, add=add, store=store, full_minus_elect=max(read, add) + store,
                            full_minus_writers=sync + max(read, add) + (1 - kept) * store)
            require(all(isclose(value, shape['predicted_us'][name][field], rel_tol=1e-12)
                        for field, value in expected.items()), key)
    print(sha(raw), Counter(shape['panel'] for shape in shapes))
    for name in variants:
        print(name, median(shape['predicted_us'][name]['full_minus_writers'] for shape in shapes))


if __name__ == '__main__':
    main()
