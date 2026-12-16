#!/usr/bin/env python3
"""Usage: codex_review_tierfaults.py TRUSTED_MAG_REV [--strict] — challenge split readers on temporary copies."""

import argparse
from pathlib import Path

from codex_review_graphrows import Snapshot
from codex_review_mag_guard import reader, sub
from codex_review_queue import require
from codex_review_tier3 import FIT, FREEZE, PLAN, PRIOR, PROBE, archive, committed
from codex_review_tierraw import RAW, REFUSED, RELEASE, identities, parse_probe, parse_time


KEY = 'sp-f16-1792x128x12800'


def block(text, marker, alter):
    start = text.index(marker + '\n') + len(marker) + 1
    end = text.index('RC 0\n', start)
    changed = alter(text[start:end])
    require(text[start:end] != changed, 'ineffective fault')
    return text[:start] + changed + text[end:]


def field(text, column, new_value):
    lines = text.splitlines(keepends=True)
    index, = [number for number, line in enumerate(lines) if line.startswith('[0]:')]
    position = lines[index][4:].strip().split(',').index(column)
    values = lines[index + 1].rstrip('\n').split(',')
    require(values[position] != new_value, ('original value', column))
    values[position] = new_value
    lines[index + 1] = ','.join(values) + '\n'
    return ''.join(lines)


def faults(text, timing):
    slot = '== SLOT 2 s2' if timing else '== ARGS s2'
    for label, pattern, replacement in (
        ('uid', r'--Solution UID:   \w+', '--Solution UID:   0u1'),
        ('missing-uid', r'^    --Solution UID:.*\n', ''),
        ('second-uid', r'^    --Solution UID:', '    --Solution UID:   0u1\n    --Solution UID:'),
        ('name', r'^    --Solution name:  \w+', '    --Solution name:  wrong'),
        ('gsu-name', 'Custom tuning: GSU: 2', 'Custom tuning: GSU: 8'),
        ('wrong-index', '--Solution index: 10435', '--Solution index: 10434'),
        ('unsupported', 'Is supported 1', 'Is supported 0'),
        ('device', 'XT gfx1201', 'XT gfx1200'),
        ('exit-inside', '^hipBLASLt version:', 'EXIT 2\nhipBLASLt version:'),
        ('failure-line', '^hipBLASLt version:', 'allclose check failed for D\nhipBLASLt version:'),
    ):
        yield label, block(text, slot, lambda value: sub(value, pattern, replacement))
    yield 'bad-ts', sub(text, r' ts=\S+', ' ts=broken')
    yield 'stale', sub(text, r' ts=\S+', ' ts=2001-01-01T00:00:00-08:00')
    yield 'build', sub(text, 'bench=[0-9a-f]{16}', 'bench=0000000000000123')
    yield 'duplicate-done', sub(text, '^DONE$', 'DONE\nDONE')
    yield 'nonzero', sub(text, '^EXIT 0$', 'EXIT 1')
    changes = dict(b_type='bf16_r', beta='1', stride_a='0', splitK='4', k='9216', use_gpu_timer='1', flush='1')
    if timing:
        changes.update(us='1', hot_iters='0', samples='0', rel_iqr='nan', mean_us='nan', status='failed', cv='nan')
        yield 'budget', block(text, slot, lambda value: sub(value, 'Measure 150ms', 'Measure 15ms'))
        yield 'partial', sub(text, r'^== SLOT 11 nB\n[\s\S]+?^RC 0\n', '')
    for column, replacement in changes.items():
        yield column, block(text, slot, lambda value: field(value, column, replacement))
    if timing:
        return
    for column, replacement in dict(norm_error='1', atol='failed', rtol='nan', splitK='8', ldb='1792').items():
        yield 'verify-' + column, block(text, '== VERIFY s2', lambda value: field(value, column, replacement))
    yield 'verify-post', block(text, '== VERIFY s2', lambda value: sub(value, 'PostGSU2_VW4', 'PostGSU8_VW4'))
    for label, pattern, replacement in (
        ('split-flags', r'internalArgs: 02 00 00 00 \(2\)', 'internalArgs: 02 00 20 01 (18874370)'),
        ('missing-flags', r'^\[8\.\.11\] internalArgs1: .*\n', ''),
        ('workspace', r'^\[8\.\.15\] WS: .*', '[8..15] WS: 01 00 00 00 00 00 00 00 (0x1)'),
        ('stride-post', r'^\[116\.\.119\] strideBias: .*', '[116..119] strideBias: 01 00 00 00 (1)'),
        ('post-grid', r'g\(224, 1, 1\) = \(57344, 1, 1\)', 'g(1, 1, 1) = (256, 1, 1)'),
        ('local-grid', r'l\(128, 1, 1\) x g\(56, 1, 1\) = \(7168, 1, 1\)',
         'l(64, 1, 1) x g(56, 1, 1) = (3584, 1, 1)'),
        ('offset', r'^\[4\.\.7\] internalArgs:', '[1..4] internalArgs:'),
        ('alpha', r'^\[64\.\.67\] alpha: .*', '[64..67] alpha: 00 00 00 00 (0)'),
        ('extra-word', r'^\[4\.\.7\] internalArgs:', '[0..3] extra: 01 00 00 00 (1)\n[4..7] internalArgs:'),
        ('negative-control', r'gsu: 02 00 00 00 \(2\)', 'gsu: 02 00 00 00 (4)'),
        ('launch-order', r'(^Kernel Cijk_Alik[\s\S]+?)(^Kernel Cijk_SH[\s\S]+?)(?=^\[0\]:)', r'\2\1'),
    ):
        yield label, block(text, slot, lambda value: sub(value, pattern, replacement))


