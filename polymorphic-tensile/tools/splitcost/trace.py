"""Usage: imported by splitcost.collect and splitcost.audit to replay all launcher records."""

import hashlib
import re
import struct

from graph_origami.evidence import encode, require, sha
from splitx.protocol import allocation, command, uid_number
from splitx.trace import exact_digest, packet as tn_packet


ORDER = ((0, 1, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0), (1, 0, 2), (0, 2, 1))
TIME = r' ((?:0|[1-9]\d*)\.\d{9}) ((?:0|[1-9]\d*)\.\d{9})'


def arguments(frame, row, captures=None):
    anchor = row['anchor']
    cell = row['cell']
    kernel = frame['panels'][row['arch']]['kernels'][row['uid']]
    require(row['layout'] == kernel['layout'] == cell['transA'] + cell['transB'] and anchor[2] == 1
            and kernel['abi']['text_sha256'] == row['body'] and allocation(row) == row['padded'] <= frame['limit']
            and row['workspace'] == 4 * cell['M'] * cell['N'] * row['parts'] <= row['padded'], 'wrong run key')
    return command(frame, row, captures) + [row['role'], row['layout'], *map(str, (anchor[0], anchor[1], anchor[3]))]


def packet(frame, row, arm, post):
    kernel, packed, digest = tn_packet(frame, row, arm, post)
    if row['layout'] == 'TN' or post:
        return kernel, packed, digest
    require(row['layout'] == 'NN', 'unexpected layout')
    words = list(map(int, packed.split()[4:]))
    words[12] = row['cell']['M']
    digest = sha(struct.pack('<' + 'I' * len(words), *words))
    return kernel, f'PACK {arm} {post} {digest} ' + ' '.join(map(str, words)), digest


def hashes(frame, row):
    return [packet(frame, row, arm, post)[2] for arm, post in ((0, 0), (1, 0), (1, 1))]


