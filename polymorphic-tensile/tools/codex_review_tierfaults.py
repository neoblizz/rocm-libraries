#!/usr/bin/env python3
"""Usage: codex_review_tierfaults.py TRUSTED_MAG_REV [--pipeline] [--strict] — split readers on temporary copies."""

import argparse
from contextlib import contextmanager, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from codex_review_graphrows import Snapshot
from codex_review_mag_guard import reader, sub
from codex_review_mag_score import PRICES
from codex_review_queue import require
from codex_review_tier3 import FIT, FREEZE, PLAN, PRIOR, PROBE, archive, committed
from codex_review_tierfit import EDIT, FILES, MODULES, PRED, REPORT
from codex_review_tierraw import RAW, REFUSED, RELEASE, identities, parse_probe, parse_time
from codex_review_tierscore import CELLS, LOCK, MANIFEST, PANELS, SCORE, published_paths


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


@contextmanager
def change(path, text):
    previous = path.read_bytes()
    try:
        path.write_text(text)
        require(path.read_bytes() != previous, 'unchanged challenge')
        yield
    finally:
        path.write_bytes(previous)


def pipeline(snapshot, raw):
    extras = [PRICES, 'graph/eval/predictions.csv', REPORT]
    for panel in PANELS:
        if panel != 'mean':
            path, _ = published_paths(panel)
            extras.extend([path, path + '.json'])
    with reader(snapshot, MODULES, (*FILES, *extras)) as (peer, root):
        source = root / 'archive'
        source.mkdir()
        manifest = root / MANIFEST
        require(peer.sha256(manifest) == LOCK, 'untrusted starting manifest')
        for line in manifest.read_text().splitlines():
            sha, name = line.split()
            require(Path(name).name == name and peer.sha256(raw / name) == sha, 'raw input')
            (source / name).write_bytes((raw / name).read_bytes())
        cells, score, output = root / CELLS, root / SCORE, root / 'result.json'
        opts = SimpleNamespace(raw=str(source), cells=str(cells), score=str(score), out=str(output), pred=str(root / PRED))
        accepted, checked = [], []

        def attempt(label, function):
            checked.append(label)
            try:
                function()
            except peer.Refused:
                return
            accepted.append(label)

        def read():
            return peer.load_cells(str(cells), str(source))

        def choose():
            class ReachedFit(Exception):
                pass
            with patch.object(peer, 'fit_record', side_effect=ReachedFit) as intercept, patch.object(
                    peer, 'fit_split', side_effect=AssertionError('unexpected optimizer')):
                try:
                    peer.cmd_fit(opts)
                except ReachedFit:
                    return intercept.call_args.args[1]
            raise ValueError('fit route not exercised')

        def heldout():
            with redirect_stdout(StringIO()):
                require(peer.cmd_heldout_score(opts) == 0, 'score status')
            return json.loads(output.read_text())

        for panel in PANELS:
            path, _ = published_paths(panel)
            ledger, _ = peer.load_cells(str(root / path), str(source))
            require(len(ledger) == 28, 'panel size')
        baseline = read()
        reference = heldout()
        require(reference == json.loads((root / REPORT).read_text()) and choose() == 'E0', 'positive score controls')
        lines = cells.read_text().splitlines(keepends=True)
        side = root / (CELLS + '.json')
        for label, text in [('duplicate', ''.join(lines + [lines[1]])), ('missing', ''.join(lines[:-1])),
                            ('outcome', sub(''.join(lines), ',6\\.8257,', ',0,'))]:
            with change(cells, text):
                attempt(label, read)
                record = json.loads(side.read_text())
                record['cells']['sha256'] = peer.sha256(cells)
                with change(side, json.dumps(record)):
                    attempt(label + '+receipt', read)
        for section, key, value in [('manifest', 'sha256', '0' * 64), ('cells', 'path', 'wrong.csv')]:
            record = json.loads(side.read_text())
            record[section][key] = value
            with change(side, json.dumps(record)):
                attempt(section + '-' + key, read)
        alternate = published_paths('S2')[0]
        record = json.loads((root / (alternate + '.json')).read_text())
        record['cells']['path'] = CELLS
        with change(cells, (root / alternate).read_text()):
            with change(side, json.dumps(record)):
                attempt('S2+primary-score', choose)
            record['options']['s2'] = 'false'
            with change(side, json.dumps(record)):
                attempt('s2-string-false', read)
        probe = source / f'probe_{KEY}.txt'
        with change(probe, dict(faults(probe.read_text(), False))['verify-atol']):
            attempt('failed-verify', read)
            with change(manifest, peer.manifest_text(str(source))):
                attempt('failed-verify+manifest', read)
        timing = source / f'time_{KEY}_rep0.txt'
        text = block(timing.read_text(), '== SLOT 2 s2', lambda part: field(part, 'mean_us', '250'))
        with change(timing, text):
            attempt('time', read)
            with change(manifest, peer.manifest_text(str(source))):
                attempt('time+manifest', read)
                def refreshed():
                    with change(cells, peer.cells_text(peer.cells_table(str(source)))):
                        record = json.loads(side.read_text())
                        record['cells']['sha256'] = peer.sha256(cells)
                        record['manifest']['sha256'] = peer.sha256(manifest)
                        with change(side, json.dumps(record)):
                            read()
                attempt('time+manifest+ledger+receipt', refreshed)
        fake = json.loads(score.read_text())
        for vector in ('phase1_calibrated', 'id_triple'):
            fake['arms'][f'anchored/{vector}/E1']['split']['med_abs_log'] = 0.
        with change(score, json.dumps(fake)):
            def switch():
                if choose() == 'E0':
                    raise peer.Refused('independently derived choice')
            attempt('score-flips-E1', switch)
        pred, receipt, edit = root / PRED, root / (PRED + '.sha256'), root / EDIT
        lines = pred.read_text().splitlines(keepends=True)
        replacement = sub(lines[1], ',33\\.878433,', ',0,')
        for label, text in [('price', ''.join([lines[0], replacement, *lines[2:]])),
                            ('price-duplicate', ''.join(lines + [replacement])),
                            ('price-wrong-shape', ''.join([lines[0], sub(lines[1], '4096', '4097'), *lines[2:]]))]:
            with change(pred, text):
                attempt(label, heldout)
                record = json.loads(edit.read_text())
                record['predictions']['sha256'] = peer.sha256(pred)
                with change(receipt, peer.sha256(pred) + '  ' + pred.name + '\n'), change(edit, json.dumps(record)):
                    attempt(label + '+edit+receipt', heldout)
        require(read() == baseline and choose() == 'E0' and heldout() == reference, 'control drift')
        print('4 positive panels, E0 and held-out report match; pipeline admitted', len(accepted), '/', len(checked),
              ', '.join(accepted))
        return len(accepted)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('--raw', type=Path, default=RAW)
    parser.add_argument('--release', type=Path, default=RELEASE)
    parser.add_argument('--strict', action='store_true')
    parser.add_argument('--pipeline', action='store_true')
    args = parser.parse_args()
    misses = challenge(Snapshot(args.mag), args.raw, args.release)
    if args.pipeline:
        misses += pipeline(Snapshot(args.mag), args.raw)
    require(not args.strict or misses == 0, 'false accepts remain')
