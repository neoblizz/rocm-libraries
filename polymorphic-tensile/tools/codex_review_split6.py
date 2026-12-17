#!/usr/bin/env python3
"""Usage: tools/codex_review_split6.py [--measure L_COMMIT [--aliases LOCAL_DIR PRIMARY_DIR]] [--raw-primary RAW] [--measure-primary P]."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from math import ceil, isfinite
from pathlib import Path
import re
from statistics import median
from struct import pack

import numpy as np

from codex_review_panels6 import LOCAL, REMOTE, SPLIT, WORKERS, blob, encode, git, parse, require, sha, table, unique
from codex_review_score6 import paired, score, slots
from graph_origami.fresh import numeric


PREFIX = 'graph/splitx/'
INITIAL = '1d8c067bffab8e82bdadf1a42483eff0c6009cdd'
FIRST = '2e5294b14f53838212f6df6cdb2334a0ccee27e2'
ADJUSTED = 'a8dad317c11d02f6d0adc9318b8a3a861aed396e'
GATE_L = '382475790f9fa65cbaa7501cb2517e0ba05b0b35'
FREEZE_L = 'af105a91dcc9dc9aa3bb5818fb4004ab7e7aa6ff'
PERMIT_L = 'bf8dca063d4e1089ab12f592f7f3769ba78dc688'
GATE_P = '4fdb3c7784457d51403c7eebdc99eca467a6f3f7'
FREEZE_P = '83247f9094f731d62d6a3e2ec4dc44195244d88a'
PERMIT_P = '1a50d07e3d6473c757c329028a5a2541c32cd4fa'
ISSUED_P = '2026-12-17T07:56:26Z'
INTERRUPTION = '6fe2a9973a111534937bca4168501288d1df24fa'
LOST = 'gfx942-809892f51f2e'
LOST_SHA = '4c22540fd8aede80527235208a0cdaa1cbd60f264d04b988cbfa08cf609fb174'
OVERLAY = '00b833e26a79c720229b160390c54b5837e46769'
RESUME = 'fa491d85d1def9743a6ad2b020233f930cf9074a'
BARE_SHA = '088696d706101812325deba8e5259982b30cf2ff6ce8020a123f7083ef9e1a4f'
REALLOCATED = '45eb9e4e1f315c679d759a9b5379b1ab1078dd08'
PRIMARY = PREFIX + 'primary/'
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
    if end['state'] in ('busy', 'preflight-failed'):
        require(not lines and not error and all(end[field] is None for field in ('launched_utc', 'rc', 'before', 'after')),
                'preflight evidence after launch')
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


def scheduled(receipts):
    git('merge-base', '--is-ancestor', FREEZE_L, GATE_P)
    git('merge-base', '--is-ancestor', GATE_P, 'origin/pt/codex-splitx')
    frame = parse(blob(SPLIT, PREFIX + 'plan.json'))
    earlier = parse(blob(GATE_L, PREFIX + 'gate.json'))
    document = parse(blob(GATE_P, PRIMARY + 'gate.json'))
    require(document['track'] == 'P' and document['prior'] == FREEZE_L and not document['pending']
            and document['unavailable'] is False and all(document[key] == earlier[key]
            for key in ('initial_sha256', 'permit', 'refused', 'workspace_approval')), 'gate rules changed')
    extra = unique((entry['begin']['id'], entry) for entry in document['attempts'])
    require(len(extra) == 4 and extra.keys() == set(earlier['pending'])
            and document['passed'].keys() == earlier['passed'].keys() | extra.keys()
            and all(encode(document['passed'][case]) == encode(value) for case, value in earlier['passed'].items()),
            'changed earlier gate or repriced cases')
    deadline = stamp(parse(blob(FREEZE_L, PREFIX + 'freeze.json'))['deadline_utc'])
    for row in frame['rows']:
        case = row['id']
        if case not in extra:
            continue
        entry = extra[case]
        head = entry['begin']
        require(earlier['permit'] == head['permit'] and head['lane'] == 'scheduled' and row['arch'] == REMOTE
                and head['attempt'] == 0 and stamp(head['started_utc']) <= deadline, 'scheduled gate authority')
        outcome, hashes = gate(entry, frame['panels'][REMOTE], row, ADJUSTED, GATE_P)
        require(outcome == 'pass', 'not a passed gate')
        check_capture(row, document['passed'][case], hashes, entry)
    return receipts | extra, document


def primary(pin, document):
    git('merge-base', '--is-ancestor', GATE_P, pin)
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-splitx')
    earlier = parse(blob(FREEZE_L, PREFIX + 'freeze.json'))
    frozen = parse(blob(pin, PRIMARY + 'freeze.json'))
    variable = {'gate_pin', 'gate_sha256', 'track', 'timing_arch', 'support', 'forecasts', 'prior', 'pending'}
    require(frozen.keys() == earlier.keys() and frozen['gate_pin'] == GATE_P and frozen['track'] == 'P'
            and frozen['timing_arch'] == REMOTE and frozen['prior'] == FREEZE_L
            and frozen['gate_sha256'] == sha(encode(document)) and not frozen['pending']
            and all(encode(frozen[key]) == encode(earlier[key]) for key in earlier.keys() - variable), 'changed method')
    copied = {case: frozen['forecasts'][case] for case in earlier['forecasts']}
    require(encode(copied) == encode(earlier['forecasts'])
            and frozen['forecasts'].keys() - copied.keys() == set(earlier['pending']), 'repriced L forecast')
    return prices(parse(blob(SPLIT, PREFIX + 'plan.json')), document, frozen)


def approval(prefix, permit_pin, freeze_pin, issued):
    permit = parse(blob(permit_pin, prefix + 'permit.json'))
    gate_raw, frozen_raw = [blob(freeze_pin, prefix + name + '.json') for name in ('gate', 'freeze')]
    build_raw = blob(freeze_pin, PREFIX + 'devices-staged.json')
    signed = permit['authorization']
    line = 'APPROVED freeze ' + freeze_pin
    require(signed['approval_sha256'] == sha(line.encode()) and signed['issued_utc'] == issued
            and signed['lines_sha256'] == sha((line + '\nissued ' + issued).encode())
            and signed['clock'] == 'workstation' and commit_time(freeze_pin) <= datetime.fromisoformat(issued).timestamp()
            < stamp(signed['created_utc']) < commit_time(permit_pin) + 1, 'approval chronology')
    require(permit['approved'] == dict(panel=SPLIT, workspace=INITIAL, freeze=freeze_pin)
            and permit['stage'] == 'measure' and permit['code_pin'] == freeze_pin
            and permit['gate_sha256'] == sha(gate_raw) and permit['freeze_sha256'] == sha(frozen_raw)
            and permit['build_sha256'] == sha(build_raw), 'permit not bound to freeze')
    git('merge-base', '--is-ancestor', freeze_pin, permit_pin)
    return permit, parse(gate_raw), parse(frozen_raw), parse(build_raw)


def brackets(entry, previous, until):
    head, end = entry['begin'], entry['end']
    created = stamp(head['permit']['authorization']['created_utc'])
    start, finish = stamp(head['started_utc']), stamp(end['ended_utc'])
    lower = max(previous, created)
    first, last = end['clock_brackets']
    for bracket in (first, last):
        require(set(bracket) == {'workstation_start', 'workstation_end', 'device_node'}, 'unknown clock field')
        left, right = stamp(bracket['workstation_start']), stamp(bracket['workstation_end'])
        require(lower < left <= right < until and right - left < 15, 'workstation clock not bracketed')
        if head['lane'] == 'local':
            require(left == stamp(bracket['device_node']) == right, 'local clock')
        lower = right
    require(created < stamp(first['device_node']) <= start < finish <= stamp(last['device_node']), 'device clock')
    return lower


def lost_attempt(receipts):
    """Authenticate the one non-observation. Never return or reduce its timings."""
    git('merge-base', '--is-ancestor', PERMIT_P, INTERRUPTION)
    git('merge-base', '--is-ancestor', INTERRUPTION, 'origin/pt/codex-splitx')
    permit, document, _, build = approval(PRIMARY, PERMIT_P, FREEZE_P, ISSUED_P)
    frame = parse(blob(SPLIT, PREFIX + 'plan.json'))
    row, = (case for case in frame['rows'] if case['id'] == LOST)
    root = PRIMARY + 'interrupted/' + LOST + '.0000.'
    entry = {name: parse(blob(INTERRUPTION, root + name + '.json')) for name in ('begin', 'end')}
    entry['stderr'] = ''
    head, end = entry['begin'], entry['end']
    capture = document['passed'][LOST]
    expected = ['measure', *receipts[LOST]['begin']['args'][1:14], *capture['packets'], str(capture['workspace'])]
    require(sha(encode(entry)) == LOST_SHA and head['permit'] == permit and head['args'] == expected
            and head['lane'] == 'bare' and head['attempt'] == 0 and row['index'] == 42
            and head['image_sha256'] == build['executables'][REMOTE] and 'clock_brackets' not in end,
            'unrecognized interruption')
    lines = envelope(entry, row, FREEZE_P, INTERRUPTION)
    require(confirm_packets(frame['panels'][REMOTE], row, lines) == capture['packets'], 'interrupted identity drift')
    return dict(id=LOST, sha256=LOST_SHA, admitted=False)


def refusal(data, grouped, pin):
    reason = 'transport-missing-clock-brackets'
    git('merge-base', '--is-ancestor', INTERRUPTION, OVERLAY)
    git('merge-base', '--is-ancestor', OVERLAY, pin)
    overlay = dict(case=LOST, reason=reason, receipt_sha256=LOST_SHA, archive=INTERRUPTION,
                   pin=OVERLAY, sha256=sha(blob(OVERLAY, 'tools/splitx/primary.py')))
    require(data['overlay'] == overlay and len(grouped[LOST]) == 1
            and sha(encode(grouped[LOST][0])) == LOST_SHA and data['refused'][LOST] == reason
            and LOST not in data['passed'], 'lost transport cannot be scored, altered or retried')


def transport():
    git('merge-base', '--is-ancestor', OVERLAY, RESUME)
    git('merge-base', '--is-ancestor', RESUME, 'origin/pt/codex-splitx')
    record = parse(blob(RESUME, PRIMARY + 'transport.json'))
    plan = parse(blob(SPLIT, PREFIX + 'plan.json'))
    captures = parse(blob(GATE_P, PRIMARY + 'gate.json'))['passed']
    cases = [row['id'] for row in plan['rows'] if row['id'] in captures
             and captures[row['id']]['lane'] == 'bare' and row['id'] != LOST]
    issued = '2026-12-17T08:07:07Z'
    require(len(cases) == 11 and record['bare_resume_order'] == cases
            and record['permit'] == PERMIT_P and record['permit_sha256'] == sha(blob(PERMIT_P, PRIMARY + 'permit.json'))
            and record['overlay'] == OVERLAY and record['overlay_sha256'] == sha(blob(OVERLAY, 'tools/splitx/primary.py'))
            and record['archive'] == INTERRUPTION and record['quarantine'] == dict(id=LOST, observation=None,
                                                                                    receipt_sha256=LOST_SHA)
            and record['approval_lines_sha256'] == sha(f'APPROVED quarantine {OVERLAY}\nissued {issued}'.encode())
            and record['issued_utc'] == issued and commit_time(OVERLAY) <= datetime.fromisoformat(issued).timestamp()
            < stamp(record['checked_utc']) < commit_time(RESUME) + 1, 'changed quarantine or resumption order')
    return stamp(record['checked_utc'])


def reallocation():
    request = 'd9b517295fbc6533ca48d8c51c3341aeb45a6b24'
    scheduler = '57dd2df965ebe26b88a9941f5fcc95f5c55446cb'
    issued = '2026-12-17T08:15:44Z'
    for left, right in ((RESUME, request), (request, scheduler), (scheduler, REALLOCATED),
                        (REALLOCATED, 'origin/pt/codex-splitx')):
        git('merge-base', '--is-ancestor', left, right)
    raw = blob(REALLOCATED, PRIMARY + 'reallocation.json')
    proof = parse(raw)
    gate_doc = parse(blob(GATE_P, PRIMARY + 'gate.json'))
    scheduled = [row['id'] for row in parse(blob(SPLIT, PREFIX + 'plan.json'))['rows']
                 if gate_doc['passed'].get(row['id'], {}).get('lane') == 'scheduled']
    original = blob(RESUME, PRIMARY + 'transport.json')
    require(len(scheduled) == 9 and proof['scheduled_order'] == scheduled and proof['permit'] == PERMIT_P
            and proof['transport_pin'] == RESUME and proof['transport_sha256'] == sha(original)
            and proof['transport'] == parse(original)['transport'] and proof['request'] == request
            and proof['issued_utc'] == issued and proof['scheduler_pin'] == scheduler
            and proof['approval_lines_sha256'] == sha(f'APPROVED reallocation {request}\nissued {issued}'.encode())
            and proof['clock_sha256'] == sha(blob(FREEZE_P, 'tools/splitx/clock.py'))
            and proof['scheduler_sha256'] == sha(blob(scheduler, 'tools/splitx/scheduler.py')), 'unbound approval')
    vacant, submitted = proof['vacant'], proof['submitted']
    old, = vacant['jobs']
    same, new = submitted['jobs']
    command = ('srun -p {partition} --gres=gpu:1 -N1 -n1 -c2 -t 00:04:00 --job-name={name} '
               'env PYTHONPATH=tools python3 -B -m splitx.collect measure scheduled')
    for active, item in enumerate((vacant, submitted)):
        require(item['permit_sha256'] == sha(blob(PERMIT_P, PRIMARY + 'permit.json'))
                and item['command'] == command and item['clock'] == 'scheduler UTC' and item['directory'] == 'present'
                and encode([item['active'], item['entries']]) == encode([active, 0]), 'not a clean resubmission')
    require(same == old and old['state'] == 'FAILED' and old['exit_code'] == '1:0'
            and new['state'] == 'PENDING' and new['started_utc'] is new['ended_utc'] is None
            and old['submitted_utc'] < issued < old['started_utc'] < old['ended_utc'] <= vacant['checked_utc']
            < new['submitted_utc'] <= submitted['checked_utc'], 'not a terminal first allocation or overlapping')
    return sha(raw)


def scheduled_span(first, last, prior, final):
    old, queued = prior['jobs']
    _, job = final['jobs']
    start, end, checked = job['started_utc'], job['ended_utc'], final['checked_utc']
    for value in (start, end, checked):
        require(datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ').isoformat() + 'Z' == value, 'scheduler time')
    completed = queued | dict(state='COMPLETED', started_utc=start, ended_utc=end, exit_code='0:0')
    expected = prior | dict(active=0, entries=18, jobs=[old, completed], checked_utc=checked)
    require(encode(expected) == encode(final) and prior['checked_utc'] <= start <= end <= checked,
            'unrecognized final scheduled history')
    stamp(first)
    stamp(last)
    span = datetime.fromisoformat(last) - datetime.fromisoformat(first)
    duration = datetime.fromisoformat(end) - datetime.fromisoformat(start)
    tick = timedelta(microseconds=1)
    require(0 < span // tick <= duration // tick + 2000001, 'impossible job span')
    return dict(scheduler=duration // tick, workstation_lower=span // tick, tolerance=2000001)


def bound_attempt(entry, number, row, capture, original, permit, build, published):
    head, end = entry['begin'], entry['end']
    arch, lane = row['arch'], capture['lane']
    args = ['measure', *original['begin']['args'][1:14], *capture['packets'], str(capture['workspace'])]
    expected = dict(id=row['id'], permit=permit, lane=lane, args=args, sources=build['sources'], attempt=number,
                    image_sha256=build['executables'][arch], library_manifest_sha256=build['artifacts'][arch],
                    clock='workstation' if arch == LOCAL else 'compute', started_utc=head['started_utc'])
    require(encode(head) == encode(expected) and set(entry) == {'begin', 'end', 'stderr'}
            and set(end) == {'state', 'launched_utc', 'ended_utc', 'begin_sha256', 'rc', 'before', 'after',
                             'stdout', 'stdout_sha256', 'stderr_sha256', 'clock_brackets'}, 'attempt binding')
    require(isinstance(end['stdout'], list) and all('\n' not in line and '\r' not in line for line in end['stdout']),
            'malformed transcript')
    envelope(entry, row, permit['code_pin'], published)


def primary_raw(pin, receipts, measured=None):
    pin = git('rev-parse', pin)
    git('merge-base', '--is-ancestor', REALLOCATED, pin)
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-splitx')
    path = 'polymorphic-tensile/' + PRIMARY
    require(git('log', '--format=%H', REALLOCATED + '..' + pin, '--', path + 'raw.json') == pin
            and not git('log', '-1', '--format=%H', REALLOCATED + '..' + pin, '--',
                        path + 'measure.json', path + 'scores.json'), 'raw must be a separate first publication')
    raw = blob(pin, PRIMARY + 'raw.json')
    document = parse(raw)
    attempts = document['attempts']
    if measured is not None:
        git('merge-base', '--is-ancestor', pin, measured)
        require(pin != git('rev-parse', measured) and raw == blob(measured, PRIMARY + 'raw.json')
                and encode(attempts) == encode(parse(blob(measured, PRIMARY + 'measure.json'))['attempts']),
                'overlay did not preserve raw attempts')
    request = parse(blob(REALLOCATED, PRIMARY + 'reallocation.json'))
    permit, gate_doc, _, build = approval(PRIMARY, PERMIT_P, FREEZE_P, ISSUED_P)
    frame = parse(blob(SPLIT, PREFIX + 'plan.json'))
    allowed = {row['id']: row for row in frame['rows'] if row['arch'] == REMOTE and row['id'] in gate_doc['passed']}
    entries = unique((entry['begin']['id'], entry) for entry in attempts)
    require(list(entries) == sorted(allowed) and len(entries) == 21 and sha(encode(entries[LOST])) == LOST_SHA,
            'wrong raw support')
    bare = [sha(encode(entries[key])) for key in entries if gate_doc['passed'][key]['lane'] == 'bare']
    require(len(bare) == 12 and sha(encode(sorted(bare))) == BARE_SHA, 'changed B18 bare tranche')
    wall = dict(bare=transport(), scheduled=datetime.fromisoformat(request['issued_utc']).timestamp())
    device = dict(bare=stamp(entries[LOST]['end']['ended_utc']), scheduled=0)
    until = commit_time(pin) + 1
    for case, row in allowed.items():
        if case == LOST:
            continue
        capture, entry = gate_doc['passed'][case], entries[case]
        lane = capture['lane']
        bound_attempt(entry, 0, row, capture, receipts[case], permit, build, pin)
        require(not entry['stderr'] and device[lane] < stamp(entry['begin']['started_utc']), 'diagnostic or overlap')
        device[lane] = stamp(entry['end']['ended_utc'])
        wall[lane] = brackets(entry, wall[lane], until)
    ordered = [entries[key] for key in request['scheduled_order']]
    span = scheduled_span(ordered[0]['end']['clock_brackets'][0]['workstation_end'],
                          ordered[-1]['end']['clock_brackets'][1]['workstation_start'],
                          request['submitted'], document['accounting'])
    require(raw == encode(dict(schema='polymorphic-tensile/splitx-raw/1', reallocation_pin=REALLOCATED,
                               reallocation_sha256=reallocation(), accounting=document['accounting'],
                               attempts=attempts, elapsed_us=span)), 'unbound raw archive or duration mismatch')
    return dict(pin=pin, sha256=sha(raw), attempts=len(entries), elapsed_us=span)


def measured_row(frame, row, capture, original, attempt, accepted):
    head, end = attempt['begin'], attempt['end']
    lines = end['stdout']
    old = original['end']['stdout']
    prefix = [line for line in old if not line.startswith(('GATE ', 'END '))]
    require(len(prefix) == 13 and lines[:13] == prefix and original['begin']['id'] == row['id']
            and encode(end['rc']) == encode(0) and end['state'] in ('complete', 'warning')
            and end['before'] and end['after'], 'incomplete or changed launch')
    if end['state'] == 'warning':
        require(row['arch'] == LOCAL and attempt['stderr'] == WARNING, 'unexpected warning')
    else:
        require(not attempt['stderr'], 'diagnostics without warning')
    require((frame['warm'], frame['hot'], frame['blocks']) == (4, 48, 8), 'protocol drift')
    blocks, host = slots(lines[13:], hot=48, split=True)
    require(accepted['receipt_sha256'] == sha(encode(attempt)) and accepted['lane'] == head['lane'] == capture['lane']
            and accepted['warning'] is bool(attempt['stderr']) and encode(accepted['blocks']) == encode(blocks)
            and encode(accepted['host_over_event']) == encode(host), 'changed reduction input')
    return dict(**paired(blocks), host_max=max(host))


def timing(pin, receipts, *, prefix=PREFIX, permit_pin=PERMIT_L, freeze_pin=FREEZE_L,
           issued='2026-12-17T07:27:52Z', arch=LOCAL):
    git('merge-base', '--is-ancestor', permit_pin, pin)
    git('merge-base', '--is-ancestor', pin, 'origin/pt/codex-splitx')
    frame = parse(blob(SPLIT, PREFIX + 'plan.json'))
    permit, gate_doc, frozen, build = approval(prefix, permit_pin, freeze_pin, issued)
    data = parse(blob(pin, prefix + 'measure.json'))
    require(data['permit_pin'] == permit_pin and data['permit'] == permit and data['stage'] == 'measure'
            and data['track'] == frozen['track'] and frozen['timing_arch'] == arch, 'wrong timing authority')
    allowed = {row['id'] for row in frame['rows'] if row['arch'] == arch and row['id'] in gate_doc['passed']}
    require(not data['passed'].keys() & data['refused'].keys() and allowed == data['passed'].keys()
            | data['refused'].keys(), 'incomplete support or non-unique decision')
    grouped, times = defaultdict(list), {}
    for entry in data['attempts']:
        grouped[entry['begin']['id']].append(entry)
    require(grouped.keys() == allowed, 'unregistered attempt or missing receipt')
    if arch == REMOTE:
        git('merge-base', '--is-ancestor', REALLOCATED, pin)
        lost_attempt(receipts)
        refusal(data, grouped, pin)
        raw_pin = git('log', '-1', '--format=%H', pin, '--', 'polymorphic-tensile/' + PRIMARY + 'raw.json')
        require(raw_pin, 'no prior raw publication')
        primary_raw(raw_pin, receipts, pin)
        git('merge-base', '--is-ancestor', RESUME, pin)
        times['bare'] = max(commit_time(RESUME), transport())
    rows = []
    for row in frame['rows']:
        case = row['id']
        if case not in allowed or case == LOST:
            continue
        capture = gate_doc['passed'][case]
        original, prediction = receipts[case], frozen['forecasts'][case]
        lane = capture['lane']
        for number, entry in enumerate(grouped[case]):
            bound_attempt(entry, number, row, capture, original, permit, build, pin)
            times[lane] = brackets(entry, times.get(lane, commit_time(permit_pin)), commit_time(pin) + 1)
            state = entry['end']['state']
            require((state == 'busy') == (number + 1 < len(grouped[case])), 'retry after dispatch or missing end')
        if case in data['refused']:
            require(data['refused'][case] == state and state in ('interrupted', 'interfered', 'preflight-failed')
                    and entry['end']['after'] is None, 'unjustified exclusion')
            continue
        values = measured_row(frame, row, capture, original, entry, data['passed'][case])
        rows.append(dict(**{key: row[key] for key in ('id', 'problem', 'index', 'uid', 'arch', 'stratum')},
                         lane=lane, prices=prediction['delta_pct'], text_sha256=prediction['text_sha256'], **values))
    return rows, dict(attempts=len(data['attempts']), timed=len(allowed), refused=data['refused'], complete=len(rows))


def summary(rows):
    return dict(median_pct=median(row['observed'] for row in rows), median_floor=median(row['floor'] for row in rows),
                predicted_median_pct=median(row['prices']['all'] for row in rows),
                predicted_faster=sum(row['prices']['all'] < 0 for row in rows),
                resolved_faster=sum(row['observed'] < -row['floor'] for row in rows),
                resolved_slower=sum(row['observed'] > row['floor'] for row in rows),
                resolved_magnitude=sum(abs(row['observed']) > 2 * row['floor'] for row in rows),
                units={unit: score(rows, 'all', unit) for unit in ('uid', 'problem', 'text_sha256')})


def alias_sensitivity(rows, local, primary):
    """Join both B1-era ledger tiers through all compiled aliases, then mask, never replace, exposed L rows."""
    plan = parse(blob(SPLIT, PREFIX + 'plan.json'))
    ledger = parse(blob('197e589ca2cac8180f5b05c68aacb6ec0911f933', 'graph/steer5/exposure-ledger.json'))['keys']
    hits, counts = [], {}

    def screen(arch, folder):
        panel = plan['panels'][arch]
        solutions, shapes, _, inverse, texts = table(arch, folder, panel)
        registered = {kernel['abi']['text_sha256'] for kernel in panel['kernels'].values()}
        aliases = [record for record in solutions.values() if texts[record['kernelName']] in registered]
        counts[arch] = len(aliases)
        for record in aliases:
            index, number = record['index'], record['solutionUid']
            require(inverse[number] == index, 'inconsistent inverse')
            identity = dict(uid=str(number), index=f'{arch}|{index}', symbol=sha(record['kernelName'].encode()))
            hits.extend((tier, field, value) for tier, keys in ledger.items()
                        for field, value in identity.items() if value in keys[field])
        return solutions, shapes, texts

    screen(REMOTE, primary)
    solutions, shapes, texts = screen(LOCAL, local)
    require(hits == [('soft', 'index', 'gfx1201|4034')] and shapes[16, 1216, 1, 512] == 4034,
            'unresolved alias screen')
    old, new = solutions[4034], solutions[4119]
    require(old.keys() == new.keys() and {field for field in old if encode(old[field]) != encode(new[field])}
            == {'solutionUid', 'libraryLogicIndex', 'index'}, 'not a serialized alias')
    body = texts[old['kernelName']]
    macros = {row['id']: row['macro'] for row in plan['rows']}
    direct = {row['id'] for row in rows if row['text_sha256'] == body}
    macro, = {macros[case] for case in direct}
    broad = {row['id'] for row in rows if macros[row['id']] == macro}
    require(len(direct) == 2 and len(broad) == 4 and len(rows) == 29, 'local support changed')
    result = dict(aliases=counts, hit=hits[0], symbol=sha(old['kernelName'].encode()), text_sha256=body, macro=macro)
    for key, excluded in (('body_mask', direct), ('macro_mask', broad)):
        kept = [row for row in rows if row['id'] not in excluded]
        result[key] = dict(excluded=sorted(excluded), **summary(kept))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--measure')
    parser.add_argument('--aliases', type=Path, nargs=2, metavar=('LOCAL_DIR', 'PRIMARY_DIR'))
    parser.add_argument('--primary', default=FREEZE_P)
    parser.add_argument('--raw-primary')
    parser.add_argument('--measure-primary')
    args = parser.parse_args()
    if args.aliases and not args.measure:
        parser.error('--aliases requires --measure')
    audit, original = staged()
    original, support_p = scheduled(original)
    audit['scheduled_gate'] = dict(Counter(case['lane'] for case in support_p['passed'].values()))
    require(git('rev-parse', args.primary) == FREEZE_P, 'different primary freeze')
    audit['primary_prices'] = primary(FREEZE_P, support_p)
    permit, _, _, _ = approval(PRIMARY, PERMIT_P, FREEZE_P, ISSUED_P)
    audit['primary_permit_sha256'] = sha(encode(permit))
    audit['interruption'] = lost_attempt(original)
    transport()
    audit['reallocation_sha256'] = reallocation()
    if args.raw_primary:
        audit['raw_primary'] = primary_raw(args.raw_primary, original)
    if args.measure:
        observations, support = timing(args.measure, original)
        audit['measured'] = dict(**support, **summary(observations))
        if args.aliases:
            audit['posthoc_local'] = alias_sensitivity(observations, *args.aliases)
    if args.measure_primary:
        observations, support = timing(args.measure_primary, original, prefix=PRIMARY, permit_pin=PERMIT_P,
                                       freeze_pin=FREEZE_P, issued=ISSUED_P, arch=REMOTE)
        audit['measured_primary'] = dict(**support, **summary(observations))
    print(encode(audit).decode(), end='')
