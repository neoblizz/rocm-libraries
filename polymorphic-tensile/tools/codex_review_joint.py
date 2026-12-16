#!/usr/bin/env python3
"""Usage: codex_review_joint.py TRUSTED_REV R22 [--position] (synthetic v5 cell decisions; no GPU)."""

import argparse
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from codex_review_forecast import FREEZE
from codex_review_guard import csv_rows, load, table, write_rows
from codex_review_panel3 import TIME_KEYS, aligned, inputs, mock, read, replay
from codex_review_phase3 import keyed
from codex_review_queue import require
from codex_review_records import HEAD, IDS


TIMES = dict(inc=100, sk3=85, sk4=80, sk4_ws=60)


def edit_section(raw, key, change):
    parts = raw.split('## ')
    index, = [position for position, section in enumerate(parts) if section.startswith(key + ' rc=')]
    old = parts[index]
    parts[index] = change(old)
    require(parts[index] != old, (key, 'no change'))
    return '## '.join(parts)


def cases(meta, timings, raw):
    yield 'positive', {}, timings, raw
    failed = edit_section(raw, 'validate sk4', lambda body: body.replace('rc=0', 'rc=2', 1) + 'norm check failed\n')
    yield 'Q-failed', dict(sk4_valid='FAIL'), timings, failed
    for label, updates in [('Q-probe', dict(sk4_probe_ok='0')), ('Q-summary', dict(sk4_summary_ok='0')),
                           ('Q-unvalidated', dict(sk4_valid='skipped(size)')), ('Q-path', dict(sk4_sk_ran='0')),
                           ('Q-grid', dict(sk4_final='0')), ('S-norm-meta', dict(sk4_ws_norm_error='1.0')),
                           ('S-missing-symbol', dict(sk4_ws_symbol='')), ('S-failed', dict(sk4_ws_valid='FAIL')),
                           ('timer-meta', dict(common=meta['common'] + ' --use_gpu_timer 1'))]:
        yield label, updates, timings, raw
    for label, section, change in [
            ('Q-launch', 'summary sk4', lambda body: body.replace('isDynamic = yes', 'isDynamic = no')),
            ('Q-uid', 'validate sk4', lambda body: body.replace(IDS[2], IDS[3])),
            ('A-no-result', 'summary inc', lambda body: HEAD.sub('', body)),
            ('S-no-result', 'validate sk4_ws', lambda body: HEAD.sub('', body)),
            ('S-wrong-name', 'validate sk4_ws', lambda body: re.sub(r'--Solution name: +\w+', '--Solution name: X', body)),
            ('S-error', 'validate sk4_ws', lambda body: body + 'allclose check failed\n'),
            ('S-norm-log', 'validate sk4_ws', lambda body: body.replace(',0,1e-06,1e-06', ',1,failed,failed')),
            ('S-wrong-K', 'validate sk4_ws', lambda body: body.replace(',25600,', ',25601,')),
            ('S-probe-K', 'summary sk4_ws', lambda body: body.replace(',25600,', ',25601,')),
            ('S-wrong-uid', 'validate sk4_ws', lambda body: body.replace(IDS[3], IDS[2])),
            ('S-wrong-rc', 'validate sk4_ws', lambda body: body.replace('rc=0', 'rc=2', 1))]:
        yield label, {}, timings, edit_section(raw, section, change)
    lines = re.findall(r'(?m)^## time .+\n', raw)
    require(len(lines) == 32, 'v5 slot lines missing on positive')
    shortened = raw.replace(lines[0], '', 1)
    yield 'missing-slot', {}, timings, shortened
    yield 'downgrade', dict(guard='fail-closed-v4'), timings, shortened
    yield 'no-version', dict(guard=''), timings, shortened
    yield 'extra-ok-slot', {}, timings, raw + lines[0]
    yield 'extra-failed-slot', {}, timings, raw + '## time sk4_ws b0 p3 rejected: rc=2\n'
    yield 'extra-failed-discovery', {}, timings, raw + '## discover rc=2\n'
    yield 'reordered-slots', {}, timings, raw.replace(''.join(lines[:2]), ''.join(lines[1::-1]))
    yield 'missing-row', {}, '\n'.join(timings.splitlines()[:-1]) + '\n', raw
    duplicated = '\n'.join('uid,' + line if rank == 0 else '0u0,' + line
                           for rank, line in enumerate(timings.splitlines())) + '\n'
    yield 'duplicate-uid-column', {}, duplicated, raw