def challenge(snapshot, raw, release):
    freeze, _, rows, probes = archive(snapshot)
    directory, records = identities(probes, release)
    pin, row = probes[KEY], rows[KEY]
    record = records[int(pin['pin'])]
    start = committed(freeze)
    with reader(snapshot, ('graph_core', 'graph_mag_split'), (PLAN, PROBE, FREEZE, FIT, PRIOR)) as (peer, root):
        wanted = peer.set_rows()[KEY]
        failures = 0
        for timing, name in [(False, f'probe_{KEY}.txt'), (True, f'time_{KEY}_rep0.txt')]:
            original = (raw / name).read_text()
            path = root / name

            def run(text):
                path.write_text(text)
                return peer.parse_time(str(path), wanted, 0, pin) if timing else peer.parse_probe(str(path), wanted)

            def independent(text):
                if timing:
                    stamp, slots, complete = parse_time(text, row, pin, record, 0)
                    require(stamp > start and complete and len(slots) == 12, 'adaptive frame')
                else:
                    stamp = parse_probe(text, row, pin, directory, record)
                    require(stamp < start and stamp.date() == start.date(), 'probe frame')

            independent(original)
            baseline = run(original)
            require(len(baseline) == 12 if timing else baseline['pin'] == record['index'], 'positive control')
            cases, accepted = list(faults(original, timing)), []
            for label, damaged in cases:
                try:
                    independent(damaged)
                except (StopIteration, ValueError):
                    pass
                else:
                    raise ValueError('review decoder accepted ' + label)
                try:
                    run(damaged)
                except peer.Refused:
                    continue
                accepted.append(label)
            require(run(original) == baseline, 'control drift')
            print('time' if timing else 'probe', 'admitted', len(accepted), '/', len(cases), ', '.join(accepted))
            failures += len(accepted)
        name = f'time_{REFUSED}_rep2.txt'
        path = root / name
        original = (raw / name).read_text()
        path.write_text(original)
        require(peer.crashed_call(str(path)), 'missing S2 crash')
        cases = {'empty-invocation': 'RC 1\nEXIT 1\n', 'wrong-pin': sub(original, 'PIN idx=10434', 'PIN idx=10435'),
                 'fake-zero': 'RC 00\nEXIT 00\n', 'wrong-arm': sub(original, 'SLOT 5 s8', 'SLOT 5 base'),
                 'mismatch': sub(original, 'RC 139', 'RC 1')}
        accepted = []
        for label, damaged in cases.items():
            path.write_text(damaged)
            if peer.crashed_call(str(path)):
                accepted.append(label)
        print('S2 classifier admitted', len(accepted), '/', len(cases), ', '.join(accepted))
        return failures + len(accepted)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('--raw', type=Path, default=RAW)
    parser.add_argument('--release', type=Path, default=RELEASE)
    parser.add_argument('--strict', action='store_true')
    args = parser.parse_args()
    misses = challenge(Snapshot(args.mag), args.raw, args.release)
    require(not args.strict or misses == 0, 'false accepts remain')
