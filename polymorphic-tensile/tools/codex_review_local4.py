#!/usr/bin/env python3
"""Usage: codex_review_local4.py MECH_REV [--published] [--diagnose] — CPU-only paired trace controls."""

import argparse
from hashlib import sha256
import re

from codex_review_mag_guard import reader
from codex_review_pub4 import published
from codex_review_queue import require
from codex_review_service import exact_digest


SOURCE = '4a9af446f4248253e0c12be0d5bbbcd1913abe3887b917ddb257256bd1d6fc02'
SYMBOL = 'd382d4ae0ed98c354156735b62b3af48ec33cd68c65efc0469a0ae9ac30270d2'
UID = '366143595504560442'
HELPER = 'Cijk_SH_BiasS_HAS_ScaleAB_ScaleCD_ScaleAlphaVec_PostGSU2_VW4'
FILES = ('tools/codex_graph2_device/incumbent.cpp', 'tools/codex_mech_incumbent.patch')
TRIALS = ('graph/codex-mech/gate.txt', 'graph/codex-mech/measure.txt')
ROWS, COLS, DEPTH = 1536, 128, 14592
ELEMENTS = ROWS * COLS


def synthetic(local):
    """Parser fixture only. Neither its times nor its pseudo-binary enter any performance score."""
    header = ['SOURCE ' + SOURCE, 'BINARY ' + sha256(b'not a measurement').hexdigest()]
    header.extend(f'OBJECT {file} {digest}' for file, digest in (local.LIBRARIES | local.OBJECTS).items())
    header.extend(['IDLE dxg 0', 'DEVICE gfx1201 32 70226015 70226015 2520000',
                   f'BIND R 0 1536 128 14592 10424 {UID} {SYMBOL} 1 1 16 0 direct',
                   f'BIND R 1 1536 128 14592 10424 {UID} {SYMBOL} 2 2 32 {8 * ELEMENTS} {HELPER}'])
    for axis, digest in [('exact', exact_digest(ROWS, DEPTH)), ('rows', sha256(b'\x00\x3c' * ELEMENTS).hexdigest()),
                         ('cols', sha256(b'\x00\xbc' * ELEMENTS).hexdigest())]:
        for arm in (0, 1):
            for trial in (0, 1):
                header.append(f'GATE R {arm} {axis} {trial} {ELEMENTS} 0 {digest}')
    gate = header + ['END R 6 0 6 6', 'IDLE dxg 0']
    timed = list(header)
    calls = [6, 6]
    for block in range(7):
        order = (0, 1, 1, 0) if block % 2 == 0 else (1, 0, 0, 1)
        for position, arm in enumerate(order):
            calls[arm] += 52
            timed.append(f'SLOT R {block} {position} {arm} 48 {calls[arm]} {arm * calls[arm]} 31.250000000')
    timed.extend(['END R 734 0 734 734', 'IDLE dxg 0'])
    return tuple(('\n'.join(lines) + '\n').encode() for lines in (gate, timed))


def change(raw, prefix, column, replacement):
    lines = raw.decode('ascii').splitlines()
    found = 0
    for index, line in enumerate(lines):
        if line.startswith(prefix + ' '):
            fields = line.split(' ')
            if replacement is None:
                del fields[column]
            else:
                fields[column] = replacement
            lines[index] = ' '.join(fields)
            found += 1
    require(found, 'unexercised control: ' + prefix)
    return ('\n'.join(lines) + '\n').encode()


def faults(gate, timed):
    exact = exact_digest(ROWS, DEPTH)
    zero = sha256(bytes(2 * ELEMENTS)).hexdigest()
    for label, prefix, column, replacement in (
        ('no-uid', 'BIND R 0', 7, None), ('uid', 'BIND R 1', 7, '1'),
        ('no-index', 'BIND R 1', 6, None), ('index', 'BIND R 0', 6, '729'),
        ('symbol', 'BIND R 1', 8, 'a' * 64), ('word', 'BIND R 0', 10, '2'),
        ('shape', 'BIND R 1', 3, '1537'), ('grid', 'BIND R 0', 11, '15'),
        ('workspace', 'BIND R 1', 12, '0'), ('helper', 'BIND R 1', 13, 'direct'),
        ('bad-validation', 'GATE R 0 cols', 6, '1'), ('missing-check', 'GATE R 1 exact', 6, None),
        ('count', 'GATE R 0 rows', 5, '1'), ('unwritten', 'GATE R 0 cols', 5, '0'),
        ('changing-digest', 'GATE R 1 cols 0', 7, 'b' * 64), ('reference', 'GATE R 0 exact', 7, zero),
        ('rows-exact-digest', 'GATE R 0 rows', 7, exact), ('cols-zero-digest', 'GATE R 1 cols', 7, zero),
        ('source', 'SOURCE', 1, 'c' * 64), ('binary-format', 'BINARY', 1, 'NOT_A_DIGEST'),
        ('device', 'DEVICE', 1, 'gfx942'), ('busy', 'IDLE', 2, '1')):
        yield label, change(gate, prefix, column, replacement), change(timed, prefix, column, replacement)
    for label, column, replacement in [('arm', 4, '1'), ('launches', 5, '47'), ('main', 6, '57'),
                                       ('post', 7, '1'), ('nan', 8, 'nan'), ('negative', 8, '-1.000000000'),
                                       ('event-units', 8, '0.123456789')]:
        yield label, gate, change(timed, 'SLOT R 0 0', column, replacement)
    slot, = re.findall(rb'^SLOT R 6 3 .*\n', timed, re.M)
    yield 'partial', gate, timed.replace(slot, b'')
    yield 'duplicate', gate, timed.replace(slot, slot + slot)
    yield 'extra', gate, timed + b'\n'
    yield 'build-between', gate, change(timed, 'BINARY', 1, 'd' * 64)


def audit(target, real, diagnose):
    with reader(target, ('codex_mech', 'codex_mech_local'), FILES) as (local, root):
        require(sha256(local.specialize()).hexdigest() == SOURCE, 'unexpected probe source')
        if real:
            gate, timed = [target.text(path).encode('ascii') for path in TRIALS]
        else:
            gate, timed = synthetic(local)
        require(len(local.read(timed, gate)) == 7, 'positive control')
        admitted = []
        total = 0
        for label, damaged_gate, damaged_timing in faults(gate, timed):
            require((damaged_gate, damaged_timing) != (gate, timed), label)
            total += 1
            try:
                local.read(damaged_timing, damaged_gate)
            except ValueError:
                continue
            admitted.append(label)
        print(target.rev[:11], 'committed' if real else 'synthetic', 'accepted', len(admitted), 'of', total, admitted)
        require(diagnose or not admitted, 'malformed evidence accepted')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision', help='trusted peer revision; calls only CPU parsing functions')
    parser.add_argument('--published', action='store_true', help='use committed gate and timings instead of a fixture')
    parser.add_argument('--diagnose', action='store_true', help='print historical failures rather than requiring closure')
    args = parser.parse_args()
    audit(published('codex-mech', args.revision), args.published, args.diagnose)
