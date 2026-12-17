#!/usr/bin/env python3
"""Usage: tools/codex_review_split6.py. Independently check B's recorded launches and exact BF16 hashes, CPU only."""

from collections import Counter
from datetime import datetime
import re
from struct import pack

import numpy as np

from codex_review_panels6 import LOCAL, REMOTE, SPLIT, WORKERS, blob, encode, git, parse, require, sha, unique
from graph_origami.fresh import numeric


PREFIX = 'graph/splitx/'
INITIAL = '1d8c067bffab8e82bdadf1a42483eff0c6009cdd'
FIRST = '2e5294b14f53838212f6df6cdb2334a0ccee27e2'


def stamp(text):
    instant = datetime.fromisoformat(text)
    require(text.endswith('+00:00') and instant.isoformat(timespec='microseconds') == text, 'UTC')
    return instant.timestamp()


def commit_time(revision):
    return int(git('show', '-s', '--format=%ct', revision))


def exact_product(rows, cols, depth):
    horizontal = 1 + np.arange(cols, dtype='<f4')[:, None] % 5
    vertical = 1 + np.arange(rows, dtype='<f4') % 7
    product = horizontal * vertical * ((1 << (depth.bit_length() - 1)) / 512)
    bits = product.view('<u4')
    require(not (bits & 65535).any(), 'product is not exact BF16')
    return sha((bits >> 16).astype('<u2').tobytes())


