"""Usage: imported by underfill.collect and underfill.audit. Verify whole batches, never prefixes."""

import hashlib
import math
import struct

from graph_origami.evidence import encode, require, sha
from splitcost.trace import Transcript
from splitx.protocol import allocation, command, uid_number
from splitx.trace import exact_digest, packet as original_packet
from underfill.design import identity


def packet(frame, row, edit, post):
    require((edit, post) in dispatches(row), 'not a registered arm')
    kernel, raw, checksum = original_packet(frame, row, edit, post)
    if post:
        return kernel, raw, checksum
    words = list(map(int, raw.split()[4:]))
    if row['layout'] == 'NN':
        words[12] = row['cell']['M']
    else:
        require(row['layout'] == 'TT', 'unregistered transpose')
        words[14] = row['cell']['N']
    checksum = sha(struct.pack(f'<{len(words)}I', *words))
    return kernel, f'PACK {edit} {post} {checksum} ' + ' '.join(map(str, words)), checksum


def dispatches(row):
    return [(0, 0)] if row['role'] == 'probe' else [(0, 0), (1, 0), (1, 1)]


def hashes(frame, row):
    return [packet(frame, row, *key)[2] for key in dispatches(row)]


def product(row):
    height, width, depth = (row['cell'][key] for key in ('M', 'N', 'K'))
    if row['arch'] == 'gfx1201':
        return exact_digest(height, width, depth)
    count = 1 << (depth.bit_length() - 1)
    columns = []
    for col in range(1, 6):
        stripe = struct.pack('<7e', *(index * col * count / 512 for index in range(1, 8)))
        columns.append((stripe * ((height + 6) // 7))[:2 * height])
    digest = hashlib.sha256()
    cycle = b''.join(columns)
    for _ in range(width // 5):
        digest.update(cycle)
    digest.update(b''.join(columns[:width % 5]))
    return digest.hexdigest()


def validate_gate(frame, row, gate):
    device = gate['device']
    require(set(device) == {'arch', 'workers', 'runtime', 'driver', 'clock_khz'} and device['arch'] == row['arch']
            and device['workers'] == (304 if row['arch'] == 'gfx942' else 32)
            and all(type(device[key]) is int and device[key] > 0 for key in device if key != 'arch'), 'wrong device')
    expected = identity(row) | dict(packets=hashes(frame, row), exact_sha256=product(row), device=device)
    require(encode(gate) == encode(expected), 'wrong capture')


def arguments(frame, row, gate=None):
    kernel = frame['panels'][row['arch']]['kernels'][row['uid']]
    anchor, cell = row['anchor'], row['cell']
    probe = row['role'] == 'probe'
    require(type(row['index']) is int and row['index'] >= 0 and row['body'] == kernel['abi']['text_sha256']
            and row['layout'] == kernel['layout'] == cell['transA'] + cell['transB']
            and row['parts'] in ((1,) if probe else (2, 4)) and anchor[2] == 1
            and row['workspace'] == row['padded'] == (0 if probe else allocation(row)) <= frame['limit']
            and (row['arch'], row['layout'], cell['dtype']) in (('gfx1201', 'TT', 'bf16'), ('gfx942', 'NN', 'f16')),
            'wrong run key')
    args = command(frame, row)
    args[17] = str(row['padded'])
    if gate is not None:
        validate_gate(frame, row, gate)
        args[0] = 'measure'
        args[14:14 + len(gate['packets'])] = gate['packets']
    return args + [row['role'], row['layout'], *map(str, (anchor[0], anchor[1], anchor[3]))]


def roles(rows):
    if len(rows) == 1:
        require(rows[0]['role'] == 'panel', 'a probe must include every level')
        return [(rows[0], 0), (rows[0], 1)]
    require([row['level'] for row in rows] == list(range(7)) and len({row['series'] for row in rows}) == 1,
            'missing or reordered level')
    return [(row, 0) for row in rows]


def verify_gate(stream, frame, arms, record):
    digests = {}
    for pattern in ('exact', 'rows', 'cols'):
        for row, edit in arms:
            cell = row['cell']
            count = cell['M'] * cell['N']
            extent = {'exact': 1, 'rows': cell['M'], 'cols': cell['N']}[pattern]
            if pattern == 'exact':
                launch(stream, frame, row, edit)
            trials = []
            for trial in (0, 1):
                nonzero, digest = stream.match(rf'GATE {pattern} {edit} {trial} ([1-9]\d*) 0 ([0-9a-f]{{64}})')
                require(int(nonzero) <= count and int(nonzero) % extent == 0, 'impossible axis count')
                if pattern == 'exact':
                    require(int(nonzero) == count and digest == record[row['id']]['exact_sha256'], 'product mismatch')
                require(digests.setdefault(digest, (count, nonzero)) == (count, nonzero), 'inconsistent output digest')
                trials.append((nonzero, digest))
            require(trials[0] == trials[1], 'poison dependence')
    for _, edit in arms:
        stream.take(f'END 6 {6 * edit}')
    return record


def launch(stream, frame, row, edit):
    for post in range(1 + edit):
        kernel, raw, _ = packet(frame, row, edit, post)
        stream.take(kernel)
        stream.take(raw)


def busy(stream, frame, row, edit, block, slot, role, state):
    counters = []
    for part in range(1 + edit):
        header = f'BUSY {block} {slot} {role} {part} {state["ordinal"]}'
        numbers = list(map(int, stream.match(header + r' (0|[1-9]\d*)' * 16)))
        dispatch, agent, queue, kernel, begin, end, groups, width, *values = numbers
        expected = packet(frame, row, edit, part)[0].split()
        require([str(groups), str(width)] == expected[-2:] and dispatch > state['dispatch']
                and agent == state.setdefault('agent', agent) and agent > 0 and queue > 0 and kernel > 0
                and state.setdefault((role, part), (queue, kernel)) == (queue, kernel)
                and state['time'] <= begin < end and 0 < max(values) < 10**12, 'bad busy record')
        if part:
            main_queue, main_kernel = state[role, 0]
            require(queue == main_queue and kernel != main_kernel, 'wrong helper counter')
        counters.append(dict(cycles=max(values), ns=end - begin))
        state.update(time=end, dispatch=dispatch, ordinal=state['ordinal'] + 1)
    return counters


def verify_time(stream, frame, arms):
    probe = len(arms) == 7
    primary = arms[0][0]['arch'] == 'gfx942'
    levels = len(arms)
    hot = frame['probe_hot' if probe else 'hot']
    blocks = frame['probe_blocks' if probe else 'blocks']
    state = dict(ordinal=0, time=1, dispatch=-1)
    counts = [1] * levels
    for row, edit in arms:
        launch(stream, frame, row, edit)
    samples, hosts, counters = [], [], []
    for block in range(blocks):
        pairs, readings = [[] for _ in arms], [None for _ in arms]
        for slot in range(2 * levels):
            role = (block + min(slot, 2 * levels - slot - 1)) % levels
            row, edit = arms[role]
            counts[role] += frame['warm'] + hot
            total = counts[role]
            event, host = stream.timing(f'SLOT {block} {slot} {role} {hot} {total} {edit * total}')
            pairs[role].append(event)
            hosts.append(host)
            if primary and slot < levels:
                readings[role] = busy(stream, frame, row, edit, block, slot, role, state)
                counts[role] += 1
        samples.append(pairs)
        if primary:
            counters.append(readings)
    for total, (_, edit) in zip(counts, arms):
        stream.take(f'END {total} {edit * total}')
    return dict(blocks=samples, busy=counters, host_slots=hosts, hot=hot)


def verify(frame, rows, end, gates=None):
    arms = roles(rows)
    arch = rows[0]['arch']
    stream = Transcript(end['stdout'])
    if arch == 'gfx942':
        stream.take('SINGLE 1 BUS_MATCH 1')
    workers = 304 if arch == 'gfx942' else 32
    runtime, driver, clock = map(int, stream.match(rf'DEVICE {arch} {workers} ([1-9]\d*) ([1-9]\d*) ([1-9]\d*)'))
    device = dict(arch=arch, workers=workers, runtime=runtime, driver=driver, clock_khz=clock)
    record = {}
    for row, edit in arms:
        anchor, cell = row['anchor'], row['cell']
        stream.take(f"SOURCE {edit} {row['layout']} {anchor[0]} {anchor[1]} {anchor[3]} {cell['M']} {cell['N']} {cell['K']}")
        key = f"{edit} {row['index']} {uid_number(row['uid'])} {row['symbol']}"
        stream.take('PICK ' + key)
        stream.take('BIND ' + key)
        stream.take(f"SPACE {edit} {edit * row['padded']}")
        if not edit:
            receipt = identity(row) | dict(device=device, packets=hashes(frame, row), exact_sha256=product(row))
            record[row['id']] = receipt
            if gates is not None:
                require(encode(gates[row['id']]) == encode(receipt), 'unbound timed launch')
    require(end['state'] in ('complete', 'warning') and end['rc'] == 0, 'bad status')
    if gates is None:
        result = verify_gate(stream, frame, arms, record)
    else:
        result = verify_time(stream, frame, arms)
        result['device'] = device
        require(math.isfinite(math.fsum(result['host_slots'])), 'nonfinite host times')
    stream.finish()
    return result
