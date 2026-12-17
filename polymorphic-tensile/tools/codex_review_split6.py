#!/usr/bin/env python3
"""Usage: tools/codex_review_split6.py. Independently check B's recorded launches and exact BF16 hashes, CPU only."""

from collections import Counter, defaultdict
from datetime import datetime
from math import ceil, isfinite
import re
from statistics import median
from struct import pack

import numpy as np

from codex_review_panels6 import LOCAL, REMOTE, SPLIT, WORKERS, blob, encode, git, parse, require, sha, unique
from graph_origami.fresh import numeric


PREFIX = 'graph/splitx/'
INITIAL = '1d8c067bffab8e82bdadf1a42483eff0c6009cdd'
FIRST = '2e5294b14f53838212f6df6cdb2334a0ccee27e2'
ADJUSTED = 'a8dad317c11d02f6d0adc9318b8a3a861aed396e'
GATE_L = '382475790f9fa65cbaa7501cb2517e0ba05b0b35'
FREEZE_L = 'af105a91dcc9dc9aa3bb5818fb4004ab7e7aa6ff'
WARNING = 'Warning: Resource leak detected by SharedSignalPool, 2 Signals leaked.\n'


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


def envelope(attempt, row, code, published):
    head, end, error = attempt['begin'], attempt['end'], attempt['stderr']
    permit = head['permit']
    require(permit['code_pin'] == code and permit['panel'] == SPLIT and permit['approved']['panel'] == SPLIT
            and permit['plan_sha256'] == sha(blob(SPLIT, PREFIX + 'plan.json')), 'not the registered frame')
    started, ended = stamp(head['started_utc']), stamp(end['ended_utc'])
    require(commit_time(code) < started < ended < commit_time(published) + 1, 'acquisition bounds')
    lines = end['stdout']
    require(head['id'] == row['id'] and sha(encode(head)) == end['begin_sha256']
            and sha(('\n'.join(lines) + ('\n' if lines else '')).encode('ascii')) == end['stdout_sha256']
            and sha(error.encode('ascii')) == end['stderr_sha256'], 'attempt or evidence hash mismatch')
    if end['state'] == 'busy':
        require(not lines and not error and end['launched_utc'] is None and end['rc'] is None, 'busy after launch')
    else:
        require(started < stamp(end['launched_utc']) < ended, 'launch not bracketed')
    return lines


def transcript(attempt, row, code, published):
    lines = envelope(attempt, row, code, published)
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
        require(code == FIRST and row['id'] == 'gfx1201-144220c58593' and attempt['stderr'] == WARNING,
                'unexpected rejection')
        return 'initial warning', None
    if end['state'] == 'interfered':
        require(code == ADJUSTED and row['id'] == 'gfx1201-76be578a9cf2' and end['after'] is None
                and attempt['stderr'] == WARNING, 'unknown interruption')
        return 'interfered', None
    if end['state'] == 'warning':
        require(code == ADJUSTED and row['arch'] == LOCAL and attempt['stderr'] == WARNING, 'unknown warning')
    else:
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


def assignments(frame):
    counts, lanes = Counter(), {}
    for row in frame['rows']:
        case, stratum = row['id'], row['stratum']
        if row['arch'] == LOCAL:
            lanes[case] = 'local'
        else:
            lanes[case] = 'scheduled' if counts[stratum] % 2 else 'bare'
            counts[stratum] += 1
    return lanes


def adjusted(frame, document, prior):
    lanes, groups = assignments(frame), defaultdict(list)
    pending = set(document['pending'])
    require(document['initial_sha256'] == sha(blob(INITIAL, PREFIX + 'initial.json')) and
            document['workspace_approval'] == dict(approved=ADJUSTED, request=INITIAL), 'changed amendment')
    for attempt in document['attempts']:
        head = attempt['begin']
        case = head['id']
        require(head['permit'] == document['permit'] and head['lane'] == lanes[case]
                and head['permit']['approved']['workspace'] == INITIAL and head['attempt'] == len(groups[case]),
                'adjusted case not permitted')
        groups[case].append(attempt)
    permitted = {case for case in lanes if case not in prior or prior[case][0] == 'pre-dispatch'}
    require(len(permitted) == 42 and pending == {case for case in permitted if lanes[case] == 'scheduled'}
            and len(pending) == 4 and groups.keys() == permitted - pending, 'omitted or repeated dispatch')
    receipts = {entry['begin']['id']: entry for entry in parse(blob(INITIAL, PREFIX + 'initial.json'))['attempts']}
    decisions = dict(prior)
    for row in frame['rows']:
        case = row['id']
        if case in groups:
            attempts = groups[case]
            previous = 0
            for attempt in attempts[:-1]:
                require(attempt['end']['state'] == 'busy' and not envelope(attempt, row, ADJUSTED, GATE_L)
                        and previous < stamp(attempt['begin']['started_utc']), 'illegal retry')
                previous = stamp(attempt['end']['ended_utc'])
            receipts[case] = attempts[-1]
            require(previous < stamp(attempts[-1]['begin']['started_utc']), 'out-of-order retry')
            decisions[case] = gate(attempts[-1], frame['panels'][row['arch']], row, ADJUSTED, GATE_L)
        item = receipts[case]
        require(item['begin']['lane'] == lanes[case], 'lane changed')
        status, hashes = decisions[case]
        if hashes:
            check_capture(row, document['passed'][case], hashes, item)
        elif case in pending:
            require(status == 'pre-dispatch', 'pending after dispatch')
        else:
            reason = {'initial warning': 'initial-warning-quarantine', 'unsupported': 'support-status-3',
                      'interfered': 'interfered'}[status]
            require(document['refused'][case] == reason, 'wrong refusal')
    require(len(document['passed']) + len(document['refused']) + len(pending) == len(lanes), 'extra case')
    return decisions, receipts


