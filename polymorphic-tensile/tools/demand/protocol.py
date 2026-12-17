#!/usr/bin/env python3
"""Usage: imported by collect.py and acquire.py; no runtime or GPU dependency."""

from datetime import datetime
import hashlib
import re
import struct

from guard import accepted, check, encode, sha, stamp, utc


STEPS = {'gate': 'panel', 'measure': 'freeze'}
CLOCKS = dict(issued='workstation', checked='workstation', started='remote', ended='remote',
              workstation_before='workstation', workstation_after='workstation', remote='remote')
ENVIRONMENT = 'MI300X bare node'


def approval(stage, revision, line, issued, checked):
    expected = f'APPROVED {STEPS[stage]} {revision}'
    check(line == expected and re.fullmatch('[a-f0-9]{40}', revision), 'approval pin')
    match = re.fullmatch(r'issued (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:Z|\+00:00))', issued, re.ASCII)
    check(match and datetime.fromisoformat(match[1].replace('Z', '+00:00')).timestamp() <= stamp(checked),
          'invalid or future approval UTC')
    return dict(line=line, issued=issued, checked=checked, line_sha256=sha(line.encode()),
                issued_sha256=sha(issued.encode()), pair_sha256=sha((line + '\n' + issued + '\n').encode()))


def permit(path, stage, revision):
    lines = path.read_text().splitlines()
    expected = f'APPROVED {STEPS[stage]} {revision}'
    check(lines.count(expected) == 1 and lines.index(expected) + 1 < len(lines), 'no unique full-pin approval')
    return approval(stage, revision, expected, lines[lines.index(expected) + 1], utc())


