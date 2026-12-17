"""Usage: imported by splitx.audit to reconstruct every gate and timed launch."""

import hashlib
import re
import struct

from graph_origami.evidence import require, sha
from splitx.protocol import allocation, command, uid_number


def exact_digest(rows, cols, depth):
    count = 1 << (depth.bit_length() - 1)
    columns = []
    for col in range(1, 6):
        pattern = b''
        for row in range(1, 8):
            raw = struct.pack('<f', row * col * count / 512)
            require(raw[:2] == b'\x00\x00', 'not exactly representable')
            pattern += raw[2:]
        columns.append((pattern * ((rows + 6) // 7))[:2 * rows])
    digest = hashlib.sha256()
    cycle = b''.join(columns)
    for _ in range(cols // 5):
        digest.update(cycle)
    digest.update(b''.join(columns[:cols % 5]))
    return digest.hexdigest()


def packet(frame, row, arm, post):
    args = command(frame, row)
    rows, cols, depth = map(int, args[2:5])
    local = row['arch'] == 'gfx1201'
    parts = row['parts'] if arm else 1
    require(arm or not post, 'post on unsplit reference')
    if post:
        symbol = sha(args[8].encode())
        groups, threads = (rows * cols + 1023) // 1024, 256
        words = [3, 0, 4, 0, 3, 0] + [0] * (12 if local else 0)
        words += [0x3f800000, 0] + [0] * (3 if local else 0)
        words += [rows, 0, rows, rows * cols, rows, 0] + [0] * int(local)
        words += [rows, cols, 1, parts] + [0] * 6
    else:
        symbol, threads, groups = row['symbol'], int(args[11]), row['tiles'] * parts
        dest, stride = (4, rows * cols) if arm else (3, 0)
        words = [1, parts, int(args[13]), groups, rows, cols, 1, depth, 1, 0, 2, 0, depth, 0, depth, 0,
                 0x3f800000, 0, dest, 0, dest, 0, rows, stride, rows, stride]
        words.extend([0] * (int(args[12]) // 4 - len(words)))
    checksum = sha(struct.pack('<' + 'I' * len(words), *words))
    return (f'KERNEL {arm} {post} {symbol} {4 * len(words)} {groups} {threads}',
            f'PACK {arm} {post} {checksum} ' + ' '.join(map(str, words)), checksum)


def verify(frame, row, end, gate=None):
    lines = iter(end['stdout'])

    def take(text):
        require(next(lines, '') == text, row['id'] + ': expected ' + text[:75])

    def match(pattern):
        found = re.fullmatch(pattern, next(lines, ''), flags=re.ASCII)
        require(found, row['id'] + ': bad ' + pattern[:40])
        return found.groups()

    def finish():
        require(next(lines, None) is None, 'extra transcript lines')

    def dispatch(arm):
        for post in range(arm + 1):
            kernel, payload, digest = packet(frame, row, arm, post)
            take(kernel)
            take(payload)
            packets.append(digest)

    arch = row['arch']
    workers = 304 if arch == 'gfx942' else 32
    runtime, driver, clock = map(int, match(rf'DEVICE {arch} {workers} ([1-9]\d*) ([1-9]\d*) ([1-9]\d*)'))
    device = dict(arch=arch, workers=workers, runtime=runtime, driver=driver, clock_khz=clock)
    cell = row['cell']
    rows, cols, depth = cell['M'], cell['N'], cell['K']
    for arm in range(2):
        signature = f"{arm} {row['index']} {uid_number(row['uid'])} {row['symbol']}"
        take('PICK ' + signature)
        if arm and end['stdout'][-1] == 'REJECT hipBLASLt':
            take('STATUS 3')
            take('REJECT hipBLASLt')
            finish()
            require(gate is None and end['state'] == 'rejected' and end['rc'] == 1, 'unexpected support failure')
            return dict(reason='support-status-3')
        take('BIND ' + signature)
        take(f'SPACE {arm} {arm * allocation(row)}')
    if end['stdout'][-1] == 'REJECT workspace':
        take('REJECT workspace')
        finish()
        require(gate is None and end['state'] == 'rejected' and end['rc'] == 1
                and row['workspace'] < allocation(row), 'unexpected workspace failure')
        return dict(reason='pre-dispatch-workspace')
    packets = []
    require(end['rc'] == 0 and allocation(row) <= frame['limit'], 'unsuccessful acquisition')
    if gate is None:
        reference = exact_digest(rows, cols, depth)
        for pattern, extent in [('exact', 1), ('rows', rows), ('cols', cols)]:
            for arm in range(2):
                if pattern == 'exact':
                    dispatch(arm)
                pair = []
                for trial in range(2):
                    nonzero, checksum = match(rf'GATE {pattern} {arm} {trial} ([1-9]\d*) 0 ([0-9a-f]{{64}})')
                    require(0 < int(nonzero) <= rows * cols and int(nonzero) % extent == 0, 'invalid axis count')
                    if pattern == 'exact':
                        require(int(nonzero) == rows * cols and checksum == reference, 'wrong exact product')
                    pair.append((nonzero, checksum))
                require(pair[0] == pair[1], 'bitwise trial mismatch')
        take('END 6 0 6 6')
        finish()
        if end['state'] == 'rejected':
            require(row['id'] == 'gfx1201-144220c58593', 'unapproved gate stderr')
            return dict(reason='initial-warning-quarantine')
        require(end['state'] in ('complete', 'warning'), 'gate did not complete')
        return dict(uid=row['uid'], index=row['index'], symbol=row['symbol'], workspace=allocation(row),
                    packets=packets, exact_sha256=reference, device=device)

    require(end['state'] in ('complete', 'warning'), 'invalid timing')
    dispatch(0)
    dispatch(1)
    require(gate['device'] == device and gate['packets'] == packets and gate['workspace'] == allocation(row)
            and all(gate[key] == row[key] for key in ('uid', 'index', 'symbol')), 'different timed launch')
    counts, blocks, host = [1, 1], [], []
    for block in range(frame['blocks']):
        values = [[], []]
        for slot in range(4):
            arm = int(slot in (1, 2)) ^ (block % 2)
            counts[arm] += frame['warm'] + frame['hot']
            expected = f"SLOT {block} {slot} {arm} {frame['hot']} {counts[arm]} {counts[arm] * arm}"
            event_us, host_us = map(float, match(expected + r' ((?:0|[1-9]\d*)\.\d{9}) ((?:0|[1-9]\d*)\.\d{9})'))
            require(0 < event_us < 1.e6 and 0 < host_us < 1.e6, 'nonpositive or unbounded slot')
            values[arm].append(event_us)
            host.append(host_us / event_us)
        blocks.append(values)
    take(f'END {counts[0]} 0 {counts[1]} {counts[1]}')
    finish()
    return dict(blocks=blocks, host_over_event=host)