def partial_digest(rows, cols, depth, parts):
    require(depth % parts == 0 and depth & (depth - 1) == 0, 'partial reference')
    columns = []
    for col in range(1, 6):
        pattern = struct.pack('<7f', *(row * col * (depth // parts) / 512 for row in range(1, 8)))
        columns.append((pattern * ((rows + 6) // 7))[:4 * rows])
    group = b''.join(columns)
    digest = hashlib.sha256()
    for _ in range(parts):
        for _ in range(cols // 5):
            digest.update(group)
        digest.update(b''.join(columns[:cols % 5]))
    return digest.hexdigest()


class Transcript:
    def __init__(self, lines):
        self.lines = iter(lines)

    def take(self, expected):
        actual = next(self.lines, '')
        require(actual == expected, f'expected {expected[:84]}, got {actual[:84]}')

    def match(self, pattern):
        result = re.fullmatch(pattern, next(self.lines, ''), flags=re.ASCII)
        require(result, 'missing or malformed ' + pattern[:48])
        return result.groups()

    def timing(self, prefix):
        event, host = map(float, self.match(prefix + TIME))
        require(0 < event < 1.e6 and 0 < host < 1.e6, 'invalid duration')
        return event, host

    def finish(self):
        require(next(self.lines, None) is None, 'extra record')


def timed(stream, probe):
    blocks, host_slots = [], []
    direct, main, post, omitted = 1, 1, 1, 0
    for block in range(6 if probe else 8):
        values = [[], [], []] if probe else [[], []]
        order = ORDER[block] if probe else (block % 2, 1 - block % 2)
        for slot, role in enumerate(order + order[::-1]):
            direct += 52 * int(role == 0)
            main += 52 * int(role > 0)
            post += 52 * int(role == (2 if probe else 1))
            omitted += 52 * int(probe and role == 1)
            counts = f'{direct} {main} {post} {omitted}' if probe else f'{(direct, main)[role]} {role * post}'
            event, host = stream.timing(f"{'COMP' if probe else 'SLOT'} {block} {slot} {role} 48 {counts}")
            values[role].append(event)
            host_slots.append(host)
        blocks.append(values)
    stream.take(f'END {direct} 0 {main} {post} {omitted}')
    stream.finish()
    return dict(blocks=blocks, host_slots=host_slots)


def verify(frame, row, end, gate=None):
    probe = row['role'] == 'probe'
    arch = row['arch']
    require(end['state'] in ('complete', 'warning', 'rejected'), 'no transcript')
    stream = Transcript(end['stdout'])
    workers = 304 if arch == 'gfx942' else 32
    runtime, driver, clock = map(int, stream.match(rf'DEVICE {arch} {workers} ([1-9]\d*) ([1-9]\d*) ([1-9]\d*)'))
    device = dict(arch=arch, workers=workers, runtime=runtime, driver=driver, clock_khz=clock)
    cell, anchor = row['cell'], row['anchor']
    rows, cols, depth = cell['M'], cell['N'], cell['K']
    args = arguments(frame, row, gate['packets'] if gate else None)
    for arm in (0, 1):
        stream.take(f"SOURCE {arm} {row['layout']} {anchor[0]} {anchor[1]} {anchor[3]} {rows} {cols} {depth}")
        identity = f"{arm} {row['index']} {uid_number(row['uid'])} {row['symbol']}"
        stream.take('PICK ' + identity)
        if gate is None and end['state'] == 'rejected' and end['stdout'][-1] == 'REJECT hipBLASLt':
            if end['stdout'].index('PICK ' + identity) == len(end['stdout']) - 3:
                stream.take('STATUS 3')
                stream.take('REJECT hipBLASLt')
                stream.finish()
                require(end['rc'] == 1, 'inconsistent rejection')
                return dict(refused='status-3', arm=arm)
        stream.take('BIND ' + identity)
        stream.take(f"SPACE {arm} {arm * row['padded']}")
    require(end['rc'] == 0 and end['state'] in ('complete', 'warning'), 'acquisition failed')
    observed = []

    def dispatch(arm):
        for post in range(1 + arm):
            kernel, payload, digest = packet(frame, row, arm, post)
            stream.take(kernel)
            stream.take(payload)
            observed.append(digest)

    base = {key: row[key] for key in ('id', 'uid', 'index', 'symbol', 'body', 'problem', 'source', 'lane', 'padded')}
    base.update(device=device, packets=hashes(frame, row))
    if gate is not None:
        require(encode(base) == encode({key: gate[key] for key in base}) and args[14:17] == gate['packets'],
                'different timed endpoint')
        dispatch(0)
        dispatch(1)
        return timed(stream, probe)
    expected = exact_digest(rows, cols, depth)
    for pattern, extent in [('exact', 1), ('rows', rows), ('cols', cols)]:
        for arm in (0, 1):
            if pattern == 'exact':
                dispatch(arm)
            trials = []
            for trial in (0, 1):
                nonzero, digest = stream.match(rf'GATE {pattern} {arm} {trial} ([1-9]\d*) 0 ([0-9a-f]{{64}})')
                require(0 < int(nonzero) <= rows * cols and int(nonzero) % extent == 0, 'invalid duplicate axis')
                if pattern == 'exact':
                    require(int(nonzero) == rows * cols and digest == expected, 'wrong product')
                trials.append((nonzero, digest))
            require(trials[0] == trials[1], 'poison dependence')
        if probe and pattern == 'exact':
            digest = partial_digest(rows, cols, depth, row['parts'])
            for omit in (0, 1):
                stream.take(f"PARTIAL {omit} {rows * cols * row['parts']} {digest}")
            base['partial_sha256'] = digest
    require(observed == base['packets'], 'wrong packet digest')
    stream.take('END 6 0 8 7 1' if probe else 'END 6 0 6 6 0')
    stream.finish()
    return base | dict(exact_sha256=expected)
