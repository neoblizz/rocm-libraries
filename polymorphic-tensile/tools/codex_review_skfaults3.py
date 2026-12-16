#!/usr/bin/env python3
"""Usage: codex_review_skfaults3.py TRUSTED_MAG_REV [--raw DIR] [--strict] — temporary archive substitutions, no fit."""

import argparse
from contextlib import ExitStack, redirect_stdout
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from types import SimpleNamespace

from codex_review_graphrows import Snapshot
from codex_review_mag_guard import reader, sub
from codex_review_mag_score import LEDGER, PRICES
from codex_review_queue import require
from codex_review_skbounds3 import FIT
from codex_review_skprobe3 import FREEZE, PLAN, RAW, table
from codex_review_sktime3 import CELLS
from codex_review_tier3 import PRIOR
from codex_review_tierfaults import change


MANIFEST = 'data/graph_mag_sk_raw_manifest.txt'
LOCK = '72df02bc5029ec96fc8f5ea1a1f624d9a3ea0d8a72605b852bd610ce1744edde'
PRED = 'graph/eval/graph-mag-sk-predictions.csv'
PHASE1 = 'graph/eval/predictions.csv'
EDIT = 'graph/edits/graph-mag-sk-heldout-frozen.json'
REPORT = 'graph/eval/graph-mag-sk-scoreboard.json'
FILES = (MANIFEST, FREEZE, PLAN, CELLS, FIT, PRIOR, PRED, PRED + '.sha256', PRICES, PHASE1, LEDGER, EDIT, REPORT)
MODULES = ('feature_enable', 'streamk_corpus', 'logic_param_stats', 'graph_core', 'graph_core_ingest',
           'graph_core_eval', 'graph_mag_sk')


def copy_archive(folder, manifest, raw):
    require(sha256(manifest.read_bytes()).hexdigest() == LOCK, 'manifest drift')
    wanted = {'cells_sk.txt', 'probe1.out', 'time1.out'}
    for run in ('probe1', 'time1'):
        wanted.update({f'{run}/meta.csv', f'{run}/timing.csv'})
        wanted.update(f'{run}/logs/cell{key}.log' for key in range(101, 131))
    for line in manifest.read_text().splitlines():
        expected, name = line.split('  ')
        require(name in wanted, 'unexpected manifest entry')
        wanted.remove(name)
        data = (raw / name).read_bytes()
        require(sha256(data).hexdigest() == expected, 'raw digest')
        path = folder / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)
    require(not wanted, 'missing raw files')


def substitute(path, command='', row_index=0, **updates):
    rows = table(path)
    target = rows[row_index]
    if updates:
        require(all(target[key] != value for key, value in updates.items()), 'unchanged field')
        target.update(updates)
    if command == 'append':
        rows.append(target.copy())
    elif command == 'omit':
        rows.pop(row_index)
    elif command == 'swap':
        rows[0], rows[1] = rows[1], rows[0]
    output = StringIO(newline='')
    writer = csv.DictWriter(output, fieldnames=list(target), lineterminator='\r\n' if b'\r\n' in path.read_bytes() else '\n')
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def raw_faults(folder):
    run = folder / 'time1'
    metadata, calls, echo = run / 'meta.csv', run / 'timing.csv', run / 'logs/cell101.log'
    probe = folder / 'probe1/meta.csv'
    for field, value in dict(status='measured invalid', repeats='1', iters='0', sk3_valid='FAIL', sk3_dpOnly='yes',
                             sk3_effective='DynamicWorkQueue', sk3_changedBy='fallback', sk3_skTiles='1',
                             sk3_summary_ok='0', sk3_launched_ok='0', sk3_index='8', inc_uid='0u1').items():
        yield field, {metadata: substitute(metadata, **{field: value})}
    yield 'argument', {metadata: substitute(metadata, args=table(metadata)[0]['args'].replace('--transB T', '--transB N'))}
    yield 'probe-failure', {probe: substitute(probe, inc_valid='FAIL')}
    yield 'probe-uid', {probe: substitute(probe, sk3_uid='0u1')}
    yield 'extra-meta', {metadata: substitute(metadata, 'append', cell='999')}
    yield 'iterations', {calls: substitute(calls, iters='0')}
    yield 'partial', {calls: substitute(calls, 'omit')}
    yield 'duplicate', {calls: substitute(calls, 'append')}
    yield 'missing-echo', {echo: sub(echo.read_text(), r'^## time inc b0 p0 .*\n', '')}
    yield 'rejection', {echo: echo.read_text() + '## time inc b0 p0 rejected: failure\n'}
    for label, field, value, old, new in [
        ('position', 'pos', '3', 'p0', 'p3'), ('arm', 'arm', 'sk5', 'inc', 'sk5'),
        ('index', 'index', '9', 'index=8', 'index=9'), ('uid', 'uid', '0u1', r'uid=\w+', 'uid=0u1'),
        ('time', 'us', '59.6', r'us=\S+', 'us=59.6')]:
        original = echo.read_text()
        line = next(item for item in original.splitlines() if item.startswith('## time inc b0 p0'))
        yield 'paired-' + label, {calls: substitute(calls, **{field: value}), echo: original.replace(line, sub(line, old, new))}
    yield 'unknown-arm', {calls: substitute(calls, row_index=1, arm='sk5'),
                          echo: sub(echo.read_text(), '## time sk3 b0 p1', '## time sk5 b0 p1')}
    lines = echo.read_text().splitlines(keepends=True)
    lines[-24], lines[-23] = lines[-23], lines[-24]
    yield 'not-ABBA', {calls: substitute(calls, 'swap'), echo: ''.join(lines)}