def positions(index):
    return (104, 100, 100, 104, 104, 100, 100, 104)[index % 8]


def challenge(root, revision, folder, position=False):
    data = inputs(root, 942)
    run, pins = mock(folder, root, data, revision, positions if position else TIMES)
    meta, = read(run / 'meta.csv')
    timings = (run / 'timing.csv').read_text()
    path = run / 'logs/cell11.log'
    raw = path.read_text()
    prefix = raw.partition('## time ')[0]
    checked = replay(meta, read(run / 'timing.csv', TIME_KEYS), prefix, 942, 11, data, pins, 4)
    if position:
        require(checked['inc'] == [104] * 8 and checked['sk4'] == [100] * 8, 'slot cost')
        require(all(abs(value) < 1e-12 for value in aligned(checked)), 'not an aligned null')
    else:
        require(all(checked[arm] == [duration] * 8 for arm, duration in TIMES.items()), 'invalid positive')
    analyzer = load(folder, revision, 'tools/feature_enable_p2.py')
    frozen = [row for row in table(FREEZE, 'data/feature_enable_p3_frozen_gfx942.csv') if row['cell'] == '11']
    write_rows(folder / 'frozen.csv', frozen)
    options = SimpleNamespace(frozen=folder / 'frozen.csv', run=[run], validate=[], out=folder / 'report.csv',
                              names=root / 'panel/names942.csv', logic_dir=root / 'panel/logic942',
                              min_floor=.01, min_blocks=4)
    accepted, rejected = [], []
    for label, updates, slots, log in cases(meta, timings, raw):
        require(label == 'positive' or (dict(meta, **updates), slots, log) != (meta, timings, raw), label)
        write_rows(run / 'meta.csv', [dict(meta, **updates)])
        (run / 'timing.csv').write_text(slots)
        path.write_text(log)
        with redirect_stdout(StringIO()):
            analyzer.cmd_analyze(options)
        report = keyed(csv_rows(options.out), 'arm')
        if position:
            queue = report['sk4',]
            print('position-only Q/A', {field: queue.get(field) for field in
                                        ('block_deltas', 'loo_worst', 'guard_floor', 'guard', 'cell_enable')})
            print('position-adjusted effects zero; true latency depends only on slot')
            return queue.get('cell_enable') != 'inc'
        steal = report['sk4_ws',]
        selected = steal.get('cell_enable') == 'sk4_ws'
        if label == 'positive':
            require(selected and steal['guard'] == 'enable' and steal['ws_increment'] == 'shown' and
                    float(steal['meas_delta_mean']) == -.4 and float(steal['ws_vs_q_mean']) == -.25, 'no positive')
            print('cell 11 synthetic: 100/85/80/60 us; S/A -40%, S/Q -25%, cell_enable=sk4_ws')
            continue
        if selected:
            accepted.append(label)
            if label.startswith('Q-'):
                print(label, 'Q verdict', report['sk4',]['verdict'][:60], 'S increment', steal.get('ws_increment'))
        else:
            rejected.append(label)
    print('S cell enables on damaged evidence', len(accepted), 'of', len(accepted) + len(rejected), accepted)
    print('S not selected', rejected)
    return bool(accepted)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('root', type=Path)
    parser.add_argument('--position', action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        raise SystemExit(int(challenge(args.root, args.revision, Path(folder), args.position)))


if __name__ == '__main__':
    main()
