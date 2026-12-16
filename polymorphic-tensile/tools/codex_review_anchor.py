#!/usr/bin/env python3
"""Usage: codex_review_anchor.py TRUSTED_REV R22 IDS942.csv [--compiled|--boundaries|--log-only|--builds]."""

import argparse
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from codex_review_forecast import FREEZE
from codex_review_guard import csv_rows, load, table, write_rows
from codex_review_joint import TIMES
from codex_review_panel3 import TIME_KEYS, inputs, mock, read, receipts, replay
from codex_review_phase3 import ARMS, keyed
from codex_review_queue import require
from codex_review_real3 import build


def trials(meta, raw, slots, command, frozen):
    def case(label, changes=None, log=raw, timing=slots, args=command, frame=None):
        return label, dict(meta, **(changes or {})), log, timing, args, frame or [frozen]

    yield case('positive')
    for old, new, label in [('25600', '25601', 'K'), ('--transA N', '--transA T', 'orientation'),
                            ('--a_type f8_fnuz_r', '--a_type bf8_fnuz_r', 'dtype')]:
        require(old in command, 'command shape')
        yield case('external-' + label, args=command.replace(old, new))
    yield case('external-swizzle', args=command + ' --swizzleA')
    yield case('embedded-K', dict(args=command.replace('25600', '25601')))
    yield case('no-args-wrong-cells', dict(args=''), args=command.replace('25600', '25601'))
    yield case('duplicate-frozen', frame=[dict(frozen, K='1'), frozen])
    yield case('wrong-arch', frame=[dict(frozen, arch='gfx950')])
    yield case('future-producer', dict(guard='fail-closed-v999'))
    yield case('noncanonical-producer', dict(guard='fail-closed-v0006'))
    yield case('failure-preamble', log='##' + 'VALIDATION FAILED\n' + raw)
    yield case('failure-last-slot', log=raw + 'VALIDATION FAILED\n')
    yield case('discovery-lost-row', log=re.sub(r'(?m)^    N,T,.*\n', '', raw, count=1))
    yield case('discovery-bad-rc', log=raw.replace('## discover rc=0', '## discover rc=2'))
    yield case('discovery-bad-K', log=raw.replace(',25600,', ',25601,', 1))
    yield case('bad-summary-meta', dict(sk4_ws_ideal='0 (0 B)'))
    yield case('bad-summary-fallback', dict(sk4_ws_forceDPOnly='yes'))
    yield case('bad-summary-source', dict(sk4_ws_source='override'))
    prefix, validation = raw.split('## validate inc ')
    calls, timing = validation.split('## time ', 1)
    no_validate = prefix + '## time ' + timing
    yield case('absent-validations', log=no_validate)
    yield case('skip-all', {arm + '_valid': 'skipped(size)' for arm in ARMS}, no_validate)
    inc, edits = calls.split('## validate sk3 ')
    yield case('order', log=prefix + '## validate sk3 ' + edits + '## validate inc ' + inc + '## time ' + timing)
    yield case('all-wrong-dtype', dict(args=command.replace('--a_type f8_fnuz_r', '--a_type bf8_fnuz_r')),
               raw.replace(',f8_fnuz_r,f8_fnuz_r,f8_fnuz_r,f8_fnuz_r,', ',bf8_fnuz_r,f8_fnuz_r,f8_fnuz_r,f8_fnuz_r,'))
    for arm in ('inc', 'sk4_ws'):
        old = meta[arm + '_uid']
        other = '0ubQaPnwamDf'
        yield case('joint-wrong-UID-' + arm, {arm + '_uid': other}, raw.replace(old, other), slots.replace(old, other))
    yield case('joint-wrong-index-S', dict(sk4_ws_index='13'),
               re.sub(r'(Solution index: +|index=)27\b', r'\g<1>13', raw), slots.replace(',27,', ',13,'))


