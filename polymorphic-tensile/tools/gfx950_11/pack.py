#!/usr/bin/env python3
"""Usage: python3 -B pack.py RELEASEDIR reserved.json >inputs.txt (masked compute job)."""

import hashlib
import json
from math import prod
from pathlib import Path
import sys
import zlib

import msgpack


def read(path):
    return msgpack.unpackb(zlib.decompress(path.read_bytes()), strict_map_key=False)


def numeric(uid):
    alphabet = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
    if not uid.startswith('0u'):
        raise ValueError('noncanonical UID')
    value = 0
    for digit in uid[2:]:
        value = 62 * value + alphabet.index(digit)
    return value


def lines(folder, reserved):
    prefix, = read(folder / 'TensileLiteLibrary_lazy_gfx950_Mapping.dat.zlib').values()
    inverse = read(folder / 'TensileLiteLibrary_lazy_gfx950_UidMapping.dat.zlib')
    release = read(folder / (prefix + '.dat.zlib'))
    records = {item['libraryLogicIndex']: item for item in release['solutions']}
    matching, = release['library']['rows']
    if (len(records) != len(release['solutions'])
            or records.keys() != {entry['logic_index'] for entry in reserved['identities']}
            or matching['predicate']['type'] != 'GridBasedMatching'):
        raise ValueError('filtered library drift')
    for source in reserved['identities']:
        index = source['logic_index']
        record = records[index]
        uid = numeric(source['uid'])
        if uid != record['solutionUid'] or inverse[uid] != record['index']:
            raise ValueError('UID/index mismatch')
        if not source['control']:
            continue
        _, rows, cols, depth, batch = source['problem'].split('|')
        size = record['sizeMapping']
        symbol = hashlib.sha256(record['kernelName'].encode()).hexdigest()
        if size['globalAccumulation'] == 4:
            if (size['globalSplitU'] != 0 or record['internalArgsSupport']['gsu']
                    or size['tileProcessingStrategy'] != 'StreamK' or size['workAssignment'] != 'Hybrid'
                    or size['macroTile'][:2] != [64, 64] or batch != '1' or rows != cols or rows != '128'
                    or (index, int(depth)) not in ((37, 128), (49, 8192))):
                raise ValueError('not a reserved GA4 incumbent')
            for arm in ('ample', 'zero', 'queue'):
                yield [index, prefix, depth, record['index'], uid, symbol, arm]
            continue
        if (batch != '1' or size['globalSplitU'] != 1 or size['globalAccumulation'] != 2
                or size['workAssignment'] != 'StaticGrid' or size['tileProcessingStrategy'] != 'None'
                or not record['internalArgsSupport']['gsu']):
            raise ValueError('not the reserved GA2 edit')
        height, width, _ = size['macroTile']
        tiles = -(-int(rows) // height) * -(-int(cols) // width)
        for arm, force in [('S', 0), ('T', 2)]:
            yield [f'p5-{index}', 'GradB', prefix, rows, cols, depth, batch, 'NT', 'bf16', 'bf16',
                   record['index'], uid, symbol, tiles, prod(size['workGroup']), arm, 1, force, 0]


if __name__ == '__main__':
    for line in lines(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_bytes())):
        print(*line)