def ledger_faults(path):
    for field, value in dict(inc_uid='', sk3_uid='0u1', n_timings='0', retained='0', why='failed', stratum='S',
                             aa_null_pct='99', base_us='0', noise_pct='-1', meas_pct='50', prov='wrong').items():
        yield field, {path: substitute(path, **{field: value})}
    for command in ('omit', 'append'):
        yield command, {path: substitute(path, command)}


def scoring_faults(root):
    prices, previous = root / PRED, root / PHASE1
    mid = table(prices)[0]['mid']
    index, = [number for number, row in enumerate(table(previous)) if row['mid'] == mid]
    yield 'phase1', {previous: substitute(previous, row_index=index, loco_anchored_pct='100')}
    for label, replacement in [('price', substitute(prices, sk_anchored_pct='100')),
                               ('wrong-label', substitute(prices, meas_pct='100')),
                               ('wrong-problem', substitute(prices, problem='gfx942|1|1|1|1')),
                               ('missing', substitute(prices, 'omit')), ('duplicate', substitute(prices, 'append'))]:
        yield label, {prices: replacement}
        receipt, record = root / (PRED + '.sha256'), root / EDIT
        payload = json.loads(record.read_text())
        checksum = sha256(replacement.encode()).hexdigest()
        old = payload['predictions']['sha256']
        payload['predictions']['sha256'] = checksum
        yield label + '+receipts', {prices: replacement, receipt: receipt.read_text().replace(old, checksum),
                                      record: json.dumps(payload)}


def audit(snapshot, raw):
    with reader(snapshot, MODULES, FILES) as (peer, root):
        folder, manifest = root / 'archive', root / MANIFEST
        copy_archive(folder, manifest, raw)
        peer.RAW = str(folder)
        peer.CELLS_TXT, peer.PROBE_META = str(folder / 'cells_sk.txt'), str(folder / 'probe1/meta.csv')
        options = SimpleNamespace(raw=str(folder), run=[str(folder / 'time1')], prov='PROV ' + table(root / PLAN)[0]['probe_prov'])
        cells, board = root / CELLS, root / REPORT
        published, expected = cells.read_bytes(), json.loads(board.read_text())

        def reduce_run():
            with redirect_stdout(StringIO()):
                require(peer.cmd_cells(options) == 0, 'cells status')
            return any(row['retained'] == '1' and row['cell'] == '101' for row in table(cells))

        def score():
            with redirect_stdout(StringIO()):
                require(peer.cmd_score(options) == 0, 'score status')
            return True

        def controls():
            require(reduce_run() and cells.read_bytes() == published and len(peer.load_cells()) == 30, 'cell control')
            require(score() and json.loads(board.read_text()) == expected, 'score control')

        def accepted(mode, cases, function, refresh=False):
            admitted = []
            for label, replacements in cases:
                with ExitStack() as stack:
                    for path, value in replacements.items():
                        stack.enter_context(change(path, value))
                    if refresh:
                        stack.enter_context(change(manifest, peer.manifest_text(str(folder))))
                    try:
                        if function():
                            admitted.append(label)
                    except peer.Refused:
                        pass
            print(mode, 'admitted', len(admitted), '/', len(cases), ', '.join(admitted))
            return len(admitted)

        controls()
        cases = list(raw_faults(folder))
        failures = accepted('archive', cases, reduce_run)
        failures += accepted('archive+manifest', cases, reduce_run, True)
        controls()
        failures += accepted('load_cells', list(ledger_faults(cells)), peer.load_cells)
        failures += accepted('score', list(scoring_faults(root)), score)
        controls()
        return failures


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mag')
    parser.add_argument('--raw', type=Path, default=RAW)
    parser.add_argument('--strict', action='store_true')
    args = parser.parse_args()
    missed = audit(Snapshot(args.mag), args.raw)
    require(not args.strict or missed == 0, 'evidence substitutions admitted')