def id_trials(cases, ids, path):
    rows = read(ids)
    original, = [item for item in rows if item['cell'] == '11' and item['arm'] == 'sk4_ws']
    rest = [item for item in rows if item is not original]
    positive, *others = cases
    altered = {label: fields for label, *fields in others}
    bad_uid = altered['joint-wrong-UID-sk4_ws']
    bad_index = altered['joint-wrong-index-S']
    write_rows(path, rows)
    yield positive
    valid = positive[1:]
    for label, frame, evidence in [
        ('missing-entry', rest, valid),
        ('different-kernel', rest + [dict(original, kernel='other')], valid),
        ('pair-conflict', rows + [dict(original, kernel='other')], valid),
        ('duplicate-index', rows + [dict(original, uid=bad_uid[0]['sk4_ws_uid'])], bad_uid),
        ('duplicate-uid', rows + [dict(original, index=bad_index[0]['sk4_ws_index'])], bad_index),
        ('different-name', rest + [dict(original, name='other')], valid),
    ]:
        write_rows(path, frame)
        yield label, *evidence
    for label, value in [('ragged', ''), ('duplicate-header', 'uid')]:
        write_rows(path, rows)
        lines = path.read_text().splitlines()
        if value:
            lines[0] += ',' + value
            lines[1:] = [line.replace(',' + row['uid'] + ',', ',0u1,', 1) + ',' + row['uid']
                         for line, row in zip(lines[1:], rows, strict=True)]
        else:
            lines[1 + rows.index(original)] += ',conflicting'
        path.write_text('\n'.join(lines) + '\n')
        yield label, *valid


def builds_trials(cases, ids, options, folder):
    rows = read(ids)
    identity = keyed([row for row in rows if row['cell'] == '11'], 'arm')
    require(len(identity) == 4, 'cell 11 full build')
    first, second = [folder / (stem + '.csv') for stem in ('alpha', 'beta')]
    valid = cases[0][1:]
    def swap(left, right):
        before, after = identity[left,]['index'], identity[right,]['index']
        new_index = {before: after, after: before}
        updated = [dict(row, index=new_index.get(row['index'], row['index'])) for row in rows]
        require(sorted(row['index'] for row in updated) == sorted(row['index'] for row in rows), 'index roster')
        return updated
    def tuples(frame):
        return {tuple(row[key] for key in ('index', 'uid', 'kernel', 'name')) for row in frame}
    expected = tuples(identity.values())
    other = [row for row in rows if row['cell'] != '11']
    primary = [row for row in rows if row['cell'] == '11']
    no_steal = swap('sk4', 'sk4_ws')
    no_static = swap('inc', 'sk3')
    for label, left, right in [
            ('positive', primary, other), ('positive-overlapping', rows, no_static),
            ('complementary-fragments', primary[:2], primary[2:]),
            ('disjoint-index-swaps', no_steal, no_static), ('reverse-index-swaps', no_static, no_steal),
            ('single-build-no-S', no_steal, other), ('single-build-no-A', no_static, other)]:
        joint = expected <= tuples(left) or expected <= tuples(right)
        require(joint == label.startswith('positive'), label)
        if not joint and not label.startswith('single-build'):
            require(expected <= tuples(left) | tuples(right), 'not a union-only witness')
        write_rows(first, left)
        write_rows(second, right)
        options.ids = [first, second]
        yield label, *valid


