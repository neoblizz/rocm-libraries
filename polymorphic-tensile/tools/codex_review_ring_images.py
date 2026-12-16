#!/usr/bin/env python3
"""Usage: codex_review_ring_images.py R51 BUILD SHIPPED_GFX1201 [--square R57/square] (CPU)."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from codex_review_colpins import PINS, identities
from codex_review_evidence import ROOT
from codex_review_library import LLVM, bodies, read, unbundle, unique
from codex_review_queue import require


MANIFEST = '56ef90209fa2c7b09a25eafb1ee4cfa6d6575a3e3aa76aebb011c775abafe9f2'
SQUARE = '914d32415dcc2e4dca1a7c1159060710ee38bfded542a473e5456036aed5f3d7'
FREEZE = '7bbfe913e27'
SCOPED = {1514: 13, 7886: 52, 9468: 91, 10132: 365, 10475: 708, 10555: 788}


def manifest(root, square=False):
    data = (root / 'manifest.json').read_bytes()
    require(sha256(data).hexdigest() == (SQUARE if square else MANIFEST), 'changed object manifest')
    result = {int(key): record for key, record in json.loads(data, object_pairs_hook=unique).items()}
    require(result.keys() == (PINS.keys() - {10475} if square else PINS.keys()), 'pin set')
    return result


def linked(path, name):
    symbols = subprocess.check_output([LLVM / 'llvm-readelf', '--dyn-syms', path], text=True)
    address, = [int(line.split()[1], 16) for line in symbols.splitlines() if line.endswith(' ' + name)]
    text = subprocess.check_output([LLVM / 'llvm-objdump', '-d', f'--start-address={address}',
                                    f'--stop-address={address + 24000}', path], text=True)
    branches = re.findall(r's_cbranch_scc0 label_LoopBeginL +// (\w+): BFA1(\w{4})', text)
    require(branches, 'missing restart')
    branch, encoded = branches[0]
    last = int(branch, 16)
    start = last + 4 * (1 + int.from_bytes(bytes.fromhex(encoded), 'big', signed=True))
    ops = [(int(offset, 16), opcode) for opcode, offset in re.findall(r'(?m)^\s*([a-z]\w*) .*?// (\w+): ', text)]
    loop = [opcode for offset, opcode in ops if start <= offset <= last]
    require(address < start < last and any(offset == start for offset, _ in ops) and loop[-1] == 's_cbranch_scc0',
            'branch decode')
    return loop, bodies(path)[name][start - address:last + 4 - address]


def check_loop(record, plain, edit, square):
    loops, codes = zip(*(linked(image, record['symbol']) for image in (plain, edit)), strict=True)
    for loop, summary in zip(loops, record['loop'], strict=True):
        require([len(loop), *(sum(op.startswith(prefix) for op in loop)
                              for prefix in ('s_', 'v_wmma', 'buffer_load'))] == summary, 'loop counts')
    if square:
        require(codes[0] and codes[0] == codes[1], 'square hot loop changed')
        return False
    old, new = map(Counter, loops)
    removed, added = old - new, new - old
    require(sum(removed.values()) - sum(added.values()) == 30 and removed['s_cselect_b32'] == 12
            and added['s_wait_alu'] == 2 and removed['s_delay_alu'] == 4, 'unexpected loop delta')
    require(sum(added[name] for name in ('s_and_not1_b32', 's_andn2_b32')) == 4, 'missing masks')
    paths = [[op for op in loop if op.startswith(('v_wmma', 'ds_', 'buffer_'))] for loop in loops]
    return paths[0] != paths[1]


def verify(root, build, shipped, square=False):
    original = identities(shipped)
    items = manifest(root, square)
    variant = 'square' if square else 'ring'
    changed, symbols, reordered = set(), set(), []
    for bundle in sorted({item['bundle'] for item in items.values()}):
        frame = {pin: item for pin, item in items.items() if item['bundle'] == bundle}
        images = [build / role / (bundle[:-3] + '.hsaco') for role in ('base', 'repeat', variant)]
        hashes = [sha256(image.read_bytes()).hexdigest() for image in images]
        require(hashes[0] == hashes[1] != hashes[2], 'repeat or alias')
        base, edit = bodies(images[0]), bodies(images[2])
        require(base.keys() == edit.keys() and not symbols.intersection(base), 'export scope')
        with TemporaryDirectory() as work:
            require(base == unbundle(shipped / bundle, 1201, Path(work)), 'not the shipped kernel bytes')
        symbols.update(base)
        changed.update(key for key in base if base[key] != edit[key])
        for role in ('base', 'repeat', variant):
            directory = build / role / 'library/gfx1201'
            mapping = read(directory / 'TensileLiteLibrary_lazy_gfx1201_UidMapping.dat.zlib')
            table = read(directory / (bundle[:-3] + '.dat.zlib'))['solutions']
            with TemporaryDirectory() as work:
                require(unbundle(directory / bundle, 1201, Path(work)) == (edit if role == variant else base),
                        'packaged and direct paths differ')
            for pin, item in frame.items():
                require(item['scoped'] == SCOPED[pin] == mapping[item['uid']], 'UID map')
                entry, = [row for row in table if row['index'] == SCOPED[pin]]
                require(entry['kernelName'] == item['symbol'] and entry['solutionUid'] == item['uid'], 'identity')
                expected = dict(original[pin], index=SCOPED[pin])
                if role == 'ring':
                    entry['sizeMapping']['MathClocksUnrolledLoop'] = expected['sizeMapping']['MathClocksUnrolledLoop']
                require(entry == expected, 'parameter change')
        for pin, item in frame.items():
            require(item['images'] == hashes[1:] and item['resources'][0] == item['resources'][1], 'manifest')
            if check_loop(item, images[0], images[2], square):
                reordered.append(pin)
    require(changed == {item['symbol'] for item in items.values()}, 'wrong changed linked bodies')
    print('shipped bytes', len(symbols), 'changed', len(changed), 'interleaving changed', sorted(reordered))
    return original, items


def forecasts(original, items):
    text = subprocess.check_output(['git', 'show', f'{FREEZE}:polymorphic-tensile/notes/codex-col-parity.md'],
                                   cwd=ROOT, text=True)
    rows = [line.split('|')[1:-1] for line in text.splitlines() if re.match(r'^\|[^|]+\|\d+,\d+,\d+\|', line)]
    require(len(rows) == 10 and len({row[0] for row in rows}) == 10, 'forecast frame')
    total = 0
    for name, shape, reference, prior, forecast, overall in rows:
        pin = int(reference)
        mapping = original[pin]['sizeMapping']
        rows_m, columns, depth = map(int, shape.split(','))
        height, width, batch = mapping['macroTile']
        steps, tail = divmod(depth, mapping['depthU'])
        require(not (tail or rows_m % height or columns % width) and batch == 1, 'edge')
        inputs = 2 if PINS[pin][4] == 'Half' else 1
        period, step = depth * inputs, mapping['depthU'] * inputs
        require(period & (period - 1) == 0 and all(value % 2 == 0 for value in (height, width)), 'alignment')
        for extent in (height, width):
            for tile_start in (0, 2 * period, 2**32 - 2 * period):
                for offset in range(0, period, step):
                    after = (tile_start + offset + step) & (2**32 - 1 - period)
                    require(after == tile_start + (offset + step) % period, 'low word wrap')
                    require((extent - 1) * period + step <= extent * period - offset, 'fixed bound')
                    total += 1
        expected = -1400 * (1 - mapping['PrefetchGlobalRead'] / steps) / items[pin]['loop'][0][0]
        combined = (100 + float(prior.split()[0].replace('−', '-'))) * (1 + expected / 100) - 100
        for field, value in [(forecast, expected), (overall, combined)]:
            require(abs(float(field.replace('−', '-')) - value) <= .000501, (name, field, value))
    print(len(rows), 'forecast rows,', total, 'aligned offset/limit checks')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('root', 'build', 'shipped'):
        parser.add_argument(argument, type=Path)
    parser.add_argument('--square', type=Path)
    args = parser.parse_args()
    forecasts(*verify(args.root, args.build, args.shipped))
    if args.square:
        verify(args.square, args.build, args.shipped, True)