def check_capture(row, capture, hashes, item):
    cell = row['cell']
    lines = item['end']['stdout']
    device = capture['device']
    require(capture['receipt_sha256'] == sha(encode(item)) and capture['packets'] == hashes
            and capture['exact_sha256'] == next(line.split()[-1] for line in lines if line.startswith('GATE exact '))
            and capture['workspace'] == row['tiles'] * row['parts'] * cell['MT0'] * cell['MT1'] * 4
            and capture['lane'] == item['begin']['lane'] and capture['warning'] is bool(item['stderr'])
            and all(row[key] == capture[key] for key in ('uid', 'index', 'symbol'))
            and lines[0] == 'DEVICE ' + ' '.join(str(device[key]) for key in (
                'arch', 'workers', 'runtime', 'driver', 'clock_khz')), 'wrong support projection')


def prices(frame, document, frozen):
    require(frozen['forecasts'].keys() == document['passed'].keys() and frozen['refused'] == document['refused']
            and frozen['pending'] == document['pending'] and frozen['panel'] == SPLIT
            and frozen['plan_sha256'] == sha(blob(SPLIT, PREFIX + 'plan.json'))
            and frozen['constants_sha256'] == 'fd5bfd167305669f0c3f404bd9940c5eff940b73de0d2d0a56d30e18bda904c8'
            and frozen['deadline_utc'] == '2026-12-17T09:30:00.000000+00:00', 'changed pricing frame')
    values = defaultdict(list)
    for row in frame['rows']:
        case, arch = row['id'], row['arch']
        if case not in document['passed']:
            continue
        capture, price = document['passed'][case], frozen['forecasts'][case]
        kernel = frame['panels'][arch]['kernels'][row['uid']]
        require(all(capture[key] == price[key] for key in ('uid', 'index', 'symbol', 'lane', 'packets'))
                and price['text_sha256'] == kernel['abi']['text_sha256'] and price['changed'] == ['GSU']
                and price['capture_sha256'] == sha(encode(capture)), 'changed incumbent')
        tiles, slots, parts = row['tiles'], row['slots'], row['parts']
        predicted = price['delta_pct']
        require(predicted['zero'] == predicted['stock'] == 0 and set(predicted) == set(frozen['methods'])
                and predicted['rounds'] == 100 * (ceil(tiles * parts / slots) / (parts * ceil(tiles / slots)) - 1)
                and all(isfinite(value) and value > -100 and price['ratio'][method] == 1 + value / 100
                        for method, value in predicted.items()), 'changed contrast')
        for method in ('stock', 'fixup', 'all'):
            before, after = (price[side]['cycles'][method] for side in ('before', 'after'))
            require(before > 0 and after > 0 and after - before == price['delta_cycles'][method]
                    and 100 * (after - before) / before == predicted[method], 'invalid cost difference')
        values[arch].append(price)
    return {arch: dict(count=len(items), uids=len({item['uid'] for item in items}),
                       bodies=len({item['text_sha256'] for item in items}),
                       faster=sum(item['delta_pct']['all'] < 0 for item in items),
                       medians={method: median(item['delta_pct'][method] for item in items)
                                for method in frozen['methods']}) for arch, items in values.items()}


def staged():
    for predecessor, successor in zip((SPLIT, FIRST, INITIAL, ADJUSTED, GATE_L, FREEZE_L),
                                      (FIRST, INITIAL, ADJUSTED, GATE_L, FREEZE_L, 'origin/pt/codex-splitx'), strict=True):
        git('merge-base', '--is-ancestor', predecessor, successor)
    frame = parse(blob(SPLIT, PREFIX + 'plan.json'))
    gate_raw = blob(GATE_L, PREFIX + 'gate.json')
    document, frozen = parse(gate_raw), parse(blob(FREEZE_L, PREFIX + 'freeze.json'))
    require(frozen['gate_pin'] == GATE_L and frozen['gate_sha256'] == sha(gate_raw)
            and frozen['track'] == 'L' and frozen['timing_arch'] == LOCAL, 'wrong L provenance')
    decisions, receipts = adjusted(frame, document, initial())
    summary = dict(counts=dict(Counter(state for state, _ in decisions.values())),
                   prices=prices(frame, document, frozen), digest=sha(encode(frozen['forecasts'])))
    return summary, receipts


if __name__ == '__main__':
    print(encode(staged()[0]).decode(), end='')
