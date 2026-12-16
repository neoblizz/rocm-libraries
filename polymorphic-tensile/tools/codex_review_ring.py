#!/usr/bin/env python3
"""Usage: codex_review_ring.py R51 [--rev REV] [--report DETAIL] | R57/square --square (offline)."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from math import comb, prod
from pathlib import Path
import re
from statistics import fmean, median, stdev
import struct
import subprocess

from codex_review_colpins import PINS, packets
from codex_review_evidence import ROOT
from codex_review_library import digest, encoded, unique
from codex_review_queue import require
from codex_review_ring_images import SCOPED, manifest


BUILD = '11bddd4db00eef757135c176273ad2b8b7c7aeff04cb8e5c96b9f406260ffa7f'
SQUARE_BUILD = 'c788853b7e94dff5846936725946686a375d0707ec352c37e9f4586515f66e82'
SQUARE_RAW = '083cd1c0a3381d898c65da489fc6f2d476e530bd6cadc86ceb6dcd246a9c9942'
DEVICE = 'DEVICE gfx1201 32 70226015 70226015 2520000'
RAW = '6af0cef23466be041cdd2b9ebb91c88adb821834f25842678b344d0eda621118'
TIMED = '75d7635b6b27058fc788478a702508bd72e4721aacf46866ec14fb1ecd423ca8'
CASES = {
    'bb512': (1514, 'bb', 1024, 512, 4096, 64),
    'fb512': (7886, 'fb', 1024, 512, 4096, 64),
    'ff512': (9468, 'ff', 1024, 512, 4096, 64),
    'kv2048': (10132, 'hh', 1024, 2048, 4096, 12),
    'kv8192': (10132, 'hh', 1024, 8192, 4096, 4),
    'q512': (10555, 'hh', 4096, 512, 4096, 12),
    'gate512': (10555, 'hh', 14336, 512, 4096, 4),
    'bigq512': (10555, 'hh', 8192, 512, 8192, 4),
    'biggate512': (10555, 'hh', 28672, 512, 8192, 2),
    'gate128': (10475, 'hh', 14336, 128, 4096, 12),
}
HALVES = ('ACNR', 'RNCA', 'CNRA', 'ARNC', 'NRAC', 'CARN', 'RACN', 'NCAR')
HASH = r'[0-9a-f]{64}'


def sha(data):
    return sha256(data).hexdigest()


def panel(root, revision, square):
    items = manifest(root, square)
    build = SQUARE_BUILD if square else BUILD
    edit = 'square' if square else 'ring'
    require(digest(root / 'raw') == (SQUARE_RAW if square else RAW), 'raw snapshot drift')
    require(square or digest(root / 'timed') == TIMED, 'timing snapshot drift')
    inventory = [name for name in CASES if not square or name != 'gate128']
    cells = {}
    for suffix, names in [('', inventory[:5]), ('_controls', inventory[5:])]:
        key = f'{revision}:polymorphic-tensile/data/codex_col_{edit}_gfx1201{suffix}.json'
        part = json.loads(subprocess.check_output(['git', 'show', key], cwd=ROOT), object_pairs_hook=unique)
        frame = part.pop('cells')
        expected = dict(build=build, device=DEVICE, manifest={str(pin): item for pin, item in items.items()})
        require(frame.keys() == set(names) and json.dumps(part, sort_keys=True) == json.dumps(expected, sort_keys=True),
                'envelope/provenance')
        cells.update(frame)
    return items, {name: cells[name] for name in inventory}


def exact(rows, columns, depth, size):
    packing = '<' + str(rows) + ('e' if size == 2 else 'f')
    parts = [struct.pack(packing, *((1 + row % 7) * (1 + col % 5) * (-1)**col * depth / 1024
                                    for row in range(rows))) for col in range(10)]
    state = sha256()
    for col in range(columns):
        state.update(parts[col % 10])
    return state.hexdigest(), sha(parts[0])


def probe(root, name, arm, item, record, start, general, square, *, text=None):
    pin, dtype, rows, columns, depth, _ = CASES[name]
    half = dtype == 'hh'
    mode = 0 if arm == 'A' else 2
    group = 256 if pin == 10555 else 128
    stagger = min(8, columns // item['shape'][1]) if square and mode else 32
    mapping = dict(macroTile=item['shape'], workGroup=[group, 1, 1], staggerU=stagger,
                   staggerUMapping=int(pin != 10475), staggerStrideShift=2 if pin in (10132, 10555) else 1,
                   depthU=32 if pin in (10132, 10555) else 64 if half else 128)
    symbol = item['symbol']
    if text is None:
        text = (root / 'raw' / name / f'{arm}.log').read_bytes().decode()
    lines = text.splitlines()
    grid, original, column = packets(text, dict(kernelName=symbol, sizeMapping=mapping), (rows, columns, depth), [mode])
    word = column if mode else original
    edit = 'square' if square else 'ring'
    relative = (edit if arm == 'R' else 'base') + '/library/gfx1201/'
    prefix = f'loaded code object {Path.home()}/pt-build/codex-col-parity/{relative}'
    identity = f"{SCOPED[pin]} {item['uid']} {sha(symbol.encode())}"
    require(lines[:11] == [DEVICE, start, prefix + 'Kernels.so-000-gfx1201.hsaco',
                           f'OBS {arm} {mode} {identity} 0',
                           f'Running kernel: {symbol} [MatchingTag: ContractionSolution::MatchingTag::Others]',
                           'OCCUPANCY: 2', 'WGM: 8, WGMXCC: 1, WGMXCCCHUNK: 0, WGMXCCSPLITK: 0',
                           f'StaggerUMapping: {word >> 29}, StaggerU: {stagger}, StaggerUStrideShift: {(word >> 24) & 31}',
                           'PureGemmArgBit: 0 (capability 0)', prefix + item['bundle'], 'Kernel ' + symbol], 'path')
    packet = bytearray()
    pointers = {}
    for line in lines[12:-2]:
        match = re.fullmatch(r'\[(\d+)\.\.(\d+)\] (\w+): ((?:[0-9a-fA-F]{2} )+)\(([^()]+)\)', line)
        require(match and int(match[1]) == len(packet), 'missing or reordered field')
        data = bytes.fromhex(match[4])
        number = int.from_bytes(data, 'little')
        expected = str(number)
        if len(packet) in (32, 40, 72, 80):
            require(match[3] == {32: 'a', 40: 'b', 72: 'd', 80: 'c'}[len(packet)] and len(data) == 8, 'pointer')
            expected = hex(number)
            pointers[match[3]] = number
            data = bytes(8)
        if len(packet) == 64:
            expected = format(2**-10, '.6g')
        packet.extend(data)
        require(match[5] == expected and int(match[2]) == len(packet) - 1, 'byte/value conflict')
    require(pointers['c'] == pointers['d'], 'C/D alias')
    pitch = (2 if half else 1) * depth
    spans = sorted([(pointers['a'], rows * pitch, 2 * pitch), (pointers['b'], columns * pitch, 2 * pitch),
                    (pointers['d'], rows * columns * (2 if half else 4), 256)])
    end = 1
    for base, size, alignment in spans:
        require(base >= end and base % alignment == 0 and base + size <= 2**64, 'overlap or alignment')
        end = base + size
    words = [1, word, 0x08010008, grid, rows, columns, 1, depth, 0, 0, 0, 0, depth, 0, depth, 0, 0x3a800000,
             0, 0, 0, 0, 0, rows, 0, rows, 0]
    require(packet == struct.pack('<26I', *words) + bytes(100 if pin == 10555 else 104), 'packet extent')
    actual = f"{arm} {mode} {identity} {item['images'][int(arm == 'R')]} {sha(packet)} {word} {grid} {group}"
    require(record == dict(binding=actual, packet=packet.hex(), validation=general.split()[-4:]), 'portable probe')
    require(lines[-2:] == [general, f'COMPLETE probe {name}'], 'probe result')
    return actual


def validations(lines, name, item):
    _, dtype, rows, columns, depth, _ = CASES[name]
    size = 2 if dtype == 'hh' else 4
    width = item['shape'][1]
    reference = exact(rows, columns, depth, size)
    seen, results = set(), {}
    expected = [(fill, arm, trial) for fill in ('exact', 'columns', 'general') for arm in 'ACNR' for trial in range(3)]
    for line, (fill, arm, trial) in zip(lines, expected, strict=True):
        prefix = f'VALID {arm} {fill} {trial} {rows * columns * size} {columns} '
        match = re.fullmatch(prefix + rf'(0|[1-9]\d*) (-1|[1-9]\d*) ({HASH}) ({HASH})', line)
        require(match and match[3] != match[4], 'output record')
        bad, first = map(int, match.groups()[:2])
        if fill == 'exact':
            require(match.groups()[2:] == reference, 'integer control SHA')
        if fill == 'columns' and arm in 'AN' and columns > width:
            require(first == width and 0 < bad <= rows * (columns - width) and bad % width == 0,
                    'unexpected mapping-1 control for this snapshot')
        else:
            require((bad, first) == (0, -1), 'mismatch')
        group = 'same' if fill == 'exact' or columns == width else 'on' if arm in 'AN' else 'column'
        key = fill, group
        if key not in results:
            require(match[3] not in seen, 'contradictory whole D')
            seen.add(match[3])
        require(results.setdefault(key, match.groups()) == match.groups(), 'different bytes or counts')
    return int(lines[12].split()[6]), dict(zip('ACNR', lines[24::3], strict=True))


def replay(root, name, item, cell, square):
    pin, dtype, rows, columns, depth, launches = CASES[name]
    launches *= 2 if square else 1
    build = SQUARE_BUILD if square else BUILD
    require(encoded(item['uid']) == PINS[pin][2] and item['scoped'] == SCOPED[pin], 'UID')
    require(prod(item['shape']) > 0 and sha(item['symbol'].encode()).startswith(PINS[pin][3]), 'tile')
    start = f"{name} {dtype} {rows} {columns} {depth} {SCOPED[pin]} {item['uid']}"
    folder = root / 'raw' / name
    verify = (folder / 'verify.log').read_bytes().decode()
    gate = json.loads((folder / 'gate.json').read_bytes(), object_pairs_hook=unique)
    probes = cell['probes']
    require(probes.keys() == set('ACR') and gate == dict(build=build, device=DEVICE, verify=verify, probes=probes), 'gate')
    require(cell.keys() == {'chunks', 'verify', 'probes'} and verify == '\n'.join(cell['verify']) + '\n', 'verify')
    lines = cell['verify']
    bad, general = validations(lines[6:-1], name, item)
    binding = {arm: probe(root, name, arm, item, probes[arm], 'START probe ' + start, general[arm], square)
               for arm in 'ACR'}
    binding['N'] = 'N' + binding['A'][1:]
    paths = ['DISPATCH ' + binding[arm] for arm in 'ACNR']
    require(lines[:6] == [DEVICE, 'START verify ' + start, *paths] and lines[-1] == 'COMPLETE verify ' + name, 'frame')
    chunks = cell['chunks']
    require(len(chunks) == (5 if name == 'gate128' else 3), 'locks')
    blocks = []
    for chunk, trace in enumerate(chunks):
        path = root / ('raw' if square else 'timed') / name / f'chunk{chunk}.log'
        payload = path.read_bytes()
        require(sha(build.encode() + payload) + '\n' == path.with_suffix('.sha256').read_text(), 'commitment')
        require(payload.decode() == '\n'.join(trace) + '\n' and len(trace) == 75, 'timing transcript')
        require(trace[:10] == [DEVICE, 'START bench ' + start, *paths, *general.values()]
                and trace[-1] == 'COMPLETE bench ' + name, 'timing binding')
        for local, half in enumerate(HALVES):
            times = []
            for position, arm in enumerate(half + half[::-1]):
                line = trace[10 + 8 * local + position]
                prefix = f'SLOT {len(blocks)} {position} {binding[arm]} {launches}'
                require(re.fullmatch(prefix + r'( (?:0|[1-9]\d*)\.\d{9}){7}', line), 'wrong slot or events')
                values = list(map(float, line.split()[-7:]))
                for value in values:
                    elapsed, = struct.unpack('<f', struct.pack('<f', value * launches / 1000))
                    require(0 < elapsed < 90000 and abs(value - 1000 * elapsed / launches) < 5.01e-10,
                            'not a rounded HIP float ms per batch')
                times.append((arm, median(values), fmean(values)))
            blocks.append(times)
    return bad, blocks


def ratio(edit, reference):
    return 100 * (edit - reference) / reference


def ranks(count):
    tail = [sum(comb(count, heads) for heads in range(rank)) for rank in range(1, count + 1)]
    low = sum(40 * value <= 2**count for value in tail)
    return low, count + 1 - low


def contrast(blocks, pair):
    edit, reference = pair
    deltas, events = [], []
    positions, orders = defaultdict(list), defaultdict(list)
    for block in blocks:
        sides = defaultdict(list)
        for position, (arm, center, average) in enumerate(block):
            sides[arm].append((position, center, average))
            positions[arm, position].append(center)
        for target, index in [(deltas, 1), (events, 2)]:
            totals = [sum(term[index] for term in sides[arm]) for arm in pair]
            target.append(ratio(*totals))
        orders[sides[edit][0][0] < sides[reference][0][0]].append(deltas[-1])
    matched = [ratio(*(median(positions[arm, position]) for arm in pair)) for position in range(8)]
    locks = [median(deltas[start:start + 8]) for start in range(0, len(deltas), 8)]
    bounds = [sorted(deltas)[rank - 1] for rank in ranks(len(deltas))]
    detail = [*bounds, fmean(deltas), stdev(deltas), sum(value > 0 for value in deltas), median(events),
              median(matched), median(orders[True]), median(orders[False]), *locks]
    return [median(deltas), median(abs(value) for value in deltas), *detail]


def reconcile(report, name, bad, blocks, stats):
    details = report[name]
    primary = details[0].split()
    null, test = stats['NA'], stats['RA']
    floor = null[5]
    lower, upper = test[2:4]
    decision = 'loss' if lower > 0 else 'gain' if upper < 0 else 'unresolved'
    if max(abs(lower), abs(upper)) <= floor:
        decision = 'tie' if decision == 'unresolved' else 'inside/' + decision
    if floor > 1 or abs(null[0]) > floor:
        decision = 'noisy'
    latency = median(center for block in blocks for arm, center, _ in block if arm == 'A')
    require(primary[:3] == [name, str(len(blocks)), f'{latency:.2f}'] and primary[-2:] == [decision, str(bad)], 'row')
    tests = [*null[:2], floor, stats['CA'][0], stats['RC'][0], test[0], lower, upper]
    values = primary[3:-3] + primary[-3].strip('[]').split(',')
    require(all(abs(float(value) - check) < .000501 for value, check in zip(values, tests, strict=True)), 'primary')
    for line, pair in zip(details[1:], ('NA', 'CA', 'RC', 'RA'), strict=True):
        fields = line.split()
        require(fields[0] == pair and all(abs(float(value) - check) < .000501
                for value, check in zip(fields[2:], stats[pair][2:], strict=True)), 'detail')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--rev', default='dd2e39bda05')
    parser.add_argument('--square', action='store_true')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    items, cells = panel(args.root, args.rev, args.square)
    if args.report:
        lines = args.report.read_text().splitlines()
        build = SQUARE_BUILD if args.square else BUILD
        if args.square:
            require(lines[1].startswith('Square panel: C=F'), 'wrong panel')
            lines.pop(1)
        require(lines[0] == DEVICE + ' build ' + build and len(lines) == 2 + 5 * len(cells), 'detail header')
        report = {name: lines[offset:offset + 5] for name, offset in zip(cells, range(2, len(lines), 5), strict=True)}
    total = 0
    print('ranks:', ranks(24), ranks(40))
    print('cell bad_elts N/A_sd C/A R/C R/A R/N [R/N] paired-lock R/A range')
    for name, cell in cells.items():
        bad, blocks = replay(args.root, name, items[CASES[name][0]], cell, args.square)
        total += len(blocks)
        stats = {pair: contrast(blocks, pair) for pair in ('NA', 'CA', 'RC', 'RA', 'RN')}
        if args.report:
            reconcile(report, name, bad, blocks, stats)
        locks = stats['RA'][11:]
        values = [stats['NA'][5], *(stats[pair][0] for pair in ('CA', 'RC', 'RA', 'RN')),
                  *stats['RN'][2:4], min(locks), max(locks)]
        print(name, bad, *(f'{number:+.3f}' for number in values))
    require(total == (216 if args.square else 256), 'block total')
    print(total, 'blocks', total * 8, 'slots', total * 56, 'event batches')


if __name__ == '__main__':
    main()
