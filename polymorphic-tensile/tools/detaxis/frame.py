"""Usage: detaxis.frame.decode(stdout, stage, row, prior); no GPU dependencies."""

import hashlib
import re
import struct

from detaxis.packet import NAMES
from guard import check, encode, sha
from kstart.frame import PATTERNS, exact


ORDER = ((0, 1, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0), (0, 2, 1), (1, 0, 2))


def product(rows, cols, depth, dtype):
    if dtype == 'bf16':
        return exact(rows, cols, depth)
    half = struct.pack('<e', depth / 1024)
    check(dtype == 'f16' and struct.unpack('<e', half)[0] == depth / 1024, 'not exact FP16')
    digest = hashlib.sha256()
    chunks, tail = divmod(rows * cols, 65536)
    for unused in range(chunks):
        digest.update(half * 65536)
    digest.update(half * tail)
    return digest.hexdigest()


def match_gate(current, prior):
    check(len(current['slots']) == 72 and encode(dict(current, slots=[])) == encode(prior),
          'timing does not reproduce full gate metadata')


def decode(raw, stage, row, prior='-'):
    timing = stage == 'time'
    check(stage in ('axis', 'column', 'time') and timing == (prior != '-') and raw.endswith('\n')
          and '\r' not in raw, 'unknown or malformed stage')
    rows, cols, depth, _, dtype, index, uid, symbol, grid, threads, calls, _, *images = row['launch']
    arms = NAMES['column' if timing else stage][:len(images)]
    check(len(images) == len(arms) == len(row['predictions']) and set(arms) == row['predictions'].keys()
          and (stage == 'axis' or len(arms) == 3), 'wrong arm set')
    lines = iter(raw[:-1].split('\n'))

    def take(pattern):
        match = re.fullmatch(pattern, next(lines, ''), re.ASCII)
        check(match, 'missing or malformed frame record: ' + pattern[:35])
        return match.groups()

    take('SINGLE 1 BUS_MATCH 1')
    version = take(r'DEVICE gfx942 304 (7\d{7}) (7\d{7}) ([1-9]\d*)')
    take(f'PICK {index} {uid} {symbol}')
    signature = ''
    expected = product(rows, cols, depth, dtype)
    outputs = {name: {} for name in arms}
    nonzeros, differences = {}, {}
    for pattern in PATTERNS:
        for arm, name in enumerate(arms):
            image = images[arm]
            if pattern == 'exact':
                take(f'BIND {arm} {grid} {threads} {image}')
                signature += image
            count, nonzero, digest = take(rf'GATE {pattern} {arm} (0|[1-9]\d*) ([1-9]\d*) ([0-9a-f]{{64}})')
            count, nonzero = int(count), int(nonzero)
            signature += digest
            extent = {'rows': rows, 'cols': cols}.get(pattern, 1)
            check(count <= rows * cols - rows * cols // extent and nonzero <= rows * cols
                  and (count or nonzero % extent == 0), 'impossible duplicate counts')
            check(nonzeros.setdefault(digest, nonzero) == nonzero
                  and differences.setdefault((pattern, digest), count) == count,
                  'conflicting counts for identical output')
            if pattern == 'exact':
                check(nonzero == rows * cols and digest == expected, 'wrong product')
            item = dict(differences=count, nonzero=nonzero, digest=digest)
            if arm and image == images[0]:
                check(item == outputs['off'][pattern], 'identical packet produced different results')
            if timing:
                check(not count or pattern not in row['predictions'][name]['preserved'], 'timing gate lost')
            outputs[name][pattern] = item
    identity = sha(signature.encode('ascii'))
    take('IDENTITY ' + identity)
    check(prior in ('-', identity), 'gate drift')
    slots = []
    if timing:
        for block in range(12):
            order = ORDER[block % len(ORDER)]
            for slot, arm in enumerate(order + order[::-1]):
                values = take(f'SLOT {block} {slot} {arm} {calls}' + r' ((?:0|[1-9]\d*)\.\d{9})' * 2)
                elapsed, enqueue = map(float, values)
                check(0 < elapsed < 1e6 and 0 < enqueue < 1e6, 'invalid timing')
                slots.append(dict(block=block, slot=slot, arm=arms[arm], elapsed=elapsed, enqueue=enqueue))
    take('END')
    check(next(lines, None) is None, 'trailing output')
    return dict(version=list(version), identity=identity, outputs=outputs, slots=slots)
