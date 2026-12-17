#!/usr/bin/env python3
"""Usage: kstart.frame.parse_frame(raw, launch, stage, prior); no GPU dependencies."""

import hashlib
import re
import struct

from guard import check, sha


BLOCKS = 12
PATTERNS = ('exact', 'rows', 'cols', 'general')


def packets_for(launch, probe):
    rows, cols, depth, trans, _, _, _, groups, word, _, _, mapping = launch
    check(trans == 'T' and word >> 29 in (0, 1) and word & 4095 == 1 and (word >> 16) & 255 >= 2,
          'not an active TN packet')
    starts = [word, word & 65535]
    for axis in ([0, 1] if probe else [word >> 29]):
        spread = (word & ((1 << 29) - 1)) | (axis << 29)
        starts.extend((spread, (spread & ~(255 << 16)) | 1 << 16))
    return [struct.pack('<34I', 1, control, mapping, groups, rows, cols, 1, depth,
                        0, 0, 0, 0, depth, rows * depth, depth, cols * depth, 0x3a800000, 0,
                        0, 0, 0, 0, rows, rows * cols, rows, rows * cols, *([0] * 8)).hex() for control in starts]


def exact(rows, cols, depth):
    element = struct.pack('<f', depth / 1024)
    check(element[:2] == bytes(2), 'not exact BF16')
    digest = hashlib.sha256()
    chunks, tail = divmod(rows * cols, 65536)
    block = element[2:] * 65536
    for unused in range(chunks):
        digest.update(block)
    digest.update(block[:tail * 2])
    return digest.hexdigest()


def schedule(axes):
    for block in range(BLOCKS):
        for slot in range(8 * axes):
            turn = (block + slot // 8) % axes
            role = (block + min(slot % 8, 7 - slot % 8)) % 4
            arm = (2 + 2 * turn, 1, 3 + 2 * turn, 1)[role]
            yield block, slot, turn, role, arm


def parse_frame(raw, launch, stage, prior='-'):
    rows, cols, depth, _, index, uid, symbol, groups, word, calls, threads, _ = launch
    check(stage in ('probe', 'gate', 'measure') and (stage == 'measure') == (prior != '-')
          and raw.endswith('\n') and '\r' not in raw, 'wrong stage or malformed output')
    probe = stage == 'probe'
    axes = [0, 1] if probe else [word >> 29]
    lines = iter(raw[:-1].split('\n'))

    def take(pattern):
        match = re.fullmatch(pattern, next(lines, ''), re.ASCII)
        check(match, 'missing or malformed frame record: ' + pattern[:35])
        return match.groups()

    version = take(r'DEVICE gfx942 304 (7\d{7}) (7\d{7}) ([1-9]\d*)')
    take(f'PICK {index} {uid} {symbol}')
    packets = packets_for(launch, probe)
    expected = exact(rows, cols, depth)
    outputs = {}
    for pattern in PATTERNS:
        for arm, packet in enumerate(packets):
            if pattern == 'exact':
                take(f'BIND {arm} 136 {groups * threads} 1 1 {threads} 1 1 0 0 {packet}')
            diff, nonzero, digest = take(rf'GATE {pattern} {arm} (0|[1-9]\d*) ([1-9]\d*) ([0-9a-f]{{64}})')
            diff, nonzero = int(diff), int(nonzero)
            extent = {'rows': rows, 'cols': cols}.get(pattern, 1)
            check(diff <= rows * cols - rows * cols // extent and nonzero <= rows * cols
                  and (diff or nonzero % extent == 0) and (not arm % 2 or not diff), 'invalid axis or USO result')
            if pattern == 'exact':
                check(nonzero == rows * cols and digest == expected, 'wrong BF16 output')
            output = dict(differences=diff, nonzero=nonzero, digest=digest)
            if arm >= 2 and (arm % 2 or packet == packets[0]):
                check(output == outputs[f'{pattern}:{arm % 2}'], 'control drift')
            outputs[f'{pattern}:{arm}'] = output
    identity = sha(raw.partition('IDENTITY ')[0].encode('ascii'))
    take('IDENTITY ' + identity)
    check(prior in ('-', identity), 'timed gate mismatch')
    blocks, host = {}, []
    if stage != 'gate':
        blocks = {'MN'[axis]: [[[] for role in range(4)] for block in range(BLOCKS)] for axis in axes}
        for block, slot, turn, role, arm in schedule(len(axes)):
            durations = take(f'SLOT {block} {slot} {turn} {role} {arm} {calls}' + r' ((?:0|[1-9]\d*)\.\d{9})' * 2)
            event, enqueue = map(float, durations)
            check(0 < event < 1e6 and 0 < enqueue < 1e6, 'invalid time')
            blocks['MN'[axes[turn]]][block][role].append(event)
            host.append(enqueue / event)
    take('END')
    check(next(lines, None) is None, 'extra records')
    return dict(version=list(version), packets=packets, identity=identity, outputs=outputs, blocks=blocks, host=host)