def packets(panel, row):
    """Build the normalized ABI words from the checked release, not from the observed words."""
    cell, arch, parts = row['cell'], row['arch'], row['parts']
    rows, cols, depth = cell['M'], cell['N'], cell['K']
    kernel = panel['kernels'][row['uid']]
    size = kernel['recipe']['size']
    group = size['workGroupMappingXCCGroup']
    group = WORKERS[arch] if group == -1 else group
    mapping = group * 2**22 + size['workGroupMappingXCC'] * 2**16 + size['workGroupMapping']
    main_length = kernel['abi']['packed']
    expected = {}
    for edit in (0, 1):
        destination = 3 + edit
        stride = rows * cols * edit
        split = parts if edit else 1
        groups = row['tiles'] * split
        words = [1, split, mapping, groups, rows, cols, 1, depth, 1, 0, 2, 0, depth, 0, depth, 0,
                 0x3f800000, 0, destination, 0, destination, 0, rows, stride, rows, stride]
        words += [0] * (main_length // 4 - len(words))
        expected[edit, 0] = (row['symbol'], groups, kernel['threads'], words)
    words = [3, 0, 4, 0, 3, 0]
    if arch == LOCAL:
        words += [0] * 12 + [0x3f800000] + [0] * 4 + [rows, 0, rows, rows * cols, rows, 0, 0]
    else:
        words += [0x3f800000, 0, rows, 0, rows, rows * cols, rows, 0]
    words += [rows, cols, 1, parts] + [0] * 6
    post = panel['post'].replace('PostGSU2_', f'PostGSU{parts}_')
    expected[1, 1] = (sha(post.encode()), (rows * cols + 1023) // 1024, 256, words)
    return expected


def confirm_packets(panel, row, lines):
    kernels = [line for line in lines if line.startswith('KERNEL ')]
    captures = [line for line in lines if line.startswith('PACK ')]
    result = []
    for (role, (symbol, groups, threads, words)), kernel, capture in zip(
            packets(panel, row).items(), kernels, captures, strict=True):
        header = f'{role[0]} {role[1]}'
        require(kernel == f'KERNEL {header} {symbol} {4 * len(words)} {groups} {threads}', 'wrong launch')
        digest = sha(pack(f'<{len(words)}I', *words))
        require(capture == f'PACK {header} {digest} ' + ' '.join(map(str, words)), 'unexpected argument word')
        result.append(digest)
    return result


def products(row, lines):
    cell = row['cell']
    exact = exact_product(cell['M'], cell['N'], cell['K'])
    gates = [line.split() for line in lines if line.startswith('GATE ')]
    require(len(gates) == 12, 'partial bitwise checks')
    for index, fields in enumerate(gates):
        pattern = ('exact', 'rows', 'cols')[index // 4]
        require(len(fields) == 7 and fields[1:4] == [pattern, str(index // 2 % 2), str(index % 2)]
                and 0 < int(fields[4]) <= cell['M'] * cell['N'] and fields[5] == '0'
                and re.fullmatch('[0-9a-f]{64}', fields[6]) and fields[4:] == gates[index ^ 1][4:],
                'failed gate or unequal mirror')
        if pattern == 'exact':
            require(fields[6] == exact and int(fields[4]) == cell['M'] * cell['N'], 'wrong reference product')
    require(lines[-1] == 'END 6 0 6 6', 'wrong gate launch counts')


def transcript(attempt, row, code, published):
    head, end, error = attempt['begin'], attempt['end'], attempt['stderr']
    permit = head['permit']
    require(permit['code_pin'] == code and permit['panel'] == SPLIT and permit['approved']['panel'] == SPLIT
            and permit['plan_sha256'] == sha(blob(SPLIT, PREFIX + 'plan.json')), 'not the registered frame')
    require(commit_time(code) < stamp(head['started_utc']) < stamp(end['launched_utc'])
            < stamp(end['ended_utc']) < commit_time(published) + 1, 'acquisition bounds')
    lines = end['stdout']
    require(head['id'] == row['id'] and sha(encode(head)) == end['begin_sha256']
            and sha(('\n'.join(lines) + '\n').encode('ascii')) == end['stdout_sha256']
            and sha(error.encode('ascii')) == end['stderr_sha256'], 'attempt or evidence hash mismatch')
    arch = row['arch']
    require(lines[0].startswith(f'DEVICE {arch} {WORKERS[arch]} '), 'device')
    identity = f"{row['index']} {numeric(row['uid'])} {row['symbol']}"
    require(lines[1:5] == [f'PICK 0 {identity}', f'BIND 0 {identity}', 'SPACE 0 0', f'PICK 1 {identity}'],
            'incumbent changed')
    return lines


def gate(attempt, panel, row, code, published):
    lines = transcript(attempt, row, code, published)
    end = attempt['end']
    require(attempt['begin']['permit']['stage'] == 'gate' and not any(line.startswith('SLOT') for line in lines),
            'unexpected timing')
    if lines[5:] == ['STATUS 3', 'REJECT hipBLASLt']:
        require(end['rc'] == 1 and end['state'] == 'rejected', 'status not refused')
        return 'unsupported', None
    cell = row['cell']
    size = row['tiles'] * row['parts'] * cell['MT0'] * cell['MT1'] * 4
    require(lines[5:7] == [f"BIND 1 {row['index']} {numeric(row['uid'])} {row['symbol']}", f'SPACE 1 {size}']
            and size <= 256 << 20, 'changed split identity or allocation')
    if lines[7:] == ['REJECT workspace']:
        require(code == FIRST and end['rc'] == 1 and end['state'] == 'rejected' and size > row['workspace'],
                'not an initial workspace stop')
        return 'pre-dispatch', None
    require(len(lines) == 26 and encode(end['rc']) == encode(0), 'gate launch error')
    hashes = confirm_packets(panel, row, lines)
    products(row, lines)
    if end['state'] == 'rejected':
        require(code == FIRST and row['id'] == 'gfx1201-144220c58593' and attempt['stderr'], 'unexpected rejection')
        return 'initial warning', None
    require(end['state'] == 'complete' and not attempt['stderr'], 'unverified warning or incomplete gate')
    return 'pass', hashes


def initial():
    git('merge-base', '--is-ancestor', INITIAL, 'origin/pt/codex-splitx')
    frame = parse(blob(SPLIT, PREFIX + 'plan.json'))
    attempts = parse(blob(INITIAL, PREFIX + 'initial.json'))['attempts']
    entries = unique((item['begin']['id'], item) for item in attempts)
    expected = {row['id'] for row in frame['rows'] if row['arch'] == REMOTE} | {'gfx1201-144220c58593'}
    require(entries.keys() == expected, 'first wave support')
    return {row['id']: gate(entries[row['id']], frame['panels'][row['arch']], row, FIRST, INITIAL)
            for row in frame['rows'] if row['id'] in entries}


if __name__ == '__main__':
    print(encode(dict(Counter(status for status, _ in initial().values()))).decode(), end='')
