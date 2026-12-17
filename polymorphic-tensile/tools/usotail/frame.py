"""Usage: imported by usotail.register and usotail.worker. CPU-only, standard library."""

import hashlib
import math
import re
import struct


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def packet_args(row, kernel):
    recipe, abi = kernel['recipe'], kernel['abi']
    size, cell = recipe['size'], row['cell']
    arch = row['arch']
    remote = arch == 'gfx942'
    rows, cols, depth = cell['M'], cell['N'], cell['K']
    check(arch in ('gfx942', 'gfx1201') and recipe['arch'] == arch == cell['arch']
          and type(row['index']) is int and row['index'] == recipe['index'] >= 0 and row['uid'] == recipe['uid']
          and row['symbol'] == recipe['symbol_sha256'] and row['body'] == abi['body']
          and cell['transA'] == recipe['transA'] == 'T' and cell['transB'] == recipe['transB'] == ('T' if remote else 'N')
          and depth == 2048 and min(rows, cols) > 1 and cell['batch'] == cell['GSU'] == 1, 'unbound frame')
    check(size['macroTile'] == [cell['MT0'], cell['MT1'], 1] and size['depthU'] == cell['DU']
          and size['staggerUMapping'] in (0, 1) and 0 < size['staggerU'] < 256
          and 0 <= size['staggerStrideShift'] <= 31 and size['workGroupMappingXCCGroup'] == -1,
          'wrong tile, stagger or group')
    groups = math.ceil(rows / cell['MT0']) * math.ceil(cols / cell['MT1'])
    check(groups == row['grid'] and ((remote and groups > 152 and size['globalSplitU'] == -1)
                                     or (not remote and size['globalSplitU'] == 1)), 'GSU1 not determined')
    check(size['workGroupMappingXCC'] == (8 if remote else 1) and 0 < size['workGroupMapping'] <= 65535,
          'unknown XCC mapping')
    mapping = (304 if remote else 32) << 22 | size['workGroupMappingXCC'] << 16 | size['workGroupMapping']
    low = 1 | size['globalSplitUCoalesced'] << 15 | size['globalSplitUWorkGroupMappingRoundRobin'] << 14
    high = size['staggerU'] << 16 | size['staggerStrideShift'] << 24 | size['staggerUMapping'] << 29
    length = abi['packed']
    check(length in ((192,) if remote else (204, 208)), 'unknown argument layout')
    images = []
    for word in (high | low, low):
        words = [1, word, mapping, groups, rows, cols, 1, depth, 0, 0, 0, 0, depth, depth * rows,
                 cols if remote else depth, depth * cols, 0x3a800000, 0, 0, 0, 0, 0, rows, rows * cols,
                 rows, rows * cols] + [0] * (length // 4 - 26)
        words[30 if remote else (39 if length == 208 else 38)] = 4
        images.append(struct.pack(f'<{len(words)}I', *words).hex())
    calls = max(4, min(128, math.ceil(2**36 / (2 * rows * cols * depth))))
    alphabet = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'
    check(re.fullmatch(r'0u[0-9A-Za-z]+', row['uid']), 'missing UID')
    numeric = 0
    for digit in row['uid'][2:]:
        numeric = numeric * 62 + alphabet.index(digit)
    return [rows, cols, depth, arch, row['index'], numeric, row['symbol'], groups, low | high,
            calls, kernel['threads'], mapping, *images]


def bound_launch(row, kernel):
    launch = packet_args(row, kernel)
    check(type(row['launch']) is list and len(row['launch']) == len(launch)
          and all(type(expected) is type(actual) and expected == actual
                  for expected, actual in zip(launch, row['launch'])), 'altered launch')
    return launch


def parse_frame(raw, stage, launch, prior='-'):
    check(type(launch) is list and len(launch) == 14, 'need both packet images')
    rows, cols, depth, arch, index, uid, symbol, groups, _, calls, threads, _, *images = launch
    check(arch in ('gfx942', 'gfx1201') and type(index) is int and index >= 0 and type(uid) is int and uid > 0
          and re.fullmatch('[0-9a-f]{64}', symbol) and len(images[0]) in ((384,) if arch == 'gfx942' else (408, 416))
          and all(re.fullmatch('[0-9a-f]+', image) for image in images) and images[0][12:16] != '0000'
          and images[1] == images[0][:12] + '0000' + images[0][16:], 'invalid packet pair')
    check(stage in ('gate', 'counter', 'measure') and (stage == 'gate') == (prior == '-')
          and (stage != 'counter' or arch == 'gfx942') and raw.endswith('\n') and '\r' not in raw, 'bad stage or frame')
    lines = iter(raw[:-1].split('\n'))

    def take(pattern):
        match = re.fullmatch(pattern, next(lines, ''), re.ASCII)
        check(match, 'frame line refused: ' + pattern[:35])
        return match.groups()

    workers = 304 if arch == 'gfx942' else 32
    device = take(f'DEVICE {arch} {workers}' + r' (7\d{7}) (7\d{7}) ([1-9]\d*)')
    take(f'PICK {index} {uid} {symbol}')
    identity = ''
    outputs, synchronizers = {}, []
    reference = sha(struct.pack('<e', depth / 1024) * (rows * cols))
    for pattern, extent in [('exact', 1), ('rows', rows), ('cols', cols), ('general', 1)]:
        for arm, packet in enumerate(images):
            if pattern == 'exact':
                if arch == 'gfx942':
                    synchronizers.append(take(f'SYNC {arm} ([01])')[0])
                take(f'BIND {arm} {len(packet) // 2} {groups * threads} 1 1 {threads} 1 1 0 0 {packet}')
                identity += packet
            differences, nonzero, digest = take(f'GATE {pattern} {arm} ' + r'(0|[1-9]\d*) ([1-9]\d*) ([0-9a-f]{64})')
            mismatch, count = int(differences), int(nonzero)
            check(mismatch <= rows * cols - rows * cols // extent and count <= rows * cols
                  and (mismatch or not count % extent) and not (arm and mismatch), 'failed duplicate-axis gate')
            if pattern == 'exact':
                check(count == rows * cols and digest == reference, 'wrong exact product')
            outputs[f'{pattern}:{arm}'] = [mismatch, count, digest]
            identity += digest
    signature = sha(identity.encode('ascii'))
    take('IDENTITY ' + signature)
    check(len(set(synchronizers)) <= 1 and prior in ('-', signature), 'changed identity')
    slots = []
    if stage != 'gate':
        for block in range(10):
            for slot in range(4):
                arm = int(slot in (1, 2)) ^ (block % 2)
                if stage == 'counter':
                    take(f'COUNTER {block} {slot} {arm} 3')
                else:
                    values = take(f'SLOT {block} {slot} {arm} {calls}' + r' ((?:0|[1-9]\d*)\.\d{9})' * 2)
                    event, enqueue = map(float, values)
                    check(0 < event < 1e6 and 0 < enqueue < 1e6, 'invalid event or enqueue duration')
                    slots.append([arm, event, enqueue])
    take('END')
    check(next(lines, None) is None, 'extra frame lines')
    return dict(device=list(device), outputs=outputs, sync=synchronizers, identity=signature, slots=slots)