def challenge(folder, root, revision, ids, compiled=False, boundaries=False, log_only=False, builds=False):
    data = inputs(root, 942)
    run, _ = mock(folder, root, data, revision, TIMES)
    pins = build(ids, 942)[11]
    meta, = read(run / 'meta.csv')
    command = data[2][11]
    require(meta['args'] == command, 'producer lost cell args')
    original = (root / 'panel/cells942.txt').read_text()
    require(original.count(f'11|{command}|') == 1, 'cell input')
    path = run / 'logs/cell11.log'
    raw = path.read_text()
    slots = (run / 'timing.csv').read_text()
    rows = read(run / 'timing.csv', TIME_KEYS)
    recorded = replay(meta, rows, receipts(raw, rows), 942, 11, data, pins, 4)
    require(all(recorded[arm] == [TIMES[arm]] * 8 for arm in ARMS), 'positive slot fixture')
    analyzer = load(folder, revision, 'tools/feature_enable_p2.py')
    frozen, = [row for row in table(FREEZE, 'data/feature_enable_p3_frozen_gfx942.csv') if row['cell'] == '11']
    options = SimpleNamespace(frozen=folder / 'frozen.csv', run=[run], validate=[], out=folder / 'report.csv',
                              names=root / 'panel/names942.csv', logic_dir=root / 'panel/logic942',
                              cells=[folder / 'cells.txt'], min_floor=.01, min_blocks=4,
                              ids=[ids] if compiled else [])
    accepted, refused = [], []
    cases = list(trials(meta, raw, slots, command, frozen))
    if boundaries:
        options.ids = [folder / 'bindings.csv']
        cases = id_trials(cases, ids, options.ids[0])
    elif builds:
        cases = builds_trials(cases, ids, options, folder)
    for label, changed, log, timing, args, frame in cases:
        require(boundaries or builds or label == 'positive' or
                (changed, log, timing, args, frame) != (meta, raw, slots, command, [frozen]),
                (label, 'no change'))
        write_rows(options.frozen, frame)
        write_rows(run / 'meta.csv', [changed])
        options.cells[0].write_text(original.replace(f'11|{command}|', f'11|{args}|'))
        (run / 'timing.csv').write_text(timing)
        path.write_text(log)
        options.out.unlink(missing_ok=True)
        try:
            with redirect_stdout(StringIO()):
                analyzer.cmd_analyze(options)
        except (SystemExit, ValueError) as error:
            require(not label.startswith('positive') and not options.out.exists(), (label, str(error)[:90]))
            refused.append(label)
            continue
        report = keyed(csv_rows(options.out), 'arm')
        steal = report['sk4_ws',]
        selected = steal.get('cell_enable') == 'sk4_ws'
        if log_only:
            if label == 'positive':
                require(steal['identity_binding'] == 'log-only' and float(steal['ws_vs_q_mean']) == -.25
                        and steal['guard'].startswith('keep incumbent') and steal['cell_enable'] == 'inc',
                        'log-only positive')
            enabled = any(row.get('cell_enable') not in ('inc', '', None) or row.get('guard') == 'enable'
                          for row in report.values())
            (accepted if enabled else refused).append(label)
            continue
        if label.startswith('positive'):
            if compiled or boundaries or builds:
                require(steal['identity_binding'] == 'compiled', 'unbound positive')
            require(selected and steal['guard'] == 'enable' and steal['ws_increment'] == 'shown'
                    and float(steal['ws_vs_q_mean']) == -.25, 'positive decision')
            print('compiled cell 11 bindings, synthetic 100/85/80/60 us; S enabled with -25% S/Q')
        else:
            (accepted if selected else refused).append(label)
    print('any unbound enable' if log_only else 'S enabled', len(accepted), '/', len(accepted) + len(refused), accepted)
    print('no enable' if log_only else 'no S decision', refused)
    return int(bool(accepted))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision')
    parser.add_argument('root', type=Path)
    parser.add_argument('ids', type=Path)
    parser.add_argument('--compiled', action='store_true', help='also pass the independent IDs to the peer reducer')
    parser.add_argument('--log-only', action='store_true', help='require no enable without the compiled table')
    parser.add_argument('--builds', action='store_true', help='test per-run consistency across two compiled ID tables')
    parser.add_argument('--boundaries', action='store_true', help='mutate a private supplied ID table')
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        require(sum((args.log_only, args.compiled, args.boundaries, args.builds)) <= 1, 'conflicting identity requirements')
        raise SystemExit(challenge(Path(directory), args.root, args.revision, args.ids, args.compiled, args.boundaries,
                                   args.log_only, args.builds))