def instant(value):
    check(re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d,\d{9}\+00:00', value, re.ASCII), 'not date -Ins UTC')
    return datetime.fromisoformat(value[:19] + '.' + value[20:26] + '+00:00').timestamp()


def bracket(value):
    check(set(value) == {'workstation_before', 'remote', 'workstation_after'}, 'clock bracket fields')
    first, remote, last = (instant(value[key]) for key in ('workstation_before', 'remote', 'workstation_after'))
    check(first < last and abs(first - remote) < 300, 'clock bracket')
    return first, remote, last


def scheduled(panel, stage, forecast):
    if stage == 'gate':
        check(forecast is None, 'gate cannot read forecasts')
        return [(row, '-') for row in panel['rows']]
    check(stage == 'measure' and forecast['panel_sha256'] == sha(encode(panel)), 'forecast frame')
    result = []
    for row, price in zip(panel['rows'], forecast['rows'], strict=True):
        check(all(row[field] == price[field] for field in ('id', 'uid', 'index', 'symbol')),
              'different forecast identity')
        if price['refusal'] is None:
            check(re.fullmatch('[a-f0-9]{64}', price['identity']), 'missing gate identity')
            result.append((row, price['identity']))
    check(result, 'no accepted rows')
    return result


def pins(panel, stage, revision, row, identity, ordinal, attempt, record, forecast_sha):
    verified = approval(stage, revision, record['line'], record['issued'], record['checked'])
    check(encode(record) == encode(verified), 'changed approval lines')
    return dict(stage=stage, registration=revision, approval=verified, clocks=CLOCKS, environment=ENVIRONMENT,
                ordinal=ordinal, attempt=attempt, id=row['id'], uid=row['uid'], index=row['index'],
                symbol=row['symbol'], text=row['text'], identity=identity,
                path='OFF-heuristic-then-same-algo-packet', command_sha256=sha(encode(row['launch'])),
                panel_sha256=sha(encode(panel)), forecast_sha256=forecast_sha, sources=panel['sources'],
                binary_sha256=panel['device']['binary_sha256'], release_sha256=sha(encode(panel['device'])))


def check_receipt(item, expected, previous):
    check(set(item) == {'receipt', 'clock_before', 'clock_after', 'stdout'}, 'receipt envelope')
    receipt = item['receipt']
    check(encode(receipt['pins']) == encode(expected), 'wrong run, repeat or identity')
    check_time = stamp(expected['approval']['checked'])
    first, before, sent = bracket(item['clock_before'])
    returned, after, last = bracket(item['clock_after'])
    check(previous < check_time <= first < sent < returned < last, 'workstation approval/launch order')
    check(before <= stamp(receipt['started']) < stamp(receipt['ended']) <= after, 'remote launch order')
    issued = datetime.fromisoformat(expected['approval']['issued'][7:].replace('Z', '+00:00')).timestamp()
    check(issued < before, 'remote clock has not reached the approval timestamp')
    if receipt['outcome'] == 'prelaunch_busy':
        busy = dict(pins=expected, started=receipt['started'], ended=receipt['ended'], before=None,
                    after=None, rc=None, outcome='prelaunch_busy')
        check(encode(busy) == encode(receipt) and item['stdout'] is None, 'not a prelaunch refusal')
        return last
    check(sha(item['stdout'].encode('ascii')) == receipt['stdout_sha256'], 'changed stdout')
    if receipt['outcome'] == 'complete':
        accepted(receipt, expected, before)
        check(receipt['stderr_sha256'] == sha(b''), 'unexpected diagnostics')
    else:
        check(expected['stage'] == 'gate' and receipt['outcome'] == 'failed' and type(receipt['rc']) is int
              and receipt['rc'] == 1 and re.search(r'(?m)^REJECT [^\n]+\n\Z', item['stdout'])
              and 'SLOT' not in item['stdout'], 'launch failure; retain record and stop')
        check(receipt['before'] and receipt['after'] and re.fullmatch('[0-9a-f]{64}', receipt['stderr_sha256']),
              'missing rejection evidence')
    return last


def canonical_packet(spec, arm, length):
    rows, cols, depth, _, _, _, _, groups, word, _, _, mapping = spec
    check(length in (172, 176) and arm in (0, 1), 'packet length')
    fields = [1, word if arm == 0 else word & 65535, mapping, groups, rows, cols, 1, depth,
              0, 0, 0, 0, depth, depth * rows, depth, depth * cols, 0x3a800000, 0,
              0, 0, 0, 0, rows, rows * cols, rows, rows * cols, 0, 0, 0, 0, 4, 0, 0, 0, 0]
    return struct.pack('<35I', *fields).ljust(length, b'\0').hex()


def exact_digest(rows, cols, depth):
    element = struct.pack('<e', depth / 1024)
    check(struct.unpack('<e', element)[0] == depth / 1024, 'inexact input')
    digest = hashlib.sha256()
    blocks, tail = divmod(rows * cols, 65536)
    chunk = element * 65536
    for unused in range(blocks):
        digest.update(chunk)
    digest.update(element * tail)
    return digest.hexdigest()


def parse_frame(raw, spec, prior='-'):
    rows, cols, depth, trans, index, uid, symbol, groups, _, repeats, threads, _ = spec
    check(trans == 'T' and raw.endswith('\n') and '\r' not in raw, 'noncanonical frame')
    lines = iter(raw[:-1].split('\n'))

    def take(pattern):
        match = re.fullmatch(pattern, next(lines, ''), re.ASCII)
        check(match, 'malformed or incomplete frame: ' + pattern[:44])
        return match.groups()

    version = take(r'DEVICE gfx942 304 (7\d{7}) (7\d{7}) ([1-9]\d*)')
    take(f'PICK {index} {uid} {symbol}')
    reference = exact_digest(rows, cols, depth)
    packets, outputs, validation = [], {}, ''
    for pattern in ('exact', 'rows', 'cols', 'general'):
        for arm in (0, 1):
            if pattern == 'exact':
                length, image = take(rf'BIND {arm} (172|176) {groups * threads} 1 1 {threads} 1 1 0 0 ([a-f0-9]+)')
                check(image == canonical_packet(spec, arm, int(length)), 'incorrect argument packet')
                validation += image
                packets.append(image)
            diffs, nonzero, digest = take(rf'GATE {pattern} {arm} (0|[1-9]\d*) ([1-9]\d*) ([a-f0-9]{{64}})')
            diffs, nonzero = int(diffs), int(nonzero)
            extent = {'rows': rows, 'cols': cols}.get(pattern, 1)
            check(nonzero <= rows * cols and diffs <= rows * cols - rows * cols // extent,
                  'invalid output count')
            check(not (arm and diffs) and (diffs or nonzero % extent == 0), 'USO1 gate failed')
            if pattern == 'exact':
                check(nonzero == rows * cols and digest == reference, 'exact output failed')
            validation += digest
            outputs[f'{pattern}:{arm}'] = dict(differences=diffs, nonzero=nonzero, digest=digest)
    check(len(packets[0]) == len(packets[1]), 'changed packet size')
    identity = sha(validation.encode())
    take('IDENTITY ' + identity)
    blocks, host = [], []
    if prior != '-':
        check(identity == prior, 'timed validation differs from gate')
        for block in range(10):
            arms = [[], []]
            for slot in range(4):
                arm = int(slot in (1, 2)) ^ (block % 2)
                event, enqueue = map(float, take(f'SLOT {block} {slot} {arm} {repeats}'
                                                  + r' ((?:0|[1-9]\d*)\.\d{9})' * 2))
                check(0 < event < 1.e6 and 0 < enqueue < 1.e6, 'invalid duration')
                arms[arm].append(event)
                host.append(enqueue / event)
            blocks.append(arms)
    take('END')
    check(next(lines, None) is None, 'extra records')
    return dict(version=list(version), identity=identity, packets=packets, outputs=outputs, blocks=blocks, host=host)
